import { Color } from 'three';

export interface ColorPalette {
  primary: Color;
  secondary: Color;
  accent: Color;
  background: Color;
  ambient: Color;
}

export const getColorPalette = (colorTemperature: number, intensity: number): ColorPalette => {
  const temp = Math.max(-1, Math.min(1, colorTemperature));
  const intensityFactor = Math.max(0.1, Math.min(1, intensity));
  
  if (temp < -0.5) {
    return {
      primary: new Color().setHSL(0.6, 0.7 * intensityFactor, 0.5 * intensityFactor),
      secondary: new Color().setHSL(0.55, 0.6 * intensityFactor, 0.4 * intensityFactor),
      accent: new Color().setHSL(0.5, 0.8 * intensityFactor, 0.6 * intensityFactor),
      background: new Color().setHSL(0.65, 0.5, 0.1),
      ambient: new Color().setHSL(0.6, 0.3, 0.15),
    };
  } else if (temp < 0) {
    return {
      primary: new Color().setHSL(0.55, 0.6 * intensityFactor, 0.5 * intensityFactor),
      secondary: new Color().setHSL(0.5, 0.5 * intensityFactor, 0.45 * intensityFactor),
      accent: new Color().setHSL(0.45, 0.7 * intensityFactor, 0.55 * intensityFactor),
      background: new Color().setHSL(0.55, 0.4, 0.08),
      ambient: new Color().setHSL(0.5, 0.25, 0.12),
    };
  } else if (temp < 0.5) {
    return {
      primary: new Color().setHSL(0.5, 0.6 * intensityFactor, 0.5 * intensityFactor),
      secondary: new Color().setHSL(0.35, 0.5 * intensityFactor, 0.5 * intensityFactor),
      accent: new Color().setHSL(0.25, 0.7 * intensityFactor, 0.55 * intensityFactor),
      background: new Color().setHSL(0.5, 0.3, 0.06),
      ambient: new Color().setHSL(0.4, 0.2, 0.1),
    };
  } else {
    return {
      primary: new Color().setHSL(0.12, 0.8 * intensityFactor, 0.55 * intensityFactor),
      secondary: new Color().setHSL(0.08, 0.7 * intensityFactor, 0.5 * intensityFactor),
      accent: new Color().setHSL(0.15, 0.9 * intensityFactor, 0.6 * intensityFactor),
      background: new Color().setHSL(0.1, 0.4, 0.05),
      ambient: new Color().setHSL(0.08, 0.3, 0.08),
    };
  }
};

export const interpolateColors = (color1: Color, color2: Color, t: number): Color => {
  return new Color().lerpColors(color1, color2, t);
};

export const getStressColor = (stressLevel: number): Color => {
  if (stressLevel < 0.3) {
    return new Color().setHSL(0.35, 0.7, 0.5);
  } else if (stressLevel < 0.5) {
    return new Color().setHSL(0.25, 0.6, 0.5);
  } else if (stressLevel < 0.7) {
    return new Color().setHSL(0.12, 0.7, 0.5);
  } else {
    return new Color().setHSL(0.0, 0.8, 0.5);
  }
};

export const getRelaxationColor = (relaxationIndex: number): Color => {
  if (relaxationIndex > 0.7) {
    return new Color().setHSL(0.55, 0.8, 0.55);
  } else if (relaxationIndex > 0.5) {
    return new Color().setHSL(0.5, 0.7, 0.5);
  } else if (relaxationIndex > 0.3) {
    return new Color().setHSL(0.45, 0.6, 0.45);
  } else {
    return new Color().setHSL(0.4, 0.5, 0.4);
  }
};

export const hexToThreeColor = (hex: string): Color => {
  return new Color(hex);
};

export const threeColorToHex = (color: Color): string => {
  return '#' + color.getHexString();
};

export const generateGradientColors = (
  baseHue: number,
  count: number,
  saturation: number = 0.7,
  lightness: number = 0.5
): Color[] => {
  const colors: Color[] = [];
  for (let i = 0; i < count; i++) {
    const hue = (baseHue + (i * 0.1)) % 1;
    colors.push(new Color().setHSL(hue, saturation, lightness));
  }
  return colors;
};

export const pulseColor = (color: Color, time: number, intensity: number = 0.3): Color => {
  const pulse = (Math.sin(time * 2) + 1) / 2;
  const factor = 1 + pulse * intensity;
  return color.clone().multiplyScalar(factor);
};

export const getEmotionColor = (emotion: string): Color => {
  const colorMap: Record<string, [number, number, number]> = {
    'very_stressed': [0, 0.9, 0.5],
    'stressed': [0.05, 0.8, 0.55],
    'anxious': [0.02, 0.85, 0.5],
    'neutral': [0.6, 0.3, 0.5],
    'calm': [0.5, 0.6, 0.55],
    'relaxed': [0.55, 0.7, 0.6],
    'very_relaxed': [0.58, 0.8, 0.65],
    'excited': [0.85, 0.9, 0.6],
  };
  
  const [h, s, l] = colorMap[emotion] || [0.6, 0.5, 0.5];
  return new Color().setHSL(h, s, l);
};
