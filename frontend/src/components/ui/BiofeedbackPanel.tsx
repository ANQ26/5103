import { useAppStore } from '@/store/appStore';
import { EmotionBadge } from './EmotionBadge';

export const BiofeedbackPanel = () => {
  const { biofeedbackData, emotionAnalysis, feedbackLoop, artParams } = useAppStore();
  
  if (!biofeedbackData && !emotionAnalysis) {
    return (
      <div className="glass-panel-dark p-4">
        <p className="text-gray-400 text-center py-4">
          等待数据连接...
        </p>
      </div>
    );
  }
  
  const getHeartRateStatus = (hr: number) => {
    if (hr < 50) return { class: 'indicator-warning', label: '过低' };
    if (hr < 65) return { class: 'indicator-normal', label: '放松' };
    if (hr < 85) return { class: 'indicator-normal', label: '正常' };
    if (hr < 100) return { class: 'indicator-warning', label: '偏高' };
    return { class: 'indicator-danger', label: '过高' };
  };
  
  const getGSRStatus = (gsr: number | null) => {
    if (gsr === null) return { class: 'indicator-normal', label: '--' };
    if (gsr < 3) return { class: 'indicator-normal', label: '放松' };
    if (gsr < 6) return { class: 'indicator-normal', label: '正常' };
    if (gsr < 8) return { class: 'indicator-warning', label: '唤醒' };
    return { class: 'indicator-danger', label: '高度唤醒' };
  };
  
  return (
    <div className="glass-panel-dark p-4 space-y-4">
      <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider">
        生物反馈数据
      </h3>
      
      {biofeedbackData && (
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1">
            <div className="text-xs text-gray-400">心率 (BPM)</div>
            <div className="flex items-center gap-2">
              <span className="text-2xl font-bold text-white">
                {Math.round(biofeedbackData.heart_rate)}
              </span>
              <span className={`data-indicator ${getHeartRateStatus(biofeedbackData.heart_rate).class}`}>
                {getHeartRateStatus(biofeedbackData.heart_rate).label}
              </span>
            </div>
          </div>
          
          <div className="space-y-1">
            <div className="text-xs text-gray-400">心率变异性 (HRV)</div>
            <div className="text-2xl font-bold text-cyan-400">
              {biofeedbackData.hrv ? Math.round(biofeedbackData.hrv) : '--'}
              <span className="text-sm font-normal text-gray-400 ml-1">ms</span>
            </div>
          </div>
          
          <div className="space-y-1">
            <div className="text-xs text-gray-400">皮肤电导 (GSR)</div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-bold text-white">
                {biofeedbackData.gsr_tonic?.toFixed(1) || '--'}
                <span className="text-xs font-normal text-gray-400 ml-1">μS</span>
              </span>
              <span className={`data-indicator ${getGSRStatus(biofeedbackData.gsr_tonic).class}`}>
                {getGSRStatus(biofeedbackData.gsr_tonic).label}
              </span>
            </div>
          </div>
          
          <div className="space-y-1">
            <div className="text-xs text-gray-400">呼吸频率</div>
            <div className="text-lg font-bold text-green-400">
              {biofeedbackData.respiration_rate?.toFixed(1) || '--'}
              <span className="text-xs font-normal text-gray-400 ml-1">/min</span>
            </div>
          </div>
        </div>
      )}
      
      {emotionAnalysis && (
        <div className="space-y-3 pt-3 border-t border-gray-700">
          <div className="flex items-center justify-between">
            <span className="text-xs text-gray-400">当前情绪状态</span>
            <EmotionBadge emotion={emotionAnalysis.primary_emotion} size="sm" />
          </div>
          
          <div className="space-y-2">
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-gray-400">压力水平</span>
                <span className={emotionAnalysis.stress_level > 0.6 ? 'text-red-400' : 'text-gray-300'}>
                  {(emotionAnalysis.stress_level * 100).toFixed(0)}%
                </span>
              </div>
              <div className="progress-bar">
                <div 
                  className="progress-fill"
                  style={{ 
                    width: `${emotionAnalysis.stress_level * 100}%`,
                    background: emotionAnalysis.stress_level > 0.6 
                      ? 'linear-gradient(90deg, #ef4444, #f97316)' 
                      : 'linear-gradient(90deg, #6366f1, #8b5cf6)'
                  }}
                />
              </div>
            </div>
            
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-gray-400">放松指数</span>
                <span className="text-green-400">
                  {(emotionAnalysis.relaxation_index * 100).toFixed(0)}%
                </span>
              </div>
              <div className="progress-bar">
                <div 
                  className="progress-fill"
                  style={{ 
                    width: `${emotionAnalysis.relaxation_index * 100}%`,
                    background: 'linear-gradient(90deg, #10b981, #34d399)'
                  }}
                />
              </div>
            </div>
            
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-gray-400">焦虑指数</span>
                <span className={emotionAnalysis.anxiety_index > 0.5 ? 'text-orange-400' : 'text-gray-300'}>
                  {(emotionAnalysis.anxiety_index * 100).toFixed(0)}%
                </span>
              </div>
              <div className="progress-bar">
                <div 
                  className="progress-fill"
                  style={{ 
                    width: `${emotionAnalysis.anxiety_index * 100}%`,
                    background: emotionAnalysis.anxiety_index > 0.5
                      ? 'linear-gradient(90deg, #f59e0b, #f97316)'
                      : 'linear-gradient(90deg, #6366f1, #06b6d4)'
                  }}
                />
              </div>
            </div>
          </div>
        </div>
      )}
      
      {feedbackLoop && (
        <div className="space-y-2 pt-3 border-t border-gray-700">
          <div className="flex items-center justify-between">
            <span className="text-xs text-gray-400">反馈目标</span>
            <span className="text-xs text-cyan-400">
              {feedbackLoop.is_adapting ? '自适应中' : '已暂停'}
            </span>
          </div>
          
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-gray-400">目标达成进度</span>
              <span className="text-purple-400">
                {(feedbackLoop.progress * 100).toFixed(0)}%
              </span>
            </div>
            <div className="progress-bar">
              <div 
                className="progress-fill"
                style={{ width: `${feedbackLoop.progress * 100}%` }}
              />
            </div>
          </div>
        </div>
      )}
      
      {artParams && (
        <div className="space-y-2 pt-3 border-t border-gray-700">
          <div className="flex items-center justify-between">
            <span className="text-xs text-gray-400">艺术参数</span>
            <span className="text-xs text-purple-400 capitalize">
              {artParams.style}
            </span>
          </div>
          
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="flex justify-between">
              <span className="text-gray-500">强度</span>
              <span className="text-gray-300">{(artParams.intensity * 100).toFixed(0)}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">色温</span>
              <span className="text-gray-300">{artParams.color_temperature > 0 ? `+${(artParams.color_temperature * 100).toFixed(0)}` : (artParams.color_temperature * 100).toFixed(0)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">速度</span>
              <span className="text-gray-300">{(artParams.movement_speed * 100).toFixed(0)}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">复杂度</span>
              <span className="text-gray-300">{(artParams.complexity * 100).toFixed(0)}%</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
