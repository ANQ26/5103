import { useMemo } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import * as THREE from 'three';

import { useAppStore, ArtParams } from '@/store/appStore';
import { ParticlesScene } from './ParticlesScene';
import { FractalScene } from './FractalScene';
import { WavesScene } from './WavesScene';
import { GeometricScene } from './GeometricScene';
import { AuroraScene } from './AuroraScene';

interface ArtCanvasProps {
  className?: string;
}

export const ArtCanvas = ({ className }: ArtCanvasProps) => {
  const { artParams, emotionAnalysis } = useAppStore();
  
  const params = artParams || {
    style: 'particles' as ArtParams['style'],
    intensity: 0.5,
    color_temperature: 0,
    movement_speed: 0.6,
    complexity: 0.5,
    harmony: 0.6,
    audio_frequency: 440,
    audio_volume: 0.5,
    rhythm_pattern: 'ambient',
    additional_params: {},
  };
  
  const emotion = emotionAnalysis?.primary_emotion || 'neutral';
  const stressLevel = emotionAnalysis?.stress_level || 0.5;
  const relaxationIndex = emotionAnalysis?.relaxation_index || 0.5;
  
  const sceneComponent = useMemo(() => {
    switch (params.style) {
      case 'particles':
        return <ParticlesScene params={params} emotion={emotion} stressLevel={stressLevel} relaxationIndex={relaxationIndex} />;
      case 'fractal':
        return <FractalScene params={params} emotion={emotion} stressLevel={stressLevel} relaxationIndex={relaxationIndex} />;
      case 'waves':
        return <WavesScene params={params} emotion={emotion} stressLevel={stressLevel} relaxationIndex={relaxationIndex} />;
      case 'geometric':
        return <GeometricScene params={params} emotion={emotion} stressLevel={stressLevel} relaxationIndex={relaxationIndex} />;
      case 'aurora':
        return <AuroraScene params={params} emotion={emotion} stressLevel={stressLevel} relaxationIndex={relaxationIndex} />;
      default:
        return <ParticlesScene params={params} emotion={emotion} stressLevel={stressLevel} relaxationIndex={relaxationIndex} />;
    }
  }, [params.style, params, emotion, stressLevel, relaxationIndex]);
  
  return (
    <div className={`art-canvas-container ${className || ''}`}>
      <Canvas
        camera={{ position: [0, 0, 10], fov: 60 }}
        gl={{ antialias: true, alpha: true }}
        dpr={[1, 2]}
      >
        <color attach="background" args={['#0a0a15']} />
        <fog attach="fog" args={['#0a0a15', 5, 20]} />
        
        {sceneComponent}
        
        <OrbitControls 
          enableZoom={false}
          enablePan={false}
          autoRotate={params.intensity > 0.5}
          autoRotateSpeed={params.movement_speed * 0.5}
        />
      </Canvas>
    </div>
  );
};
