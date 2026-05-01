import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

import { ArtParams, EmotionState } from '@/store/appStore';
import { getColorPalette, getEmotionColor, interpolateColors, pulseColor } from '@/utils/colorUtils';

interface ParticlesSceneProps {
  params: ArtParams;
  emotion: string;
  stressLevel: number;
  relaxationIndex: number;
}

export const ParticlesScene = ({ params, emotion, stressLevel, relaxationIndex }: ParticlesSceneProps) => {
  const particlesRef = useRef<THREE.Points>(null);
  const particlesRef2 = useRef<THREE.Points>(null);
  const groupRef = useRef<THREE.Group>(null);
  
  const particleCount = Math.floor(1000 + params.complexity * 3000);
  const palette = getColorPalette(params.color_temperature, params.intensity);
  const emotionColor = getEmotionColor(emotion);
  
  const { positions, colors, sizes } = useMemo(() => {
    const positions = new Float32Array(particleCount * 3);
    const colors = new Float32Array(particleCount * 3);
    const sizes = new Float32Array(particleCount);
    
    for (let i = 0; i < particleCount; i++) {
      const i3 = i * 3;
      
      const radius = Math.random() * 8;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.random() * Math.PI;
      
      positions[i3] = radius * Math.sin(phi) * Math.cos(theta);
      positions[i3 + 1] = radius * Math.sin(phi) * Math.sin(theta);
      positions[i3 + 2] = radius * Math.cos(phi);
      
      const colorMix = Math.random();
      const particleColor = interpolateColors(palette.primary, palette.secondary, colorMix);
      
      colors[i3] = particleColor.r;
      colors[i3 + 1] = particleColor.g;
      colors[i3 + 2] = particleColor.b;
      
      sizes[i] = 0.02 + Math.random() * 0.08 * params.intensity;
    }
    
    return { positions, colors, sizes };
  }, [particleCount, palette]);
  
  const { positions: positions2, colors: colors2 } = useMemo(() => {
    const count2 = Math.floor(particleCount * 0.3);
    const positions = new Float32Array(count2 * 3);
    const colors = new Float32Array(count2 * 3);
    
    for (let i = 0; i < count2; i++) {
      const i3 = i * 3;
      
      positions[i3] = (Math.random() - 0.5) * 15;
      positions[i3 + 1] = (Math.random() - 0.5) * 15;
      positions[i3 + 2] = (Math.random() - 0.5) * 15;
      
      colors[i3] = emotionColor.r;
      colors[i3 + 1] = emotionColor.g;
      colors[i3 + 2] = emotionColor.b;
    }
    
    return { positions, colors: colors2 };
  }, [particleCount, emotionColor]);
  
  useFrame((state, delta) => {
    const time = state.clock.getElapsedTime();
    const speed = params.movement_speed;
    
    if (particlesRef.current) {
      const geometry = particlesRef.current.geometry;
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const colorAttr = geometry.getAttribute('color') as THREE.BufferAttribute;
      
      for (let i = 0; i < particleCount; i++) {
        const i3 = i * 3;
        
        const x = positionAttr.getX(i);
        const y = positionAttr.getY(i);
        const z = positionAttr.getZ(i);
        
        const angle = time * speed * 0.2;
        const newX = x * Math.cos(angle) - y * Math.sin(angle);
        const newY = x * Math.sin(angle) + y * Math.cos(angle);
        
        const pulseOffset = Math.sin(time * 2 + i * 0.01) * 0.05 * params.intensity;
        
        positionAttr.setX(i, newX + pulseOffset);
        positionAttr.setY(i, newY);
        positionAttr.setZ(i, z + Math.sin(time * speed + i * 0.005) * 0.1);
        
        const pulseIntensity = (Math.sin(time * 3 + i * 0.01) + 1) / 2 * params.intensity;
        const baseColor = new THREE.Color().setHSL(
          colorAttr.getX(i),
          colorAttr.getY(i),
          colorAttr.getZ(i)
        );
        
        const stressMod = 1 - stressLevel * 0.3;
        const relaxMod = relaxationIndex * 0.3;
        const intensity = 0.5 + pulseIntensity * 0.5 * stressMod + relaxMod;
        
        colorAttr.setX(i, baseColor.r * intensity);
        colorAttr.setY(i, baseColor.g * intensity);
        colorAttr.setZ(i, baseColor.b * intensity);
      }
      
      positionAttr.needsUpdate = true;
      colorAttr.needsUpdate = true;
    }
    
    if (particlesRef2.current) {
      const geometry = particlesRef2.current.geometry;
      const positionAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const count2 = Math.floor(particleCount * 0.3);
      
      for (let i = 0; i < count2; i++) {
        const i3 = i * 3;
        
        const waveX = Math.sin(time * speed * 0.5 + i * 0.1) * 0.02;
        const waveY = Math.cos(time * speed * 0.3 + i * 0.15) * 0.02;
        const waveZ = Math.sin(time * speed * 0.7 + i * 0.08) * 0.02;
        
        positionAttr.setX(i, positionAttr.getX(i) + waveX);
        positionAttr.setY(i, positionAttr.getY(i) + waveY);
        positionAttr.setZ(i, positionAttr.getZ(i) + waveZ);
      }
      
      positionAttr.needsUpdate = true;
    }
    
    if (groupRef.current) {
      groupRef.current.rotation.y += delta * speed * 0.1;
      groupRef.current.rotation.x = Math.sin(time * 0.1) * 0.05;
    }
  });
  
  return (
    <group ref={groupRef}>
      <ambientLight intensity={0.3 + params.intensity * 0.3} />
      <pointLight position={[10, 10, 10]} intensity={params.intensity} color={palette.primary} />
      <pointLight position={[-10, -10, -10]} intensity={params.intensity * 0.5} color={palette.secondary} />
      
      <points ref={particlesRef}>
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
          size={0.05 * params.intensity + 0.02}
          vertexColors
          transparent
          opacity={0.8 * params.harmony + 0.2}
          blending={THREE.AdditiveBlending}
          sizeAttenuation
        />
      </points>
      
      <points ref={particlesRef2}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            count={Math.floor(particleCount * 0.3)}
            array={positions2}
            itemSize={3}
          />
          <bufferAttribute
            attach="attributes-color"
            count={Math.floor(particleCount * 0.3)}
            array={colors2}
            itemSize={3}
          />
        </bufferGeometry>
        <pointsMaterial
          size={0.08 * params.intensity + 0.03}
          vertexColors
          transparent
          opacity={0.9}
          blending={THREE.AdditiveBlending}
          sizeAttenuation
        />
      </points>
    </group>
  );
};
