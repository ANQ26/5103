import { useEffect, useRef, useCallback } from 'react';
import { useAppStore, ArtParams } from '@/store/appStore';

interface WebSocketMessage {
  type: string;
  timestamp: string;
  biofeedback?: {
    heart_rate: number;
    hrv: number | null;
    gsr_tonic: number | null;
    gsr_phasic: number | null;
    skin_temperature: number | null;
    respiration_rate: number | null;
    eeg_alpha: number[] | null;
    eeg_beta: number[] | null;
  };
  emotion_analysis?: {
    primary_emotion: string;
    stress_level: number;
    relaxation_index: number;
    arousal: number;
    valence: number;
    confidence: number;
    anxiety_index: number;
    attention_score: number | null;
    meditation_score: number | null;
  };
  feedback_loop?: {
    current_emotion: string | null;
    target_emotion: string | null;
    progress: number;
    is_adapting: boolean;
    adaptation_strength: number;
  };
  art_params?: {
    style: string;
    intensity: number;
    color_temperature: number;
    movement_speed: number;
    complexity: number;
    harmony: number;
    audio_frequency: number | null;
    audio_volume: number | null;
    rhythm_pattern: string | null;
    additional_params?: Record<string, any>;
  };
}

export const useWebSocket = () => {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttempts = useRef(0);
  const maxReconnectAttempts = useRef(5);
  const reconnectDelay = useRef(2000);
  
  const {
    session,
    setConnected,
    updateBiofeedback,
    updateEmotionAnalysis,
    updateFeedbackLoop,
    updateArtParams,
    addHistoryPoint,
  } = useAppStore();

  const connect = useCallback((sessionId: string) => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/ws/${sessionId}`;
    
    console.log(`Connecting to WebSocket: ${wsUrl}`);
    
    wsRef.current = new WebSocket(wsUrl);
    
    wsRef.current.onopen = () => {
      console.log('WebSocket connected');
      setConnected(true);
      reconnectAttempts.current = 0;
    };
    
    wsRef.current.onmessage = (event) => {
      try {
        const message: WebSocketMessage = JSON.parse(event.data);
        handleMessage(message);
      } catch (error) {
        console.error('Error parsing WebSocket message:', error);
      }
    };
    
    wsRef.current.onclose = (event) => {
      console.log('WebSocket closed:', event.code, event.reason);
      setConnected(false);
      
      if (reconnectAttempts.current < maxReconnectAttempts.current) {
        reconnectAttempts.current++;
        console.log(`Attempting reconnection ${reconnectAttempts.current}...`);
        setTimeout(() => {
          if (session) {
            connect(session.session_id);
          }
        }, reconnectDelay.current * reconnectAttempts.current);
      }
    };
    
    wsRef.current.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
  }, [session, setConnected]);

  const disconnect = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setConnected(false);
  }, [setConnected]);

  const handleMessage = useCallback((message: WebSocketMessage) => {
    switch (message.type) {
      case 'connection_established':
        console.log('Connection confirmed:', message.session_id);
        break;
        
      case 'data_update':
        if (message.biofeedback) {
          updateBiofeedback({
            heart_rate: message.biofeedback.heart_rate,
            hrv: message.biofeedback.hrv,
            gsr_tonic: message.biofeedback.gsr_tonic,
            gsr_phasic: message.biofeedback.gsr_phasic,
            skin_temperature: message.biofeedback.skin_temperature,
            respiration_rate: message.biofeedback.respiration_rate,
            eeg_alpha: message.biofeedback.eeg_alpha,
            eeg_beta: message.biofeedback.eeg_beta,
          });
        }
        
        if (message.emotion_analysis) {
          const analysis = message.emotion_analysis;
          updateEmotionAnalysis({
            primary_emotion: analysis.primary_emotion as any,
            stress_level: analysis.stress_level,
            relaxation_index: analysis.relaxation_index,
            arousal: analysis.arousal,
            valence: analysis.valence,
            confidence: analysis.confidence,
            anxiety_index: analysis.anxiety_index,
            attention_score: analysis.attention_score,
            meditation_score: analysis.meditation_score,
          });
          
          if (message.biofeedback) {
            addHistoryPoint({
              timestamp: message.timestamp,
              heart_rate: message.biofeedback.heart_rate,
              stress_level: analysis.stress_level,
              relaxation_index: analysis.relaxation_index,
              emotion: analysis.primary_emotion as any,
            });
          }
        }
        
        if (message.feedback_loop) {
          const loop = message.feedback_loop;
          updateFeedbackLoop({
            current_emotion: loop.current_emotion as any,
            target_emotion: loop.target_emotion as any,
            progress: loop.progress,
            is_adapting: loop.is_adapting,
            adaptation_strength: loop.adaptation_strength,
          });
        }
        
        if (message.art_params) {
          const params = message.art_params;
          updateArtParams({
            style: params.style as ArtParams['style'],
            intensity: params.intensity,
            color_temperature: params.color_temperature,
            movement_speed: params.movement_speed,
            complexity: params.complexity,
            harmony: params.harmony,
            audio_frequency: params.audio_frequency,
            audio_volume: params.audio_volume,
            rhythm_pattern: params.rhythm_pattern,
            additional_params: params.additional_params || {},
          });
        }
        break;
        
      case 'emotion_changed':
        console.log('Emotion changed:', message);
        break;
        
      case 'status_response':
        console.log('Status response:', message);
        break;
    }
  }, [updateBiofeedback, updateEmotionAnalysis, updateFeedbackLoop, updateArtParams, addHistoryPoint]);

  const sendMessage = useCallback((message: Record<string, any>) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    } else {
      console.warn('WebSocket not connected, cannot send message');
    }
  }, []);

  const setEmotion = useCallback((emotion: string) => {
    sendMessage({
      type: 'set_emotion',
      emotion: emotion,
    });
  }, [sendMessage]);

  const setArtStyle = useCallback((style: string) => {
    sendMessage({
      type: 'set_art_style',
      style: style,
    });
  }, [sendMessage]);

  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  return {
    connect,
    disconnect,
    sendMessage,
    setEmotion,
    setArtStyle,
    isConnected: useAppStore.getState().isConnected,
  };
};
