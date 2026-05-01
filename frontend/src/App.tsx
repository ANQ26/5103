import { useState, useEffect, useCallback, useRef } from 'react';
import axios from 'axios';

import { useAppStore, EmotionState, ArtStyle, Session } from '@/store/appStore';
import { ArtCanvas } from '@/components/art';
import { ConnectionStatus, BiofeedbackPanel, SessionConfig } from '@/components/ui';

function App() {
  const { 
    session, 
    isSessionActive, 
    isConnected,
    setSession, 
    setConnected, 
    setSessionActive,
    resetSession,
    updateUI,
    ui
  } = useAppStore();
  
  const [isLoading, setIsLoading] = useState(false);
  const [showDashboard, setShowDashboard] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttempts = useRef(0);
  const maxReconnectAttempts = useRef(5);
  
  const connectWebSocket = useCallback((sessionId: string, token: string) => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/ws/${sessionId}?token=${encodeURIComponent(token)}`;
    
    console.log('Connecting to WebSocket:', wsUrl);
    
    wsRef.current = new WebSocket(wsUrl);
    
    wsRef.current.onopen = () => {
      console.log('WebSocket connected');
      setConnected(true);
      setSessionActive(true);
      reconnectAttempts.current = 0;
      setError(null);
    };
    
    wsRef.current.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data);
        handleWebSocketMessage(message);
      } catch (e) {
        console.error('Error parsing WebSocket message:', e);
      }
    };
    
    wsRef.current.onclose = (event) => {
      console.log('WebSocket closed:', event.code, event.reason);
      setConnected(false);
      
      if (reconnectAttempts.current < maxReconnectAttempts.current && session) {
        reconnectAttempts.current++;
        console.log(`Attempting reconnection ${reconnectAttempts.current}...`);
        setTimeout(() => {
          connectWebSocket(session.session_id, session.token);
        }, 2000 * reconnectAttempts.current);
      }
    };
    
    wsRef.current.onerror = (error) => {
      console.error('WebSocket error:', error);
      setError('连接错误，请检查后端服务是否运行');
    };
  }, [setConnected, setSessionActive, session]);
  
  const handleWebSocketMessage = useCallback((message: any) => {
    const { type, biofeedback, emotion_analysis, feedback_loop, art_params } = message;
    
    switch (type) {
      case 'connection_established':
        console.log('Connection confirmed:', message.session_id);
        break;
        
      case 'data_update':
        if (biofeedback) {
          useAppStore.getState().updateBiofeedback({
            heart_rate: biofeedback.heart_rate,
            hrv: biofeedback.hrv,
            gsr_tonic: biofeedback.gsr_tonic,
            gsr_phasic: biofeedback.gsr_phasic,
            skin_temperature: biofeedback.skin_temperature,
            respiration_rate: biofeedback.respiration_rate,
            eeg_alpha: biofeedback.eeg_alpha,
            eeg_beta: biofeedback.eeg_beta,
          });
        }
        
        if (emotion_analysis) {
          useAppStore.getState().updateEmotionAnalysis({
            primary_emotion: emotion_analysis.primary_emotion,
            stress_level: emotion_analysis.stress_level,
            relaxation_index: emotion_analysis.relaxation_index,
            arousal: emotion_analysis.arousal,
            valence: emotion_analysis.valence,
            confidence: emotion_analysis.confidence,
            anxiety_index: emotion_analysis.anxiety_index,
            attention_score: emotion_analysis.attention_score,
            meditation_score: emotion_analysis.meditation_score,
          });
          
          if (biofeedback) {
            useAppStore.getState().addHistoryPoint({
              timestamp: message.timestamp,
              heart_rate: biofeedback.heart_rate,
              stress_level: emotion_analysis.stress_level,
              relaxation_index: emotion_analysis.relaxation_index,
              emotion: emotion_analysis.primary_emotion,
            });
          }
        }
        
        if (feedback_loop) {
          useAppStore.getState().updateFeedbackLoop({
            current_emotion: feedback_loop.current_emotion,
            target_emotion: feedback_loop.target_emotion,
            progress: feedback_loop.progress,
            is_adapting: feedback_loop.is_adapting,
            adaptation_strength: feedback_loop.adaptation_strength,
          });
        }
        
        if (art_params) {
          useAppStore.getState().updateArtParams({
            style: art_params.style,
            intensity: art_params.intensity,
            color_temperature: art_params.color_temperature,
            movement_speed: art_params.movement_speed,
            complexity: art_params.complexity,
            harmony: art_params.harmony,
            audio_frequency: art_params.audio_frequency,
            audio_volume: art_params.audio_volume,
            rhythm_pattern: art_params.rhythm_pattern,
            additional_params: art_params.additional_params || {},
          });
        }
        break;
    }
  }, []);
  
  const handleStartSession = useCallback(async (config: {
    initialEmotion: EmotionState;
    targetEmotion: EmotionState;
    selectedStyle: ArtStyle;
  }) => {
    setIsLoading(true);
    setError(null);
    
    try {
      const response = await axios.post('/api/v1/sessions', {
        initial_emotion: config.initialEmotion,
        target_emotion: config.targetEmotion,
        selected_style: config.selectedStyle,
      });
      
      console.log('Session created:', response.data);
      
      const newSession: Session = {
        session_id: response.data.session_id,
        token: response.data.token,
        start_time: response.data.start_time,
        initial_emotion: config.initialEmotion,
        target_emotion: config.targetEmotion,
        selected_style: config.selectedStyle,
        is_active: true,
      };
      
      setSession(newSession);
      
      setTimeout(() => {
        connectWebSocket(newSession.session_id, newSession.token);
      }, 500);
      
    } catch (err: any) {
      console.error('Error creating session:', err);
      
      const errorMessage = err.response?.data?.error_message || err.message || '未知错误';
      const detail = err.response?.data?.detail;
      
      setError(`无法创建会话: ${errorMessage}${detail ? ` (${detail})` : ''}`);
    } finally {
      setIsLoading(false);
    }
  }, [setSession, connectWebSocket]);
  
  const handleEndSession = useCallback(async () => {
    if (!session) return;
    
    console.log('Ending session:', session.session_id);
    
    try {
      await axios.post(
        `/api/v1/sessions/${session.session_id}/end`,
        {},
        {
          headers: {
            'Authorization': `Bearer ${session.token}`
          }
        }
      );
      console.log('Session ended successfully');
    } catch (err: any) {
      console.error('Error ending session:', err);
    }
    
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    
    resetSession();
  }, [session, resetSession]);
  
  const sendWebSocketMessage = useCallback((message: any) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    }
  }, []);
  
  const setSimulatorEmotion = useCallback((emotion: EmotionState) => {
    sendWebSocketMessage({
      type: 'set_emotion',
      emotion: emotion,
    });
  }, [sendWebSocketMessage]);
  
  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);
  
  if (!session) {
    return (
      <div className="w-full h-full flex items-center justify-center p-8">
        <div className="w-full max-w-4xl">
          {error && (
            <div className="mb-6 p-4 bg-red-900/50 border border-red-500/50 rounded-xl text-red-200">
              <p className="font-medium">{error}</p>
              <p className="text-sm mt-1 text-red-300/80">
                请确保后端服务已启动: cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8000
              </p>
            </div>
          )}
          <SessionConfig onStart={handleStartSession} isLoading={isLoading} />
        </div>
      </div>
    );
  }
  
  return (
    <div className="w-full h-full flex flex-col">
      <header className="glass-panel-dark flex items-center justify-between px-4 py-2 z-10">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-purple-500 to-cyan-400 flex items-center justify-center">
              <span className="text-white font-bold text-sm">N</span>
            </div>
            <div>
              <h1 className="text-sm font-semibold text-white">神经美学疗愈系统</h1>
              <ConnectionStatus />
            </div>
          </div>
        </div>
        
        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowDashboard(!showDashboard)}
            className={`
              px-3 py-1.5 rounded-lg text-sm font-medium transition-all
              ${showDashboard 
                ? 'bg-purple-600/50 text-purple-200' 
                : 'bg-gray-700/50 text-gray-300 hover:bg-gray-600/50'
              }
            `}
          >
            {showDashboard ? '隐藏面板' : '显示面板'}
          </button>
          
          <button
            onClick={handleEndSession}
            className="px-4 py-1.5 rounded-lg text-sm font-medium bg-red-600/50 text-red-200 hover:bg-red-500/50 transition-all"
          >
            结束会话
          </button>
        </div>
      </header>
      
      <main className="flex-1 flex overflow-hidden">
        <div className={`
          flex-1 relative
          ${showDashboard ? 'mr-80' : ''}
          transition-all duration-300
        `}>
          <ArtCanvas className="w-full h-full" />
          
          <div className="absolute top-4 left-4 right-4 flex justify-between items-start pointer-events-none">
            <div className="glass-panel p-3 pointer-events-auto">
              <div className="text-xs text-gray-400 mb-1">模拟器控制 (测试用)</div>
              <div className="flex flex-wrap gap-1">
                {(['very_stressed', 'stressed', 'anxious', 'neutral', 'relaxed', 'very_relaxed'] as EmotionState[]).map((emotion) => (
                  <button
                    key={emotion}
                    onClick={() => setSimulatorEmotion(emotion)}
                    className="px-2 py-1 text-xs rounded bg-gray-700/50 hover:bg-purple-600/50 text-gray-300 hover:text-white transition-all capitalize"
                  >
                    {emotion.replace('_', ' ')}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
        
        {showDashboard && (
          <aside className="absolute right-0 top-0 bottom-0 w-80 p-4 pt-20 overflow-y-auto">
            <BiofeedbackPanel />
          </aside>
        )}
      </main>
    </div>
  );
}

export default App;
