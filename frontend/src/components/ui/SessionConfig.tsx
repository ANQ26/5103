import { useState } from 'react';
import { EmotionState, ArtStyle } from '@/store/appStore';

interface SessionConfigProps {
  onStart: (config: {
    initialEmotion: EmotionState;
    targetEmotion: EmotionState;
    selectedStyle: ArtStyle;
  }) => void;
  isLoading?: boolean;
}

const emotionOptions: { value: EmotionState; label: string; icon: string }[] = [
  { value: 'very_stressed', label: '极度压力', icon: '😰' },
  { value: 'stressed', label: '压力', icon: '😟' },
  { value: 'anxious', label: '焦虑', icon: '😣' },
  { value: 'neutral', label: '中性', icon: '😐' },
  { value: 'calm', label: '平静', icon: '😌' },
  { value: 'relaxed', label: '放松', icon: '😊' },
  { value: 'very_relaxed', label: '深度放松', icon: '😇' },
  { value: 'excited', label: '兴奋', icon: '😄' },
];

const styleOptions: { value: ArtStyle; label: string; description: string }[] = [
  { value: 'particles', label: '粒子系统', description: '流动的粒子云，适合动态情绪表达' },
  { value: 'fractal', label: '分形几何', description: '复杂的分形图案，适合冥想和深度放松' },
  { value: 'waves', label: '波浪效果', description: '柔和的波浪律动，适合舒缓情绪' },
  { value: 'geometric', label: '几何图案', description: '精确的几何形态，适合结构化的视觉体验' },
  { value: 'aurora', label: '极光效果', description: '梦幻的极光景象，适合沉浸式体验' },
];

export const SessionConfig = ({ onStart, isLoading = false }: SessionConfigProps) => {
  const [initialEmotion, setInitialEmotion] = useState<EmotionState>('neutral');
  const [targetEmotion, setTargetEmotion] = useState<EmotionState>('relaxed');
  const [selectedStyle, setSelectedStyle] = useState<ArtStyle>('particles');
  
  return (
    <div className="glass-panel p-8 max-w-2xl w-full mx-auto fade-in">
      <div className="text-center mb-8">
        <h1 className="text-3xl font-bold gradient-text mb-2">
          神经美学疗愈系统
        </h1>
        <p className="text-gray-400">
          基于多模态生物反馈的生成式神经美学疗愈体验
        </p>
      </div>
      
      <div className="space-y-8">
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-3">
            选择艺术风格
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {styleOptions.map((style) => (
              <button
                key={style.value}
                onClick={() => setSelectedStyle(style.value)}
                className={`
                  p-4 rounded-xl text-left transition-all duration-200
                  ${selectedStyle === style.value
                    ? 'bg-purple-600/30 border-2 border-purple-500 shadow-lg shadow-purple-500/20'
                    : 'bg-gray-800/50 border-2 border-transparent hover:border-gray-600 hover:bg-gray-800/70'
                  }
                `}
              >
                <div className="font-medium text-white mb-1">{style.label}</div>
                <div className="text-xs text-gray-400">{style.description}</div>
              </button>
            ))}
          </div>
        </div>
        
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-3">
            当前情绪状态 (用于测试模拟)
          </label>
          <div className="grid grid-cols-4 gap-2">
            {emotionOptions.map((option) => (
              <button
                key={option.value}
                onClick={() => setInitialEmotion(option.value)}
                className={`
                  p-3 rounded-lg text-center transition-all duration-200
                  ${initialEmotion === option.value
                    ? 'bg-purple-600/40 border-2 border-purple-400'
                    : 'bg-gray-800/50 border-2 border-transparent hover:bg-gray-700/50'
                  }
                `}
              >
                <div className="text-2xl mb-1">{option.icon}</div>
                <div className="text-xs text-gray-300 whitespace-nowrap">{option.label}</div>
              </button>
            ))}
          </div>
        </div>
        
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-3">
            目标情绪状态
          </label>
          <div className="grid grid-cols-4 gap-2">
            {emotionOptions.map((option) => (
              <button
                key={option.value}
                onClick={() => setTargetEmotion(option.value)}
                className={`
                  p-3 rounded-lg text-center transition-all duration-200
                  ${targetEmotion === option.value
                    ? 'bg-green-600/40 border-2 border-green-400'
                    : 'bg-gray-800/50 border-2 border-transparent hover:bg-gray-700/50'
                  }
                `}
              >
                <div className="text-2xl mb-1">{option.icon}</div>
                <div className="text-xs text-gray-300 whitespace-nowrap">{option.label}</div>
              </button>
            ))}
          </div>
        </div>
        
        <div className="pt-4">
          <button
            onClick={() => onStart({ initialEmotion, targetEmotion, selectedStyle })}
            disabled={isLoading}
            className={`
              w-full py-4 px-6 rounded-xl font-semibold text-lg
              transition-all duration-200
              ${isLoading
                ? 'bg-gray-600 cursor-not-allowed'
                : 'bg-gradient-to-r from-purple-600 to-cyan-500 hover:from-purple-500 hover:to-cyan-400 shadow-lg shadow-purple-500/30 hover:shadow-purple-500/50'
              }
            `}
          >
            {isLoading ? (
              <span className="flex items-center justify-center gap-2">
                <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                </svg>
                连接中...
              </span>
            ) : (
              '开始疗愈体验'
            )}
          </button>
        </div>
        
        <div className="text-center text-xs text-gray-500 pt-4">
          <p>此系统使用模拟的生理数据进行演示。在实际应用中，将连接真实的可穿戴设备。</p>
        </div>
      </div>
    </div>
  );
};
