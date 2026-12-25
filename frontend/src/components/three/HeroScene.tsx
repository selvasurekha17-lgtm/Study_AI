import React, { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Float, Html, MeshDistortMaterial, Sparkles } from "@react-three/drei";
import * as THREE from "three";

const AtomModel: React.FC = () => {
  const ring1 = useRef<THREE.Mesh>(null);
  const ring2 = useRef<THREE.Mesh>(null);
  const ring3 = useRef<THREE.Mesh>(null);

  useFrame((state, delta) => {
    if (ring1.current) ring1.current.rotation.z += delta * 0.65;
    if (ring2.current) ring2.current.rotation.x += delta * 0.52;
    if (ring3.current) ring3.current.rotation.y += delta * 0.7;
  });

  return (
    <group position={[-1.9, 0.9, -0.5]} scale={0.78}>
      <mesh>
        <sphereGeometry args={[0.34, 24, 24]} />
        <meshStandardMaterial color="#38bdf8" emissive="#2563eb" emissiveIntensity={1.2} />
      </mesh>
      <mesh ref={ring1} rotation={[0.4, 0.2, 0]}>
        <torusGeometry args={[1.05, 0.035, 16, 64]} />
        <meshStandardMaterial color="#60a5fa" emissive="#3b82f6" emissiveIntensity={0.8} />
      </mesh>
      <mesh ref={ring2} rotation={[1.2, 0.6, 0.5]}>
        <torusGeometry args={[1.05, 0.035, 16, 64]} />
        <meshStandardMaterial color="#a855f7" emissive="#9333ea" emissiveIntensity={0.9} />
      </mesh>
      <mesh ref={ring3} rotation={[0.2, 1.4, 1.0]}>
        <torusGeometry args={[1.05, 0.035, 16, 64]} />
        <meshStandardMaterial color="#22d3ee" emissive="#06b6d4" emissiveIntensity={0.8} />
      </mesh>
    </group>
  );
};

const MoleculeModel: React.FC = () => {
  const group = useRef<THREE.Group>(null);
  useFrame((_state, delta) => {
    if (group.current) {
      group.current.rotation.y += delta * 0.35;
      group.current.rotation.x += delta * 0.12;
    }
  });

  const nodes: [number, number, number, string][] = [
    [0, 0, 0, "#a855f7"],
    [0.85, 0.55, 0.1, "#38bdf8"],
    [-0.85, 0.55, -0.1, "#22d3ee"],
    [0, -0.95, 0.25, "#10b981"],
    [0.5, -0.25, -0.8, "#f97316"],
  ];

  return (
    <group ref={group} position={[2.1, -0.65, -0.8]} scale={0.9}>
      {nodes.map(([x, y, z, color], i) => (
        <React.Fragment key={i}>
          <mesh position={[x, y, z]}>
            <sphereGeometry args={[i === 0 ? 0.32 : 0.2, 20, 20]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.5} roughness={0.25} metalness={0.4} />
          </mesh>
          {i > 0 && (
            <mesh
              position={[x / 2, y / 2, z / 2]}
              quaternion={new THREE.Quaternion().setFromUnitVectors(
                new THREE.Vector3(0, 1, 0),
                new THREE.Vector3(x, y, z).normalize()
              )}
            >
              <cylinderGeometry args={[0.045, 0.045, Math.hypot(x, y, z), 12]} />
              <meshStandardMaterial color="#cbd5e1" metalness={0.6} roughness={0.3} />
            </mesh>
          )}
        </React.Fragment>
      ))}
    </group>
  );
};

