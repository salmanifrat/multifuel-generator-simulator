import React, { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import type { ComponentId, StepRecord, SystemState } from "../types";

interface Props {
  state: SystemState;
  latestRecord: StepRecord | null;
  ratedPowerKw: number;
  selectedComponent: ComponentId;
  onSelectComponent: (id: ComponentId) => void;
  reduceAnimations: boolean;
  height?: number | string;
}

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return !!(
      window.WebGLRenderingContext &&
      (canvas.getContext("webgl") || canvas.getContext("experimental-webgl"))
    );
  } catch {
    return false;
  }
}

interface FlowParticlesProps {
  points: [number, number, number][];
  color: string;
  active: boolean;
  speed: number;
  count?: number;
  reduceAnimations: boolean;
}

const FlowParticles: React.FC<FlowParticlesProps> = ({
  points,
  color,
  active,
  speed,
  count = 8,
  reduceAnimations,
}) => {
  const groupRef = useRef<THREE.Group>(null);
  const curve = useMemo(
    () => new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p))),
    [points]
  );

  useFrame(({ clock }) => {
    if (!groupRef.current || !active || reduceAnimations) return;
    const tBase = clock.getElapsedTime() * speed;
    groupRef.current.children.forEach((child, idx) => {
      const u = (tBase + idx / count) % 1;
      const pos = curve.getPointAt(u);
      child.position.copy(pos);
    });
  });

  if (!active) return null;

  return (
    <group ref={groupRef}>
      {Array.from({ length: count }).map((_, idx) => {
        const initPos = curve.getPointAt(idx / count);
        return (
          <mesh key={idx} position={[initPos.x, initPos.y, initPos.z]}>
            <sphereGeometry args={[0.09, 10, 10]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.85} />
          </mesh>
        );
      })}
    </group>
  );
};

interface PipeProps {
  start: [number, number, number];
  end: [number, number, number];
  color: string;
  radius?: number;
}

const PipeSegment: React.FC<PipeProps> = ({ start, end, color, radius = 0.06 }) => {
  const { mid, length, quaternion } = useMemo(() => {
    const vStart = new THREE.Vector3(...start);
    const vEnd = new THREE.Vector3(...end);
    const dir = new THREE.Vector3().subVectors(vEnd, vStart);
    const len = dir.length();
    const midPt = new THREE.Vector3().addVectors(vStart, vEnd).multiplyScalar(0.5);
    const quat = new THREE.Quaternion().setFromUnitVectors(
      new THREE.Vector3(0, 1, 0),
      dir.clone().normalize()
    );
    return { mid: midPt, length: len, quaternion: quat };
  }, [start, end]);

  return (
    <mesh position={mid} quaternion={quaternion}>
      <cylinderGeometry args={[radius, radius, length, 12]} />
      <meshStandardMaterial color={color} metalness={0.5} roughness={0.4} />
    </mesh>
  );
};

