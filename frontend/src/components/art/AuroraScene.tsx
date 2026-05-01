import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

import { ArtParams } from '@/store/appStore';
import { getColorPalette, getEmotionColor, interpolateColors } from '@/utils/colorUtils';

interface AuroraSceneProps {
  params: ArtParams;
  emotion: string;
  stressLevel: number;
  relaxationIndex: number;
}

export const AuroraScene = ({ params, emotion, stressLevel, relaxationIndex }: AuroraSceneProps) => {
  const pointsRef = useRef<THREE.Points>(null);
  const linesRef = useRef<THREE.LineSegments>(null);
  const meshRef = useRef<THREE.Mesh>(null);
  const groupRef = useRef<THREE.Group>(null);
  
  const palette = getColorPalette(params.color_temperature, params.intensity);
  const emotionColor = getEmotionColor(emotion);
  
  const particleCount = Math.floor(2000 + params.complexity * 4000);
  const curveCount = Math.floor(5 + params.complexity * 10);
  
  const { positions, colors } = useMemo(() => {
    const positions = new Float32Array(particleCount * 3);
    const colors = new Float32Array(particleCount * 3);
    
    for (let i = 0; i < particleCount; i++) {
      const i3 = i * 3;
      
      const radius = Math.random() * 12;
      const angle = Math.random() * Math.PI * 2;
      const height = (Math.random() - 0.5) * 8;
      
      positions[i3] = Math.cos(angle) * radius;
      positions[i3 + 1] = height;
      positions[i3 + 2] = Math.sin(angle) * radius;
      
      const colorMix = Math.random();
      let particleColor: THREE.Color;
      
      const rand = Math.random();
      if (rand < 0.4) {
        particleColor = interpolateColors(palette.primary, palette.secondary, colorMix);
      } else if (rand < 0.7) {
        particleColor = interpolateColors(palette.secondary, emotionColor, colorMix);
      } else {
        particleColor = interpolateColors(palette.primary, palette.accent, colorMix);
      }
      
      colors[i3] = particleColor.r;
      colors[i3 + 1] = particleColor.g;
      colors[i3 + 2] = particleColor.b;
    }
    
    return { positions, colors };
  }, [particleCount, palette, emotionColor]);
  
  const { curveGeometry } = useMemo(() => {
    const positions: number[] = [];
    const colors: number[] = [];
    
    for (let c = 0; c < curveCount; c++) {
      const segments = Math.floor(50 + params.complexity * 50);
      const startY = -4 + (c / curveCount) * 8;
      const amplitude = 2 + Math.random() * 3;
      const frequency = 1 + Math.random() * 2;
      const phase = Math.random() * Math.PI * 2;
      
      const curveColor = interpolateColors(
        palette.primary,
        emotionColor,
        c / curveCount
      );
      
      for (let i = 0; i < segments; i++) {
        const t = i / segments;
        const x = -10 + t * 20;
        const y = startY + Math.sin(x * frequency * 0.3 + phase) * amplitude;
        const z = (c / curveCount - 0.5) * 4;
        
        positions.push(x, y, z);
        
        if (i < segments - 1) {
          const t2 = (i + 1) / segments;
          const x2 = -10 + t2 * 20;
          const y2 = startY + Math.sin(x2 * frequency * 0.3 + phase) * amplitude;
          const z2 = (c / curveCount - 0.5) * 4;
          
          positions.push(x2, y2, z2);
          
          colors.push(curveColor.r, curveColor.g, curveColor.b);
          colors.push(curveColor.r, curveColor.g, curveColor.b);
        }
      }
    }
    
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
    
    return { curveGeometry: geometry };
  }, [curveCount, params.complexity, palette, emotionColor]);
  
  const planeGeometry = useMemo(() => {
    const geometry = new THREE.PlaneGeometry(30, 30, 60, 60);
    const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
    const positions = positionAttr.array as Float32Array;
    
    const colors = new Float32Array(positions.length);
    for (let i = 0; i < positions.length; i += 3) {
      const x = positions[i];
      const y = positions[i + 1];
      
      const distance = Math.sqrt(x * x + y * y) / 15;
      const colorMix = Math.min(distance, 1);
      
      const color = interpolateColors(palette.primary, palette.secondary, colorMix);
      
      colors[i] = color.r;
      colors[i + 1] = color.g;
      colors[i + 2] = color.b;
    }
    
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    geometry.computeVertexNormals();
    
    return geometry;
  }, [palette]);
  
  useFrame((state, delta) => {
    const time = state.clock.getElapsedTime();
    const speed = params.movement_speed;
    
    if (pointsRef.current) {
      const geometry = pointsRef.current.geometry;
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const colorAttr = geometry.getAttribute('color') as THREE.BufferAttribute;
      const positions = positionAttr.array as Float32Array;
      
      const stressMod = 1 + stressLevel * 0.4;
      const relaxMod = 1 + relaxationIndex * 0.3;
      
      for (let i = 0; i < particleCount; i++) {
        const i3 = i * 3;
        
        const x = positions[i3];
        const y = positions[i3 + 1];
        const z = positions[i3 + 2];
        
        const waveX = Math.sin(time * speed * 0.3 + x * 0.1 + z * 0.1) * 0.02 * params.intensity * relaxMod;
        const waveY = Math.cos(time * speed * 0.2 + y * 0.15 + x * 0.05) * 0.03 * params.intensity * stressMod;
        const waveZ = Math.sin(time * speed * 0.25 + z * 0.1 + y * 0.05) * 0.015 * params.intensity;
        
        positions[i3] += waveX;
        positions[i3 + 1] += waveY;
        positions[i3 + 2] += waveZ;
        
        const pulse = (Math.sin(time * 2 + i * 0.001) + 1) / 2;
        const intensity = 0.5 + pulse * 0.5 * params.intensity;
        
        const r = colorAttr.getX(i);
        const g = colorAttr.getY(i);
        const b = colorAttr.getZ(i);
        
        colorAttr.setX(i, r * intensity);
        colorAttr.setY(i, g * intensity);
        colorAttr.setZ(i, b * intensity);
      }
      
      positionAttr.needsUpdate = true;
      colorAttr.needsUpdate = true;
    }
    
    if (linesRef.current) {
      const geometry = linesRef.current.geometry;
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const positions = positionAttr.array as Float32Array;
      
      const stressMod = 1 + stressLevel * 0.3;
      const relaxMod = 1 + relaxationIndex * 0.2;
      
      for (let i = 0; i < positions.length; i += 3) {
        const x = positions[i];
        const y = positions[i + 1];
        const z = positions[i + 2];
        
        const waveY = Math.sin(time * speed * 0.4 + x * 0.2 + z * 0.1) * 0.05 * params.intensity * relaxMod;
        
        positions[i + 1] += waveY;
      }
      
      positionAttr.needsUpdate = true;
      
      const material = linesRef.current.material as THREE.LineBasicMaterial;
      material.opacity = 0.3 + (Math.sin(time * 1.5) + 1) / 2 * 0.4 * params.intensity;
    }
    
    if (meshRef.current) {
      const geometry = meshRef.current.geometry;
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const positions = positionAttr.array as Float32Array;
      
      const stressMod = 1 + stressLevel * 0.2;
      const relaxMod = 1 + relaxationIndex * 0.3;
      
      for (let i = 0; i < positions.length; i += 3) {
        const x = positions[i];
        const y = positions[i + 1];
        
        const waveZ = (
          Math.sin(time * speed * 0.3 + x * 0.15) * 0.3 +
          Math.cos(time * speed * 0.25 + y * 0.12) * 0.2 +
          Math.sin(time * speed * 0.2 + (x + y) * 0.08) * 0.15
        ) * params.intensity * relaxMod / stressMod;
        
        positions[i + 2] = waveZ - 5;
      }
      
      positionAttr.needsUpdate = true;
      geometry.computeVertexNormals();
      
      const material = meshRef.current.material as THREE.MeshPhysicalMaterial;
      const pulse = (Math.sin(time * 2) + 1) / 2;
      material.emissiveIntensity = 0.2 + pulse * 0.3 * params.intensity + relaxationIndex * 0.1 - stressLevel * 0.05;
    }
    
    if (groupRef.current) {
      groupRef.current.rotation.y = Math.sin(time * 0.1) * 0.1;
    }
  });
  
  return (
    <group ref={groupRef}>
      <ambientLight intensity={0.2 + params.intensity * 0.15} />
      <pointLight position={[0, 8, 0]} intensity={params.intensity * 1.5} color={palette.primary} />
      <pointLight position={[-8, 0, 0]} intensity={params.intensity} color={palette.secondary} />
      <pointLight position={[8, 0, 0]} intensity={params.intensity * 0.8} color={emotionColor} />
      <pointLight position={[0, -5, 0]} intensity={params.intensity * 0.6} color={palette.accent} />
      
      <points ref={pointsRef}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            count={particleCount}
            array={positions}
            itemSize={3}
          />
          <bufferAttribute
            attach="attributes-color"
            count={particleCount}
            array={colors}
            itemSize={3}
          />
        </bufferGeometry>
        <pointsMaterial
          size={0.03 + params.intensity * 0.05}
          vertexColors
          transparent
          opacity={0.8}
          blending={THREE.AdditiveBlending}
          sizeAttenuation
        />
      </points>
      
      <lineSegments ref={linesRef} geometry={curveGeometry}>
        <lineBasicMaterial
          vertexColors
          transparent
          opacity={0.6}
          blending={THREE.AdditiveBlending}
        />
      </lineSegments>
      
      <mesh ref={meshRef} geometry={planeGeometry} rotation={[-Math.PI / 2, 0, 0]}>
        <meshPhysicalMaterial
          color={palette.primary}
          vertexColors
          metalness={0.1 + params.harmony * 0.2}
          roughness={0.3 + (1 - params.harmony) * 0.3}
          transmission={0.7 + params.harmony * 0.2}
          thickness={0.2}
          envMapIntensity={0.8}
          clearcoat={0.5}
          clearcoatRoughness={0.1}
          emissive={palette.primary}
          emissiveIntensity={0.3}
          transparent
          opacity={0.7}
          side={THREE.DoubleSide}
        />
      </mesh>
    </group>
  );
};
