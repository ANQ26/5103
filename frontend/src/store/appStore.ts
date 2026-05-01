import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export type EmotionState = 
  | 'very_stressed'
  | 'stressed'
  | 'neutral'
  | 'relaxed'
  | 'very_relaxed'
  | 'anxious'
  | 'excited'
  | 'calm';

export type ArtStyle = 
  | 'particles'
  | 'fractal'
  | 'waves'
  | 'geometric'
  | 'aurora';

export interface BiofeedbackData {
  heart_rate: number;
  hrv: number | null;
  gsr_tonic: number | null;
  gsr_phasic: number | null;
  skin_temperature: number | null;
  respiration_rate: number | null;
  eeg_alpha: number[] | null;
  eeg_beta: number[] | null;
}

export interface EmotionAnalysis {
  primary_emotion: EmotionState;
  stress_level: number;
  relaxation_index: number;
  arousal: number;
  valence: number;
  confidence: number;
  anxiety_index: number;
  attention_score: number | null;
  meditation_score: number | null;
}

export interface FeedbackLoop {
  current_emotion: EmotionState | null;
  target_emotion: EmotionState | null;
  progress: number;
  is_adapting: boolean;
  adaptation_strength: number;
}

export interface ArtParams {
  style: ArtStyle;
  intensity: number;
  color_temperature: number;
  movement_speed: number;
  complexity: number;
  harmony: number;
  audio_frequency: number | null;
  audio_volume: number | null;
  rhythm_pattern: string | null;
  additional_params: Record<string, any>;
}

export interface HistoryDataPoint {
  timestamp: string;
  heart_rate: number;
  stress_level: number;
  relaxation_index: number;
  emotion: EmotionState;
}

export interface Session {
  session_id: string;
  token: string;
  start_time: string;
  initial_emotion: EmotionState;
  target_emotion: EmotionState;
  selected_style: ArtStyle;
  is_active: boolean;
}

interface AppState {
  session: Session | null;
  isConnected: boolean;
  isSessionActive: boolean;
  
  biofeedbackData: BiofeedbackData | null;
  emotionAnalysis: EmotionAnalysis | null;
  feedbackLoop: FeedbackLoop | null;
  artParams: ArtParams | null;
  
  history: HistoryDataPoint[];
  
  settings: {
    adaptationStrength: number;
    isAdapting: boolean;
    audioEnabled: boolean;
    audioVolume: number;
    preferredStyle: ArtStyle;
  };
  
  ui: {
    showDashboard: boolean;
    showSettings: boolean;
    fullscreenArt: boolean;
  };

  setSession: (session: Session | null) => void;
  setConnected: (connected: boolean) => void;
  setSessionActive: (active: boolean) => void;
  
  updateBiofeedback: (data: BiofeedbackData) => void;
  updateEmotionAnalysis: (analysis: EmotionAnalysis) => void;
  updateFeedbackLoop: (loop: FeedbackLoop) => void;
  updateArtParams: (params: ArtParams) => void;
  
  addHistoryPoint: (point: HistoryDataPoint) => void;
  clearHistory: () => void;
  
  updateSettings: (updates: Partial<AppState['settings']>) => void;
  updateUI: (updates: Partial<AppState['ui']>) => void;
  
  resetSession: () => void;
}

const initialSettings: AppState['settings'] = {
  adaptationStrength: 0.5,
  isAdapting: true,
  audioEnabled: true,
  audioVolume: 0.5,
  preferredStyle: 'particles',
};

const initialUI: AppState['ui'] = {
  showDashboard: true,
  showSettings: false,
  fullscreenArt: false,
};

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      session: null,
      isConnected: false,
      isSessionActive: false,
      
      biofeedbackData: null,
      emotionAnalysis: null,
      feedbackLoop: null,
      artParams: null,
      
      history: [],
      
      settings: initialSettings,
      ui: initialUI,

      setSession: (session) => set({ session }),
      setConnected: (connected) => set({ isConnected: connected }),
      setSessionActive: (active) => set({ isSessionActive: active }),
      
      updateBiofeedback: (data) => set({ biofeedbackData: data }),
      
      updateEmotionAnalysis: (analysis) => set({ emotionAnalysis: analysis }),
      
      updateFeedbackLoop: (loop) => set({ feedbackLoop: loop }),
      
      updateArtParams: (params) => set({ artParams: params }),
      
      addHistoryPoint: (point) => set((state) => ({
        history: [...state.history.slice(-99), point],
      })),
      
      clearHistory: () => set({ history: [] }),
      
      updateSettings: (updates) => set((state) => ({
        settings: { ...state.settings, ...updates },
      })),
      
      updateUI: (updates) => set((state) => ({
        ui: { ...state.ui, ...updates },
      })),
      
      resetSession: () => set({
        session: null,
        isSessionActive: false,
        biofeedbackData: null,
        emotionAnalysis: null,
        feedbackLoop: null,
        artParams: null,
        history: [],
      }),
    }),
    {
      name: 'neuroaesthetics-storage',
      partialize: (state) => ({
        settings: state.settings,
      }),
    }
  )
);
