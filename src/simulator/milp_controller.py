"""
Multi-Period Mixed-Integer Linear Programming (MILP) Dispatch Controller.

Uses `scipy.optimize.milp` to optimize fuel-mode selection and generator output
over a configurable lookahead horizon `H`, accounting for:
- Fuel prices (Diesel, Natural Gas, LPG)
- Available fuels & remaining tank inventories (Diesel L, LPG kg)
- Generator rated capacity (400 kW) and minimum stable load assumption
- Dual-fuel substitution limits (max_gas_ratio / min_pilot_diesel_ratio)
- Mode switching costs and minimum-hold restrictions
- Optional future demand / gas availability sequence (or persistence of current state)
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from src.optimizer import MODE_DIESEL, MODE_DUAL_LPG, MODE_DUAL_NG
from src.simulator.generator_model import GeneratorModel
from src.simulator.state import SystemState

MODES = (MODE_DIESEL, MODE_DUAL_NG, MODE_DUAL_LPG)


class MILPOptimizerController:
    """
    Multi-period MILP dispatch controller using `scipy.optimize.milp`.

    Keeps the simulator completely independent of any external forecaster:
    if no `horizon_provider` callback is supplied, it persists current state
    across the lookahead horizon `H`.
    """

    def __init__(
        self,
        horizon_steps: int = 6,
        unserved_penalty_bdt_per_kwh: float = 500.0,
        horizon_provider: Callable[[SystemState, int], list[dict[str, Any]]] | None = None,
    ) -> None:
        self.horizon_steps = max(1, int(horizon_steps))
        self.unserved_penalty_bdt_per_kwh = float(unserved_penalty_bdt_per_kwh)
        self.horizon_provider = horizon_provider

    @staticmethod
    def _linearize_diesel_curve(generator: GeneratorModel) -> tuple[float, float]:
        """
        Fit a linear fuel consumption approximation (slope L/kWh, intercept L/hr)
        between minimum stable load and rated capacity for MILP constraints.
        """
        p_min = max(1.0, generator.min_stable_load_kw)
        p_max = generator.rated_power_kw
        f_min = generator.estimate_mode_requirements(p_min, MODE_DIESEL, dt_hours=1.0)["diesel_l"]
        f_max = generator.estimate_mode_requirements(p_max, MODE_DIESEL, dt_hours=1.0)["diesel_l"]
        if p_max <= p_min:
            return f_max / max(1.0, p_max), 0.0
        slope = (f_max - f_min) / (p_max - p_min)
        intercept = max(0.0, f_min - slope * p_min)
        return slope, intercept

    def decide(self, state: SystemState, generator: GeneratorModel) -> Any:
        from src.simulator.engine import ControlDecision

        cfg = generator.config
        dt_h = cfg.dt_hours
        target_cap = min(state.demand_kw, generator.rated_power_kw)

        if target_cap <= 0.0 or not state.diesel_available:
            return ControlDecision(mode=MODE_DIESEL, target_output_kw=0.0)

        # Enforce minimum mode hold restriction if active and current mode is sustainable.
        if (
            state.last_mode is not None
            and cfg.min_mode_hold_steps > 0
            and state.mode_hold_steps < cfg.min_mode_hold_steps
            and generator.can_sustain_mode(
                target_cap,
                state.last_mode,
                state.gas_available_ratio,
                state.diesel_available,
                state.lpg_available,
                state.diesel_inventory_l,
                state.lpg_inventory_kg,
                dt_h,
            )
        ):
            return ControlDecision(mode=state.last_mode, target_output_kw=target_cap)

        # Build horizon inputs (either from optional provider or persistent current state).
        H = min(self.horizon_steps, max(1, cfg.total_steps - state.step_index))
        if self.horizon_provider is not None:
            horizon = self.horizon_provider(state, H)
        else:
            horizon = [
                {
                    "demand_kw": state.demand_kw,
                    "gas_available_ratio": state.gas_available_ratio,
                    "diesel_available": state.diesel_available,
                    "lpg_available": state.lpg_available,
                }
                for _ in range(H)
            ]

        specs = generator.specs
        prices = specs["fuel_prices_bdt"]
        lhv = specs["calorific_value_kwh"]
        sub = specs["dual_fuel_substitution"]
        max_sub = min(float(sub["max_gas_ratio"]), 1.0 - float(sub["min_pilot_diesel_ratio"]))
        om_rate = float(specs["financial"]["om_cost_bdt_per_kwh"])

        slope, intercept = self._linearize_diesel_curve(generator)
        p_max = generator.rated_power_kw
        p_min = 0.0 if cfg.allow_below_min_stable_load else generator.min_stable_load_kw

        # Variables per step t in 0..H-1:
        # z[t, 0..2] (binary), p[t, 0..2] (continuous), u[t] (unserved kW), s[t] (switch binary)
        # Total = 8 * H variables
        n_vars = 8 * H
        integrality = np.zeros(n_vars, dtype=int)
        lb = np.zeros(n_vars)
        ub = np.full(n_vars, np.inf)
        c = np.zeros(n_vars)

        def idx_z(t: int, m: int) -> int:
            return 8 * t + m

        def idx_p(t: int, m: int) -> int:
            return 8 * t + 3 + m

        def idx_u(t: int) -> int:
            return 8 * t + 6

        def idx_s(t: int) -> int:
            return 8 * t + 7

        diesel_price = float(prices["diesel_per_liter"])
        ng_price = float(prices["natural_gas_per_m3"])
        lpg_price = float(prices["lpg_per_kg"])
        diesel_lhv = float(lhv["diesel_per_liter"])
        ng_lhv = float(lhv["natural_gas_per_m3"])
        lpg_lhv = float(lhv["lpg_per_kg"])

        rows_A: list[np.ndarray] = []
        rows_lb: list[float] = []
        rows_ub: list[float] = []

        def add_con(vec: np.ndarray, low: float, high: float) -> None:
            rows_A.append(vec)
            rows_lb.append(low)
            rows_ub.append(high)

        # Inventory tracking constraints across the horizon
        diesel_inv_vec = np.zeros(n_vars)
        lpg_inv_vec = np.zeros(n_vars)

        for t in range(H):
            ht = horizon[t]
            d_t = float(ht["demand_kw"])
            g_ratio_t = float(ht["gas_available_ratio"])
            d_ok_t = bool(ht["diesel_available"])
            l_ok_t = bool(ht["lpg_available"])

            # Effective gas substitution at step t
            eff_ng_sub = max_sub * g_ratio_t if g_ratio_t > 0 else 0.0

            # Binary integrality and bounds
            for m in range(3):
                iz = idx_z(t, m)
                ip = idx_p(t, m)
                integrality[iz] = 1
                ub[iz] = 1.0
                ub[ip] = p_max

                # Availability gates
                if not d_ok_t:
                    ub[iz] = 0.0
                    ub[ip] = 0.0
                elif m == 1 and g_ratio_t <= 0.0:
                    ub[iz] = 0.0
                    ub[ip] = 0.0
                elif m == 2 and not l_ok_t:
                    ub[iz] = 0.0
                    ub[ip] = 0.0

                # Min/max power linking: p[t,m] - P_max*z[t,m] <= 0 and p[t,m] - P_min*z[t,m] >= 0
                v_max = np.zeros(n_vars)
                v_max[ip] = 1.0
                v_max[iz] = -p_max
                add_con(v_max, -np.inf, 0.0)

                if p_min > 0.0:
                    v_min = np.zeros(n_vars)
                    v_min[ip] = 1.0
                    v_min[iz] = -p_min
                    add_con(v_min, 0.0, np.inf)

                # Linearized fuel cost coefficients for (z[t,m], p[t,m])
                if m == 0:  # 100% Diesel
                    d_coef_z, d_coef_p = intercept * dt_h, slope * dt_h
                    g_coef_z, g_coef_p = 0.0, 0.0
                    l_coef_z, l_coef_p = 0.0, 0.0
                elif m == 1:  # Dual-Fuel NG
                    d_coef_z = intercept * (1.0 - eff_ng_sub) * dt_h
                    d_coef_p = slope * (1.0 - eff_ng_sub) * dt_h
                    g_coef_z = (intercept * diesel_lhv * eff_ng_sub / ng_lhv) * dt_h
                    g_coef_p = (slope * diesel_lhv * eff_ng_sub / ng_lhv) * dt_h
                    l_coef_z, l_coef_p = 0.0, 0.0
                else:  # Dual-Fuel LPG
                    d_coef_z = intercept * (1.0 - max_sub) * dt_h
                    d_coef_p = slope * (1.0 - max_sub) * dt_h
                    g_coef_z, g_coef_p = 0.0, 0.0
                    l_coef_z = (intercept * diesel_lhv * max_sub / lpg_lhv) * dt_h
                    l_coef_p = (slope * diesel_lhv * max_sub / lpg_lhv) * dt_h

                c[iz] += d_coef_z * diesel_price + g_coef_z * ng_price + l_coef_z * lpg_price
                c[ip] += d_coef_p * diesel_price + g_coef_p * ng_price + l_coef_p * lpg_price + om_rate * dt_h

                diesel_inv_vec[iz] += d_coef_z
                diesel_inv_vec[ip] += d_coef_p
                lpg_inv_vec[iz] += l_coef_z
                lpg_inv_vec[ip] += l_coef_p

            # At most one mode active per step: sum_m z[t,m] <= 1
            v_one = np.zeros(n_vars)
            for m in range(3):
                v_one[idx_z(t, m)] = 1.0
            add_con(v_one, 0.0, 1.0)

            # Power balance: sum_m p[t,m] + u[t] == demand_kw
            iu = idx_u(t)
            ub[iu] = max(0.0, d_t)
            c[iu] = self.unserved_penalty_bdt_per_kwh * dt_h
            v_bal = np.zeros(n_vars)
            for m in range(3):
                v_bal[idx_p(t, m)] = 1.0
            v_bal[iu] = 1.0
            add_con(v_bal, d_t, d_t)

            # Switching indicator s[t] >= z[t,m] - z[t-1,m]
            isw = idx_s(t)
            integrality[isw] = 1
            ub[isw] = 1.0
            c[isw] = float(cfg.switching_cost_bdt)
            for m in range(3):
                v_sw = np.zeros(n_vars)
                v_sw[isw] = 1.0
                v_sw[idx_z(t, m)] = -1.0
                if t > 0:
                    v_sw[idx_z(t - 1, m)] = 1.0
                    add_con(v_sw, 0.0, np.inf)
                else:
                    prev_active = 1.0 if state.last_mode == MODES[m] else 0.0
                    add_con(v_sw, -prev_active, np.inf)

        # Tank inventory limits
        if state.diesel_inventory_l is not None:
            add_con(diesel_inv_vec, -np.inf, float(state.diesel_inventory_l))
        if state.lpg_inventory_kg is not None:
            add_con(lpg_inv_vec, -np.inf, float(state.lpg_inventory_kg))

        res = milp(
            c=c,
            integrality=integrality,
            bounds=Bounds(lb, ub),
            constraints=LinearConstraint(np.vstack(rows_A), rows_lb, rows_ub),
        )

        if not res.success or res.x is None:
            # Safe fallback to sustainable mode
            for m in (MODE_DUAL_NG, MODE_DUAL_LPG, MODE_DIESEL):
                if generator.can_sustain_mode(
                    target_cap, m, state.gas_available_ratio, state.diesel_available,
                    state.lpg_available, state.diesel_inventory_l, state.lpg_inventory_kg, dt_h
                ):
                    return ControlDecision(mode=m, target_output_kw=target_cap)
            return ControlDecision(mode=MODE_DIESEL, target_output_kw=target_cap)

        z0 = [res.x[idx_z(0, m)] for m in range(3)]
        p0 = [res.x[idx_p(0, m)] for m in range(3)]
        best_m = int(np.argmax(z0))
        if z0[best_m] < 0.5:
            return ControlDecision(mode=MODE_DIESEL, target_output_kw=0.0)

        chosen_mode = MODES[best_m]
        chosen_kw = min(target_cap, max(0.0, float(p0[best_m])))
        return ControlDecision(mode=chosen_mode, target_output_kw=chosen_kw)
