import { EmotionState } from '@/store/appStore';

interface EmotionBadgeProps {
  emotion: EmotionState;
  size?: 'sm' | 'md' | 'lg';
}

const emotionLabels: Record<EmotionState, string> = {
  very_stressed: '极度压力',
  stressed: '压力',
  anxious: '焦虑',
  neutral: '中性',
  calm: '平静',
  relaxed: '放松',
  very_relaxed: '深度放松',
  excited: '兴奋',
};

const emotionIcons: Record<EmotionState, string> = {
  very_stressed: '😰',
  stressed: '😟',
  anxious: '😣',
  neutral: '😐',
  calm: '😌',
  relaxed: '😊',
  very_relaxed: '😇',
  excited: '😄',
};

export const EmotionBadge = ({ emotion, size = 'md' }: EmotionBadgeProps) => {
  const sizeClasses = {
    sm: 'text-xs px-2 py-1 gap-1',
    md: 'text-sm px-3 py-1.5 gap-2',
    lg: 'text-base px-4 py-2 gap-2',
  };
  
  return (
    <span 
      className={`
        emotion-badge emotion-${emotion}
        inline-flex items-center gap-2
        ${sizeClasses[size]}
      `}
    >
      <span>{emotionIcons[emotion]}</span>
      <span>{emotionLabels[emotion]}</span>
    </span>
  );
};
