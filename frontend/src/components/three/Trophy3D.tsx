import React, { useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Float, Sparkles } from "@react-three/drei";
import * as THREE from "three";

const TrophyMesh: React.FC<{ color: string }> = ({ color }) => {
  const group = useRef<THREE.Group>(null);
  useFrame((_s, delta) => {
    if (group.current) group.current.rotation.y += delta * 0.8;
  });

  return (
    <Float speed={2} rotationIntensity={0.25} floatIntensity={0.5}>
      <group ref={group} scale={1.05} position={[0, -0.35, 0]}>
        {/* Pedestal */}
        <mesh position={[0, -0.55, 0]}>
          <cylinderGeometry args={[0.58, 0.7, 0.3, 24]} />
          <meshStandardMaterial color="#1e293b" metalness={0.7} roughness={0.25} />
        </mesh>
        {/* Stem */}
        <mesh position={[0, -0.15, 0]}>
          <cylinderGeometry args={[0.13, 0.24, 0.55, 20]} />
          <meshStandardMaterial color={color} metalness={0.9} roughness={0.18} emissive={color} emissiveIntensity={0.22} />
        </mesh>
        {/* Cup */}
        <mesh position={[0, 0.5, 0]}>
          <cylinderGeometry args={[0.72, 0.32, 0.85, 28]} />
          <meshStandardMaterial color={color} metalness={0.92} roughness={0.14} emissive={color} emissiveIntensity={0.3} />
        </mesh>
        {/* Rim */}
        <mesh position={[0, 0.92, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.72, 0.06, 16, 40]} />
          <meshStandardMaterial color="#fef08a" metalness={0.95} roughness={0.1} />
        </mesh>
        {/* Handles */}
        <mesh position={[-0.68, 0.55, 0]} rotation={[0, 0, 0.2]}>
          <torusGeometry args={[0.26, 0.055, 12, 24, Math.PI]} />
          <meshStandardMaterial color={color} metalness={0.9} roughness={0.18} />
        </mesh>
        <mesh position={[0.68, 0.55, 0]} rotation={[0, Math.PI, -0.2]}>
          <torusGeometry args={[0.26, 0.055, 12, 24, Math.PI]} />
          <meshStandardMaterial color={color} metalness={0.9} roughness={0.18} />
        </mesh>
      </group>
    </Float>
  );
};

export const Trophy3D: React.FC<{ variant?: "gold" | "silver" | "purple"; height?: number }> = ({
  variant = "gold",
  height = 200,
}) => {
  const color = variant === "gold" ? "#facc15" : variant === "silver" ? "#94a3b8" : "#a855f7";
  return (
    <div style={{ height }} className="w-full">
      <Canvas camera={{ position: [0, 0.4, 3.8], fov: 42 }} gl={{ alpha: true, antialias: true }}>
        <ambientLight intensity={0.8} />
        <pointLight position={[3, 4, 4]} intensity={2.2} color="#ffffff" />
        <pointLight position={[-3, -2, 2]} intensity={1.2} color={color} />
        <TrophyMesh color={color} />
        <Sparkles count={28} scale={3.2} size={2.8} speed={0.55} color={color} />
      </Canvas>
    </div>
  );
};