const FloatingBook: React.FC = () => (
  <Float speed={1.8} rotationIntensity={0.45} floatIntensity={0.65}>
    <group position={[1.9, 1.35, -1.2]} rotation={[0.3, -0.5, 0.15]}>
      {/* Cover */}
      <mesh>
        <boxGeometry args={[1.15, 0.22, 1.45]} />
        <meshStandardMaterial color="#1d4ed8" metalness={0.35} roughness={0.3} />
      </mesh>
      {/* Pages */}
      <mesh position={[0.05, 0, 0]}>
        <boxGeometry args={[1.05, 0.16, 1.35]} />
        <meshStandardMaterial color="#e2e8f0" roughness={0.8} />
      </mesh>
      {/* Glow Spine */}
      <mesh position={[-0.57, 0, 0]}>
        <boxGeometry args={[0.06, 0.24, 1.47]} />
        <meshStandardMaterial color="#a855f7" emissive="#a855f7" emissiveIntensity={1.1} />
      </mesh>
    </group>
  </Float>
);

const CentralCore: React.FC = () => {
  const ref = useRef<THREE.Mesh>(null);
  useFrame((_state, delta) => {
    if (ref.current) {
      ref.current.rotation.y += delta * 0.22;
      ref.current.rotation.x += delta * 0.1;
    }
  });
  return (
    <mesh ref={ref} position={[0, 0, -2.1]}>
      <icosahedronGeometry args={[1.35, 1]} />
      <MeshDistortMaterial
        color="#3b82f6"
        emissive="#4f46e5"
        emissiveIntensity={0.45}
        wireframe
        distort={0.28}
        speed={1.8}
        transparent
        opacity={0.42}
      />
    </mesh>
  );
};

const FloatingEquations: React.FC = () => {
  const items = useMemo(
    () => [
      { pos: [-2.4, -1.15, -0.4] as [number, number, number], text: "E = E° − (0.059/n) log Q", color: "text-cyan-300" },
      { pos: [0.1, 1.85, -1.5] as [number, number, number], text: "∮ E·dA = q / ε₀", color: "text-blue-300" },
      { pos: [-0.2, -1.7, -1.0] as [number, number, number], text: "∫ eˣ[f(x)+f′(x)]dx", color: "text-purple-300" },
    ],
    []
  );
  return (
    <>
      {items.map((it, idx) => (
        <Float key={idx} speed={1.5 + idx * 0.3} floatIntensity={0.4} rotationIntensity={0.1}>
          <Html position={it.pos} center distanceFactor={8} zIndexRange={[1, 0]}>
            <div
              className={`px-3 py-1 rounded-lg bg-navy-950/75 border border-white/15 backdrop-blur-md text-xs font-mono whitespace-nowrap shadow-glow select-none pointer-events-none ${it.color}`}
            >
              {it.text}
            </div>
          </Html>
        </Float>
      ))}
    </>
  );
};

export const HeroScene: React.FC<{ reducedMotion?: boolean }> = ({ reducedMotion = false }) => {
  if (reducedMotion) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-electric-600/15 via-navy-900/40 to-neon-purple/20 rounded-3xl border border-white/10">
        <div className="text-center p-8">
          <div className="text-4xl font-display font-bold text-gradient mb-2">CBSE 12</div>
          <p className="text-sm text-slate-300">Reduced motion mode active</p>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full h-full min-h-[340px] lg:min-h-[460px]">
      <Canvas
        dpr={[1, 1.5]}
        camera={{ position: [0, 0, 6.2], fov: 42 }}
        gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      >
        <ambientLight intensity={0.65} />
        <pointLight position={[5, 5, 5]} intensity={1.8} color="#60a5fa" />
        <pointLight position={[-5, -4, 3]} intensity={1.5} color="#a855f7" />
        <CentralCore />
        <Float speed={1.4} floatIntensity={0.45}>
          <AtomModel />
        </Float>
        <Float speed={1.2} floatIntensity={0.5}>
          <MoleculeModel />
        </Float>
        <FloatingBook />
        <FloatingEquations />
        <Sparkles count={70} scale={[9, 6, 6]} size={2.2} speed={0.35} color="#60a5fa" opacity={0.65} />
      </Canvas>
    </div>
  );
};
