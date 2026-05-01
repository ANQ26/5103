import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

import { ArtParams } from '@/store/appStore';
import { getColorPalette, getEmotionColor, interpolateColors } from '@/utils/colorUtils';

interface FractalSceneProps {
  params: ArtParams;
  emotion: string;
  stressLevel: number;
  relaxationIndex: number;
}

export const FractalScene = ({ params, emotion, stressLevel, relaxationIndex }: FractalSceneProps) => {
  const meshRef = useRef<THREE.Mesh>(null);
  const meshRef2 = useRef<THREE.Mesh>(null);
  const meshRef3 = useRef<THREE.Mesh>(null);
  const groupRef = useRef<THREE.Group>(null);
  
  const palette = getColorPalette(params.color_temperature, params.intensity);
  const emotionColor = getEmotionColor(emotion);
  
  const complexity = Math.floor(3 + params.complexity * 4);
  
  const { geometry, geometry2, geometry3 } = useMemo(() => {
    const createIcosahedronGeometry = (detail: number) => {
      const geometry = new THREE.IcosahedronGeometry(3, detail);
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const positions = positionAttr.array as Float32Array;
      
      for (let i = 0; i < positions.length; i += 3) {
        const x = positions[i];
        const y = positions[i + 1];
        const z = positions[i + 2];
        
        const noise = Math.sin(x * 2) * Math.cos(y * 2) * Math.sin(z * 2) * 0.5;
        const factor = 1 + noise * params.harmony * 0.3;
        
        positions[i] = x * factor;
        positions[i + 1] = y * factor;
        positions[i + 2] = z * factor;
      }
      
      geometry.computeVertexNormals();
      return geometry;
    };
    
    const geo1 = createIcosahedronGeometry(complexity);
    const geo2 = createIcosahedronGeometry(Math.max(0, complexity - 1));
    const geo3 = createIcosahedronGeometry(Math.max(0, complexity - 2));
    
    return { geometry: geo1, geometry2: geo2, geometry3: geo3 };
  }, [complexity, params.harmony]);
  
  useFrame((state, delta) => {
    const time = state.clock.getElapsedTime();
    const speed = params.movement_speed;
    
    if (meshRef.current) {
      meshRef.current.rotation.x += delta * speed * 0.1;
      meshRef.current.rotation.y += delta * speed * 0.15;
      
      const pulse = (Math.sin(time * 2) + 1) / 2;
      const stressScale = 1 + stressLevel * 0.2;
      const relaxScale = 1 + relaxationIndex * 0.1;
      const scale = 1 + pulse * params.intensity * 0.2 * relaxScale / stressScale;
      
      meshRef.current.scale.setScalar(scale);
      
      const material = meshRef.current.material as THREE.MeshPhysicalMaterial;
      const intensity = 0.3 + params.intensity * 0.4 + relaxationIndex * 0.3 - stressLevel * 0.2;
      material.emissiveIntensity = Math.max(0.1, intensity);
      
      const hueShift = Math.sin(time * 0.1) * 0.1 * params.color_temperature;
      const color = palette.primary.clone().offsetHSL(hueShift, 0, 0);
      material.color.copy(color);
    }
    
    if (meshRef2.current) {
      meshRef2.current.rotation.x -= delta * speed * 0.08;
      meshRef2.current.rotation.z += delta * speed * 0.12;
      
      const pulse = (Math.sin(time * 2.5 + 1) + 1) / 2;
      const scale = 0.7 + pulse * params.intensity * 0.15;
      meshRef2.current.scale.setScalar(scale);
      
      const material = meshRef2.current.material as THREE.MeshPhysicalMaterial;
      material.emissiveIntensity = 0.2 + params.intensity * 0.3;
    }
    
    if (meshRef3.current) {
      meshRef3.current.rotation.y -= delta * speed * 0.1;
      meshRef3.current.rotation.x += delta * speed * 0.05;
      
      const pulse = (Math.sin(time * 3 + 2) + 1) / 2;
      const scale = 0.4 + pulse * params.intensity * 0.1;
      meshRef3.current.scale.setScalar(scale);
      
      const material = meshRef3.current.material as THREE.MeshPhysicalMaterial;
      material.emissiveIntensity = 0.15 + params.intensity * 0.25;
    }
    
    if (groupRef.current) {
      groupRef.current.position.y = Math.sin(time * 0.5) * 0.5;
    }
  });
  
  return (
    <group ref={groupRef}>
      <ambientLight intensity={0.2 + params.intensity * 0.2} />
      <pointLight position={[5, 5, 5]} intensity={params.intensity * 2} color={palette.primary} />
      <pointLight position={[-5, -5, -5]} intensity={params.intensity} color={palette.secondary} />
      <pointLight position={[0, 5, -5]} intensity={params.intensity * 0.8} color={emotionColor} />
      
      <mesh ref={meshRef} geometry={geometry}>
        <meshPhysicalMaterial
          color={palette.primary}
          metalness={0.1 + params.harmony * 0.3}
          roughness={0.1 + (1 - params.harmony) * 0.4}
          transmission={0.5 + params.harmony * 0.3}
          thickness={0.5}
          envMapIntensity={1}
          clearcoat={1}
          clearcoatRoughness={0.1}
          emissive={palette.primary}
          emissiveIntensity={0.5}
          transparent
          opacity={0.9}
        />
      </mesh>
      
      <mesh ref={meshRef2} geometry={geometry2}>
        <meshPhysicalMaterial
          color={palette.secondary}
          metalness={0.2 + params.harmony * 0.2}
          roughness={0.2 + (1 - params.harmony) * 0.3}
          transmission={0.6 + params.harmony * 0.2}
          thickness={0.3}
          envMapIntensity={0.8}
          clearcoat={0.8}
          clearcoatRoughness={0.15}
          emissive={palette.secondary}
          emissiveIntensity={0.4}
          wireframe={params.complexity > 0.5}
          transparent
          opacity={0.8}
        />
      </mesh>
      
      <mesh ref={meshRef3} geometry={geometry3}>
        <meshPhysicalMaterial
          color={emotionColor}
          metalness={0.3}
          roughness={0.3}
          transmission={0.7}
          thickness={0.2}
          envMapIntensity={0.6}
          clearcoat={0.5}
          emissive={emotionColor}
          emissiveIntensity={0.6}
          wireframe
          transparent
          opacity={0.7}
        />
      </mesh>
    </group>
  );
};
