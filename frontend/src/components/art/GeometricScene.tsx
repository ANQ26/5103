import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

import { ArtParams } from '@/store/appStore';
import { getColorPalette, getEmotionColor, interpolateColors } from '@/utils/colorUtils';

interface GeometricSceneProps {
  params: ArtParams;
  emotion: string;
  stressLevel: number;
  relaxationIndex: number;
}

export const GeometricScene = ({ params, emotion, stressLevel, relaxationIndex }: GeometricSceneProps) => {
  const groupRef = useRef<THREE.Group>(null);
  
  const palette = getColorPalette(params.color_temperature, params.intensity);
  const emotionColor = getEmotionColor(emotion);
  
  const shapeCount = Math.floor(5 + params.complexity * 15);
  
  const shapes = useMemo(() => {
    const result: {
      geometry: THREE.BufferGeometry;
      position: [number, number, number];
      scale: number;
      color: THREE.Color;
      rotationSpeed: number;
    }[] = [];
    
    const geometries = [
      new THREE.TetrahedronGeometry(1, 0),
      new THREE.OctahedronGeometry(1, 0),
      new THREE.IcosahedronGeometry(1, 0),
      new THREE.TorusGeometry(0.8, 0.3, 8, 16),
      new THREE.TorusKnotGeometry(0.6, 0.2, 64, 8),
      new THREE.ConeGeometry(0.8, 1.5, 6),
    ];
    
    for (let i = 0; i < shapeCount; i++) {
      const geoIndex = i % geometries.length;
      const geometry = geometries[geoIndex].clone();
      
      const radius = 3 + (i / shapeCount) * 5;
      const angle = (i / shapeCount) * Math.PI * 2 + (i % 2) * Math.PI / shapeCount;
      
      const colorMix = i / shapeCount;
      let color: THREE.Color;
      if (i % 3 === 0) {
        color = interpolateColors(palette.primary, palette.secondary, colorMix);
      } else if (i % 3 === 1) {
        color = interpolateColors(palette.secondary, emotionColor, colorMix);
      } else {
        color = interpolateColors(emotionColor, palette.accent, colorMix);
      }
      
      result.push({
        geometry,
        position: [
          Math.cos(angle) * radius,
          (Math.random() - 0.5) * 4,
          Math.sin(angle) * radius,
        ],
        scale: 0.3 + Math.random() * 0.5,
        color,
        rotationSpeed: 0.5 + Math.random() * 1.5,
      });
    }
    
    return result;
  }, [shapeCount, palette, emotionColor]);
  
  const centerGeometry = useMemo(() => {
    const detail = Math.floor(2 + params.complexity * 3);
    return new THREE.IcosahedronGeometry(1.5, detail);
  }, [params.complexity]);
  
  useFrame((state, delta) => {
    const time = state.clock.getElapsedTime();
    const speed = params.movement_speed;
    
    if (groupRef.current) {
      const pulse = (Math.sin(time * 2) + 1) / 2;
      const stressMod = 1 + stressLevel * 0.3;
      const relaxMod = 1 + relaxationIndex * 0.2;
      
      groupRef.current.rotation.y += delta * speed * 0.2;
      groupRef.current.rotation.x = Math.sin(time * 0.3) * 0.1;
      groupRef.current.position.y = Math.sin(time * 0.5) * 0.3;
      
      groupRef.current.children.forEach((child, index) => {
        if (child instanceof THREE.Mesh) {
          const shape = shapes[index - 1];
          if (shape) {
            child.rotation.x += delta * shape.rotationSpeed * speed * 0.5;
            child.rotation.y += delta * shape.rotationSpeed * speed * 0.7;
            
            const localPulse = (Math.sin(time * 2 + index * 0.5) + 1) / 2;
            const scale = shape.scale * (1 + localPulse * params.intensity * 0.3 * relaxMod / stressMod);
            child.scale.setScalar(scale);
            
            const material = child.material as THREE.MeshPhysicalMaterial;
            material.emissiveIntensity = 0.2 + localPulse * 0.3 * params.intensity;
          }
        }
      });
      
      const centerMesh = groupRef.current.children[0];
      if (centerMesh instanceof THREE.Mesh) {
        const centerPulse = (Math.sin(time * 1.5) + 1) / 2;
        const centerScale = 1 + centerPulse * params.intensity * 0.2 * relaxMod / stressMod;
        centerMesh.scale.setScalar(centerScale);
        
        centerMesh.rotation.x += delta * speed * 0.3;
        centerMesh.rotation.z += delta * speed * 0.4;
        
        const material = centerMesh.material as THREE.MeshPhysicalMaterial;
        const intensity = 0.4 + params.intensity * 0.4 + relaxationIndex * 0.2 - stressLevel * 0.1;
        material.emissiveIntensity = Math.max(0.1, intensity);
        
        const hueShift = Math.sin(time * 0.2) * 0.05 * params.color_temperature;
        const color = palette.primary.clone().offsetHSL(hueShift, 0, 0);
        material.color.copy(color);
        material.emissive.copy(color);
      }
    }
  });
  
  return (
    <group ref={groupRef}>
      <ambientLight intensity={0.2 + params.intensity * 0.2} />
      <pointLight position={[5, 5, 5]} intensity={params.intensity * 2} color={palette.primary} />
      <pointLight position={[-5, -5, -5]} intensity={params.intensity} color={palette.secondary} />
      <pointLight position={[0, 5, -5]} intensity={params.intensity * 0.8} color={emotionColor} />
      <pointLight position={[0, -5, 0]} intensity={params.intensity * 0.5} color={palette.accent} />
      
      <mesh geometry={centerGeometry}>
        <meshPhysicalMaterial
          color={palette.primary}
          metalness={0.2 + params.harmony * 0.3}
          roughness={0.1 + (1 - params.harmony) * 0.4}
          transmission={0.5 + params.harmony * 0.3}
          thickness={0.4}
          envMapIntensity={1}
          clearcoat={1}
          clearcoatRoughness={0.05}
          emissive={palette.primary}
          emissiveIntensity={0.5}
          transparent
          opacity={0.9}
        />
      </mesh>
      
      {shapes.map((shape, index) => (
        <mesh
          key={index}
          geometry={shape.geometry}
          position={shape.position}
          scale={shape.scale}
        >
          <meshPhysicalMaterial
            color={shape.color}
            metalness={0.3 + params.harmony * 0.2}
            roughness={0.2 + (1 - params.harmony) * 0.3}
            transmission={0.4 + params.harmony * 0.3}
            thickness={0.3}
            envMapIntensity={0.8}
            clearcoat={0.8}
            clearcoatRoughness={0.1}
            emissive={shape.color}
            emissiveIntensity={0.3}
            wireframe={params.complexity > 0.6 && index % 2 === 0}
            transparent
            opacity={0.85}
          />
        </mesh>
      ))}
    </group>
  );
};
