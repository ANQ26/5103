import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

import { ArtParams } from '@/store/appStore';
import { getColorPalette, getEmotionColor } from '@/utils/colorUtils';

interface WavesSceneProps {
  params: ArtParams;
  emotion: string;
  stressLevel: number;
  relaxationIndex: number;
}

export const WavesScene = ({ params, emotion, stressLevel, relaxationIndex }: WavesSceneProps) => {
  const meshRef = useRef<THREE.Mesh>(null);
  const meshRef2 = useRef<THREE.Mesh>(null);
  const groupRef = useRef<THREE.Group>(null);
  
  const palette = getColorPalette(params.color_temperature, params.intensity);
  const emotionColor = getEmotionColor(emotion);
  
  const segments = Math.floor(100 + params.complexity * 200);
  
  const { geometry, geometry2 } = useMemo(() => {
    const planeGeometry = new THREE.PlaneGeometry(20, 20, segments, segments);
    const positionAttr = planeGeometry.getAttribute('position') as THREE.BufferAttribute;
    const positions = positionAttr.array as Float32Array;
    
    const colors = new Float32Array(positions.length);
    for (let i = 0; i < positions.length; i += 3) {
      const x = positions[i];
      const y = positions[i + 1];
      
      const distance = Math.sqrt(x * x + y * y) / 10;
      const colorMix = distance;
      
      colors[i] = palette.primary.r * (1 - colorMix * 0.5) + palette.secondary.r * colorMix * 0.5;
      colors[i + 1] = palette.primary.g * (1 - colorMix * 0.5) + palette.secondary.g * colorMix * 0.5;
      colors[i + 2] = palette.primary.b * (1 - colorMix * 0.5) + palette.secondary.b * colorMix * 0.5;
    }
    
    planeGeometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    planeGeometry.computeVertexNormals();
    
    const planeGeometry2 = new THREE.PlaneGeometry(25, 25, Math.floor(segments * 0.7), Math.floor(segments * 0.7));
    const colors2 = new Float32Array(planeGeometry2.getAttribute('position').count * 3);
    for (let i = 0; i < colors2.length; i += 3) {
      colors2[i] = emotionColor.r;
      colors2[i + 1] = emotionColor.g;
      colors2[i + 2] = emotionColor.b;
    }
    planeGeometry2.setAttribute('color', new THREE.BufferAttribute(colors2, 3));
    planeGeometry2.computeVertexNormals();
    
    return { geometry: planeGeometry, geometry2: planeGeometry2 };
  }, [segments, palette, emotionColor]);
  
  useFrame((state, delta) => {
    const time = state.clock.getElapsedTime();
    const speed = params.movement_speed;
    
    if (meshRef.current) {
      const geometry = meshRef.current.geometry;
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const normalAttr = geometry.getAttribute('normal') as THREE.BufferAttribute;
      const positions = positionAttr.array as Float32Array;
      
      const waveAmplitude = 0.5 * params.intensity;
      const waveFrequency = 2 + params.complexity * 3;
      
      const stressMod = 1 + stressLevel * 0.5;
      const relaxMod = 1 + relaxationIndex * 0.3;
      
      for (let i = 0; i < positions.length; i += 3) {
        const x = positions[i];
        const y = positions[i + 1];
        
        const wave1 = Math.sin(x * waveFrequency * 0.1 + time * speed * relaxMod) * waveAmplitude;
        const wave2 = Math.cos(y * waveFrequency * 0.15 + time * speed * 0.8 * stressMod) * waveAmplitude * 0.7;
        const wave3 = Math.sin((x + y) * waveFrequency * 0.05 + time * speed * 0.5) * waveAmplitude * 0.5;
        
        positions[i + 2] = wave1 + wave2 + wave3;
      }
      
      positionAttr.needsUpdate = true;
      geometry.computeVertexNormals();
      
      const material = meshRef.current.material as THREE.MeshPhysicalMaterial;
      const pulse = (Math.sin(time * 1.5) + 1) / 2;
      material.emissiveIntensity = 0.3 + pulse * 0.3 * params.intensity + relaxationIndex * 0.2 - stressLevel * 0.1;
    }
    
    if (meshRef2.current) {
      const geometry = meshRef2.current.geometry;
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const positions = positionAttr.array as Float32Array;
      
      const waveAmplitude = 0.3 * params.intensity;
      const waveFrequency = 1.5 + params.complexity * 2;
      
      for (let i = 0; i < positions.length; i += 3) {
        const x = positions[i];
        const y = positions[i + 1];
        
        const wave1 = Math.sin(x * waveFrequency * 0.08 + time * speed * 0.7) * waveAmplitude;
        const wave2 = Math.cos(y * waveFrequency * 0.12 + time * speed * 0.6) * waveAmplitude * 0.6;
        
        positions[i + 2] = wave1 + wave2 - 0.5;
      }
      
      positionAttr.needsUpdate = true;
      geometry.computeVertexNormals();
      
      const material = meshRef2.current.material as THREE.MeshPhysicalMaterial;
      material.emissiveIntensity = 0.2 + params.intensity * 0.2 + relaxationIndex * 0.1;
    }
    
    if (groupRef.current) {
      groupRef.current.rotation.x = -Math.PI / 2 + Math.sin(time * 0.1) * 0.05;
    }
  });
  
  return (
    <group ref={groupRef}>
      <ambientLight intensity={0.3 + params.intensity * 0.2} />
      <pointLight position={[0, 10, 0]} intensity={params.intensity * 2} color={palette.primary} />
      <pointLight position={[10, 5, 10]} intensity={params.intensity} color={palette.secondary} />
      <pointLight position={[-10, 5, -10]} intensity={params.intensity * 0.8} color={emotionColor} />
      
      <mesh ref={meshRef} geometry={geometry} rotation={[-Math.PI / 2, 0, 0]}>
        <meshPhysicalMaterial
          color={palette.primary}
          vertexColors
          metalness={0.1 + params.harmony * 0.2}
          roughness={0.2 + (1 - params.harmony) * 0.3}
          transmission={0.6 + params.harmony * 0.2}
          thickness={0.3}
          envMapIntensity={1}
          clearcoat={0.8}
          clearcoatRoughness={0.1}
          emissive={palette.primary}
          emissiveIntensity={0.5}
          transparent
          opacity={0.9}
          side={THREE.DoubleSide}
        />
      </mesh>
      
      <mesh ref={meshRef2} geometry={geometry2} rotation={[-Math.PI / 2, 0, Math.PI / 4]}>
        <meshPhysicalMaterial
          color={emotionColor}
          vertexColors
          metalness={0.2}
          roughness={0.3}
          transmission={0.7}
          thickness={0.2}
          envMapIntensity={0.8}
          clearcoat={0.5}
          emissive={emotionColor}
          emissiveIntensity={0.4}
          wireframe={params.complexity > 0.7}
          transparent
          opacity={0.6}
          side={THREE.DoubleSide}
        />
      </mesh>
    </group>
  );
};