const SceneContent: React.FC<Props> = ({
  state,
  latestRecord,
  ratedPowerKw,
  selectedComponent,
  onSelectComponent,
  reduceAnimations,
}) => {
  const fanRef = useRef<THREE.Group>(null);
  const isRunning = state.last_output_kw > 0;
  const loadRatio = ratedPowerKw > 0 ? Math.min(1, state.last_output_kw / ratedPowerKw) : 0;

  const ngConsuming = (latestRecord?.ng_m3 ?? 0) > 0 && isRunning;
  const dieselConsuming = (latestRecord?.diesel_l ?? 0) > 0 && isRunning;
  const lpgConsuming = (latestRecord?.lpg_kg ?? 0) > 0 && isRunning;

  useFrame((_, delta) => {
    if (fanRef.current && isRunning && !reduceAnimations) {
      fanRef.current.rotation.z += delta * (3.0 + loadRatio * 8.0);
    }
  });

  const genStatusColor =
    state.generator_status === "running"
      ? "#39C98A"
      : state.generator_status === "constrained"
      ? "#F0B44D"
      : state.generator_status === "offline_no_fuel"
      ? "#F06464"
      : "#64748B";

  const factoryLit = state.demand_kw > 0 && state.last_output_kw > 0;
  const hasUnserved = state.last_unserved_kw > 0.01;

  return (
    <>
      <color attach="background" args={["#0B1118"]} />
      <ambientLight intensity={0.55} />
      <directionalLight position={[10, 14, 10]} intensity={1.1} castShadow />
      <pointLight position={[0, 4, 0]} intensity={0.4} color="#4DA3FF" />

      {/* Industrial Concrete Pad & Grid */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} receiveShadow>
        <planeGeometry args={[26, 18]} />
        <meshStandardMaterial color="#101822" roughness={0.9} />
      </mesh>
      <gridHelper args={[24, 24, "#263746", "#162230"]} position={[0, 0, 0]} />

      {/* 1. NATURAL GAS PIPELINE (Back-Left -> Generator) */}
      <group onClick={(e) => { e.stopPropagation(); onSelectComponent("gas"); }}>
        <mesh position={[-6.2, 0.7, -2.5]} castShadow>
          <boxGeometry args={[1.1, 1.4, 1.1]} />
          <meshStandardMaterial
            color={selectedComponent === "gas" ? "#36C98F" : "#1c332b"}
            metalness={0.35}
            roughness={0.5}
          />
        </mesh>
        {/* Gas Valve Wheel */}
        <mesh position={[-3.4, 0.95, -2.5]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.28, 0.06, 10, 20]} />
          <meshStandardMaterial color={state.gas_switch_active ? "#36C98F" : "#F06464"} />
        </mesh>
        <PipeSegment
          start={[-5.6, 0.65, -2.5]}
          end={[-1.4, 0.65, -1.2]}
          color={state.gas_switch_active ? "#2a8c67" : "#4b5563"}
        />
        <FlowParticles
          points={[[-5.6, 0.65, -2.5], [-3.5, 0.65, -1.85], [-1.4, 0.65, -1.2]]}
          color="#36C98F"
          active={ngConsuming && state.gas_switch_active}
          speed={0.35 + 0.45 * state.gas_available_ratio}
          count={7}
          reduceAnimations={reduceAnimations}
        />
        <Html position={[-6.2, 1.75, -2.5]} center>
          <div style={{ background: "rgba(11,17,24,0.88)", border: "1px solid #263746", padding: "3px 7px", borderRadius: 5, fontSize: 10.5, color: "#E8EEF4", whiteSpace: "nowrap" }}>
            <span style={{ color: "#36C98F", fontWeight: 700 }}>NG</span> {state.gas_flow_m3_hr.toFixed(1)} m³/h
          </div>
        </Html>
      </group>

      {/* 2. DIESEL STORAGE TANK & LINE (Mid-Left -> Generator) */}
      <group onClick={(e) => { e.stopPropagation(); onSelectComponent("diesel"); }}>
        <mesh position={[-6.2, 0.75, 0.2]} rotation={[0, 0, Math.PI / 2]} castShadow>
          <cylinderGeometry args={[0.65, 0.65, 1.8, 20]} />
          <meshStandardMaterial
            color={selectedComponent === "diesel" ? "#E6A84A" : state.diesel_available ? "#5a421c" : "#3a2323"}
            metalness={0.45}
            roughness={0.45}
          />
        </mesh>
        <PipeSegment
          start={[-5.3, 0.55, 0.2]}
          end={[-1.5, 0.55, 0.1]}
          color={state.diesel_available ? "#b58132" : "#4b5563"}
        />
        <FlowParticles
          points={[[-5.3, 0.55, 0.2], [-3.4, 0.55, 0.15], [-1.5, 0.55, 0.1]]}
          color="#E6A84A"
          active={dieselConsuming}
          speed={0.5}
          count={6}
          reduceAnimations={reduceAnimations}
        />
        <Html position={[-6.2, 1.7, 0.2]} center>
          <div style={{ background: "rgba(11,17,24,0.88)", border: "1px solid #263746", padding: "3px 7px", borderRadius: 5, fontSize: 10.5, color: "#E8EEF4", whiteSpace: "nowrap" }}>
            <span style={{ color: "#E6A84A", fontWeight: 700 }}>Diesel</span> {state.diesel_available ? `${(latestRecord?.diesel_l ?? 0).toFixed(1)} L` : "OUT"}
          </div>
        </Html>
      </group>

      {/* 3. LPG STORAGE TANK & LINE (Front-Left -> Generator) */}
      <group onClick={(e) => { e.stopPropagation(); onSelectComponent("lpg"); }}>
        <mesh position={[-6.2, 0.85, 2.8]} rotation={[0, 0, Math.PI / 2]} castShadow>
          <capsuleGeometry args={[0.52, 1.2, 8, 16]} />
          <meshStandardMaterial
            color={selectedComponent === "lpg" ? "#A78BFA" : state.lpg_available ? "#3d2f66" : "#3a2323"}
            metalness={0.4}
            roughness={0.45}
          />
        </mesh>
        <PipeSegment
          start={[-5.3, 0.65, 2.8]}
          end={[-1.4, 0.65, 1.1]}
          color={state.lpg_available ? "#7c5fd1" : "#4b5563"}
        />
        <FlowParticles
          points={[[-5.3, 0.65, 2.8], [-3.4, 0.65, 1.95], [-1.4, 0.65, 1.1]]}
          color="#A78BFA"
          active={lpgConsuming}
          speed={0.5}
          count={6}
          reduceAnimations={reduceAnimations}
        />
        <Html position={[-6.2, 1.7, 2.8]} center>
          <div style={{ background: "rgba(11,17,24,0.88)", border: "1px solid #263746", padding: "3px 7px", borderRadius: 5, fontSize: 10.5, color: "#E8EEF4", whiteSpace: "nowrap" }}>
            <span style={{ color: "#A78BFA", fontWeight: 700 }}>LPG</span> {state.lpg_available ? `${(latestRecord?.lpg_kg ?? 0).toFixed(1)} kg` : "OUT"}
          </div>
        </Html>
      </group>

      {/* 4. CATERPILLAR C15 MULTIFUEL GENERATOR (Center) */}
      <group position={[0, 0, 0]} onClick={(e) => { e.stopPropagation(); onSelectComponent("generator"); }}>
        {/* Skid Base */}
        <mesh position={[0, 0.15, 0]} castShadow>
          <boxGeometry args={[3.4, 0.3, 1.9]} />
          <meshStandardMaterial color="#1b2634" metalness={0.6} roughness={0.4} />
        </mesh>
        {/* Main Enclosure */}
        <mesh position={[-0.2, 1.05, 0]} castShadow>
          <boxGeometry args={[2.5, 1.5, 1.5]} />
          <meshStandardMaterial
            color={selectedComponent === "generator" ? "#f5b83d" : "#c88d1e"}
            metalness={0.35}
            roughness={0.45}
          />
        </mesh>
        {/* Alternator Housing */}
        <mesh position={[1.25, 0.95, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
          <cylinderGeometry args={[0.58, 0.58, 0.75, 20]} />
          <meshStandardMaterial color="#2a3b4d" metalness={0.55} roughness={0.35} />
        </mesh>
        {/* Exhaust Stack */}
        <mesh position={[-0.7, 2.2, -0.35]} castShadow>
          <cylinderGeometry args={[0.12, 0.14, 1.1, 14]} />
          <meshStandardMaterial color="#475569" metalness={0.7} roughness={0.3} />
        </mesh>
        {/* Control Panel Indicator */}
        <mesh position={[0.4, 1.1, 0.77]}>
          <boxGeometry args={[0.55, 0.45, 0.05]} />
          <meshStandardMaterial color={genStatusColor} emissive={genStatusColor} emissiveIntensity={0.65} />
        </mesh>
        {/* Rotating Cooling Fan */}
        <group ref={fanRef} position={[-1.47, 1.05, 0]} rotation={[0, Math.PI / 2, 0]}>
          <mesh>
            <boxGeometry args={[0.9, 0.14, 0.04]} />
            <meshStandardMaterial color="#94a3b8" />
          </mesh>
          <mesh rotation={[0, 0, Math.PI / 2]}>
            <boxGeometry args={[0.9, 0.14, 0.04]} />
            <meshStandardMaterial color="#94a3b8" />
          </mesh>
        </group>
        <Html position={[0, 2.9, 0]} center>
          <div style={{ background: "rgba(11,17,24,0.92)", border: `1px solid ${genStatusColor}`, padding: "4px 9px", borderRadius: 6, fontSize: 11, color: "#E8EEF4", whiteSpace: "nowrap", textAlign: "center" }}>
            <div style={{ fontWeight: 700 }}>Cat C15 · {state.last_output_kw.toFixed(0)} / {ratedPowerKw.toFixed(0)} kW</div>
            <div style={{ fontSize: 10, color: genStatusColor }}>{state.last_mode ?? "Standby"}</div>
          </div>
        </Html>
      </group>

      {/* 5. ELECTRICAL TRANSMISSION & SWITCHGEAR (Generator -> Factory) */}
      <group>
        <PipeSegment start={[1.6, 1.0, 0]} end={[4.4, 1.0, 0]} color="#2b5580" radius={0.07} />
        {/* Factory Switchgear Cabinet */}
        <mesh position={[4.15, 0.7, 0.55]} castShadow>
          <boxGeometry args={[0.55, 1.4, 0.55]} />
          <meshStandardMaterial color="#1f3142" metalness={0.5} roughness={0.4} />
        </mesh>
        <FlowParticles
          points={[[1.6, 1.0, 0], [3.0, 1.0, 0], [4.4, 1.0, 0]]}
          color="#4DA3FF"
          active={isRunning}
          speed={0.3 + loadRatio * 0.8}
          count={Math.max(4, Math.round(4 + loadRatio * 6))}
          reduceAnimations={reduceAnimations}
        />
        <Html position={[3.0, 1.55, 0]} center>
          <div style={{ background: "rgba(11,17,24,0.88)", border: `1px solid ${hasUnserved ? "#F06464" : "#263746"}`, padding: "3px 7px", borderRadius: 5, fontSize: 10.5, color: "#E8EEF4", whiteSpace: "nowrap" }}>
            <span style={{ color: "#4DA3FF", fontWeight: 700 }}>{state.last_output_kw.toFixed(0)} kW</span>
            {hasUnserved && <span style={{ color: "#F06464", marginLeft: 6 }}>(-{state.last_unserved_kw.toFixed(0)} kW unserved)</span>}
          </div>
        </Html>
      </group>

      {/* 6. RMG FACTORY BUILDING (Right) */}
      <group position={[6.2, 0, 0]} onClick={(e) => { e.stopPropagation(); onSelectComponent("factory"); }}>
        <mesh position={[0, 1.25, 0]} castShadow receiveShadow>
          <boxGeometry args={[3.6, 2.5, 4.4]} />
          <meshStandardMaterial
            color={selectedComponent === "factory" ? "#264666" : "#1a2838"}
            metalness={0.25}
            roughness={0.7}
          />
        </mesh>
        {/* Roof Bay */}
        <mesh position={[0, 2.65, 0]} castShadow>
          <boxGeometry args={[3.8, 0.3, 4.6]} />
          <meshStandardMaterial color="#243447" metalness={0.35} roughness={0.5} />
        </mesh>
        {/* Factory Operational Window Strip */}
        <mesh position={[-1.82, 1.35, 0]}>
          <boxGeometry args={[0.04, 0.65, 3.4]} />
          <meshStandardMaterial
            color={hasUnserved ? "#F0B44D" : factoryLit ? "#4DA3FF" : "#1e293b"}
            emissive={hasUnserved ? "#F0B44D" : factoryLit ? "#4DA3FF" : "#000000"}
            emissiveIntensity={factoryLit ? 0.55 : 0}
          />
        </mesh>
        <Html position={[0, 3.3, 0]} center>
          <div style={{ background: "rgba(11,17,24,0.92)", border: `1px solid ${hasUnserved ? "#F06464" : "#263746"}`, padding: "4px 9px", borderRadius: 6, fontSize: 11, color: "#E8EEF4", whiteSpace: "nowrap", textAlign: "center" }}>
            <div style={{ fontWeight: 700 }}>RMG Factory</div>
            <div style={{ fontSize: 10, color: "#94A3B3" }}>Demand: {state.demand_kw.toFixed(1)} kW</div>
          </div>
        </Html>
      </group>

      <OrbitControls
        enablePan={true}
        enableZoom={true}
        minDistance={6}
        maxDistance={22}
        maxPolarAngle={Math.PI / 2.15}
      />
    </>
  );
};

const Fallback2DView: React.FC<Props> = ({
  state,
  latestRecord,
  ratedPowerKw,
  onSelectComponent,
}) => {
  const hasUnserved = state.last_unserved_kw > 0.01;
  return (
    <div style={{ padding: 18, background: "#0B1118", borderRadius: 8, border: "1px solid #263746" }}>
      <div style={{ fontSize: 12, color: "#94A3B3", marginBottom: 12 }}>
        2D Schematic View (WebGL unavailable or disabled — click any component to inspect)
      </div>
      <div className="grid-3" style={{ alignItems: "center" }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <button className="panel-elevated" style={{ textAlign: "left", cursor: "pointer", borderColor: "#36C98F" }} onClick={() => onSelectComponent("gas")}>
            <div style={{ color: "#36C98F", fontWeight: 700, fontSize: 12 }}>Natural Gas Pipeline</div>
            <div style={{ fontSize: 13 }}>{state.gas_flow_m3_hr.toFixed(1)} m³/hr ({state.gas_switch_active ? "USABLE" : "OFF"})</div>
          </button>
          <button className="panel-elevated" style={{ textAlign: "left", cursor: "pointer", borderColor: "#E6A84A" }} onClick={() => onSelectComponent("diesel")}>
            <div style={{ color: "#E6A84A", fontWeight: 700, fontSize: 12 }}>Diesel Supply</div>
            <div style={{ fontSize: 13 }}>{state.diesel_available ? `${(latestRecord?.diesel_l ?? 0).toFixed(1)} L/step` : "UNAVAILABLE"}</div>
          </button>
          <button className="panel-elevated" style={{ textAlign: "left", cursor: "pointer", borderColor: "#A78BFA" }} onClick={() => onSelectComponent("lpg")}>
            <div style={{ color: "#A78BFA", fontWeight: 700, fontSize: 12 }}>LPG Storage</div>
            <div style={{ fontSize: 13 }}>{state.lpg_available ? `${(latestRecord?.lpg_kg ?? 0).toFixed(1)} kg/step` : "UNAVAILABLE"}</div>
          </button>
        </div>
        <button className="panel-elevated" style={{ textAlign: "center", cursor: "pointer", padding: 20, borderColor: "#E6A84A" }} onClick={() => onSelectComponent("generator")}>
          <div style={{ fontWeight: 700, fontSize: 14 }}>Caterpillar C15 ({ratedPowerKw.toFixed(0)} kW)</div>
          <div style={{ color: "#39C98A", fontSize: 12, marginTop: 4 }}>{state.generator_status.toUpperCase()}</div>
          <div style={{ fontSize: 12, color: "#94A3B3", marginTop: 4 }}>{state.last_mode ?? "Standby"}</div>
          <div style={{ fontSize: 18, fontWeight: 700, color: "#4DA3FF", marginTop: 8 }}>{state.last_output_kw.toFixed(1)} kW</div>
        </button>
        <button className="panel-elevated" style={{ textAlign: "center", cursor: "pointer", padding: 20, borderColor: hasUnserved ? "#F06464" : "#4DA3FF" }} onClick={() => onSelectComponent("factory")}>
          <div style={{ fontWeight: 700, fontSize: 14 }}>RMG Factory</div>
          <div style={{ fontSize: 13, marginTop: 6 }}>Demand: <b>{state.demand_kw.toFixed(1)} kW</b></div>
          <div style={{ fontSize: 12, color: hasUnserved ? "#F06464" : "#39C98A", marginTop: 4 }}>
            {hasUnserved ? `Unserved: ${state.last_unserved_kw.toFixed(1)} kW` : "All demand satisfied"}
          </div>
        </button>
      </div>
    </div>
  );
};

export const DigitalTwin3D: React.FC<Props> = (props) => {
  const [webglOk, setWebglOk] = useState(true);
  const height = props.height ?? 520;

  useEffect(() => {
    setWebglOk(hasWebGL());
  }, []);

  if (!webglOk) {
    return <Fallback2DView {...props} />;
  }

  return (
    <div style={{ width: "100%", height, borderRadius: 10, overflow: "hidden", border: "1px solid #263746", position: "relative" }}>
      <Canvas shadows camera={{ position: [0, 7.5, 11.5], fov: 44 }}>
        <SceneContent {...props} />
      </Canvas>
      <div style={{ position: "absolute", bottom: 10, left: 12, background: "rgba(11,17,24,0.85)", border: "1px solid #263746", borderRadius: 6, padding: "5px 10px", fontSize: 11.5, color: "#94A3B3" }}>
        Drag to orbit · Scroll to zoom · Click equipment to inspect
      </div>
    </div>
  );
};
