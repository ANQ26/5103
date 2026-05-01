import numpy as np
from typing import Dict, Any, Optional, List
from collections import deque
from datetime import datetime

from app.models.schemas import EmotionAnalysisResult, EmotionState, BiofeedbackData

class EmotionAnalyzer:
    def __init__(self):
        self.history_length = 30
        
        self.analysis_history = deque(maxlen=self.history_length)
        self.feature_history = deque(maxlen=self.history_length)
        
        self._emotion_weights = {
            'hr_normalized': {'stress': 0.3, 'relaxation': -0.3, 'arousal': 0.4},
            'hrv_normalized': {'stress': -0.25, 'relaxation': 0.25, 'arousal': -0.2},
            'gsr_normalized': {'stress': 0.35, 'relaxation': -0.35, 'arousal': 0.3},
            'alpha_beta_ratio': {'stress': -0.2, 'relaxation': 0.2, 'arousal': -0.15},
            'attention_score': {'stress': 0.1, 'relaxation': 0.05, 'arousal': 0.2},
            'meditation_score': {'stress': -0.2, 'relaxation': 0.3, 'arousal': -0.15},
            'hr_trend': {'stress': 0.2, 'relaxation': -0.15, 'arousal': 0.2},
            'hrv_trend': {'stress': -0.15, 'relaxation': 0.2, 'arousal': -0.1},
        }
        
        self._smoothing_factor = 0.3
        
        self._last_stress_level = 0.5
        self._last_relaxation_index = 0.5
        self._last_arousal = 0.0
        self._last_valence = 0.0
    
    def analyze(self, processed_data: Dict[str, Any]) -> EmotionAnalysisResult:
        normalized_features = processed_data.get('normalized_features', {})
        raw_features = processed_data.get('raw_features', {})
        
        self.feature_history.append(normalized_features)
        
        stress_level = self._calculate_stress_level(normalized_features, raw_features)
        relaxation_index = self._calculate_relaxation_index(normalized_features, raw_features)
        arousal = self._calculate_arousal(normalized_features, raw_features)
        valence = self._calculate_valence(normalized_features, raw_features, stress_level, relaxation_index)
        
        self._last_stress_level = (
            self._smoothing_factor * stress_level + 
            (1 - self._smoothing_factor) * self._last_stress_level
        )
        self._last_relaxation_index = (
            self._smoothing_factor * relaxation_index + 
            (1 - self._smoothing_factor) * self._last_relaxation_index
        )
        self._last_arousal = (
            self._smoothing_factor * arousal + 
            (1 - self._smoothing_factor) * self._last_arousal
        )
        self._last_valence = (
            self._smoothing_factor * valence + 
            (1 - self._smoothing_factor) * self._last_valence
        )
        
        primary_emotion, confidence = self._determine_emotion_state(
            self._last_stress_level,
            self._last_relaxation_index,
            self._last_arousal,
            self._last_valence
        )
        
        anxiety_index = self._calculate_anxiety_index(
            self._last_stress_level, 
            self._last_arousal,
            normalized_features
        )
        
        attention_score = normalized_features.get('attention_score', 0.5)
        meditation_score = normalized_features.get('meditation_score', 0.5)
        
        emotional_features = {
            'stress_trend': self._calculate_trend('stress_level'),
            'relaxation_trend': self._calculate_trend('relaxation_index'),
            'arousal_trend': self._calculate_trend('arousal'),
            'valence_trend': self._calculate_trend('valence'),
            'emotional_stability': self._calculate_emotional_stability(),
        }
        
        result = EmotionAnalysisResult(
            timestamp=datetime.now(),
            primary_emotion=primary_emotion,
            confidence=confidence,
            arousal=self._last_arousal,
            valence=self._last_valence,
            stress_level=self._last_stress_level,
            relaxation_index=self._last_relaxation_index,
            anxiety_index=anxiety_index,
            attention_score=attention_score,
            meditation_score=meditation_score,
            emotional_features=emotional_features
        )
        
        self.analysis_history.append(result)
        
        return result
    
    def _calculate_stress_level(self, normalized: Dict[str, float], raw: Dict[str, float]) -> float:
        stress_contributions = []
        weights = []
        
        if 'hr_normalized' in normalized:
            hr_norm = normalized['hr_normalized']
            stress = 0.5 + hr_norm * 0.4
            stress_contributions.append(np.clip(stress, 0, 1))
            weights.append(0.3)
        
        if 'hrv_normalized' in normalized:
            hrv_norm = normalized['hrv_normalized']
            stress = 0.5 - hrv_norm * 0.4
            stress_contributions.append(np.clip(stress, 0, 1))
            weights.append(0.25)
        
        if 'gsr_normalized' in normalized:
            gsr_norm = normalized['gsr_normalized']
            stress = 0.5 + gsr_norm * 0.35
            stress_contributions.append(np.clip(stress, 0, 1))
            weights.append(0.25)
        
        if 'alpha_beta_ratio' in normalized:
            ab_ratio = normalized['alpha_beta_ratio']
            stress = 1.0 - ab_ratio
            stress_contributions.append(np.clip(stress, 0, 1))
            weights.append(0.2)
        
        if not stress_contributions:
            return 0.5
        
        total_weight = sum(weights)
        if total_weight > 0:
            weighted_stress = sum(s * w for s, w in zip(stress_contributions, weights)) / total_weight
        else:
            weighted_stress = 0.5
        
        return float(np.clip(weighted_stress, 0, 1))
    
    def _calculate_relaxation_index(self, normalized: Dict[str, float], raw: Dict[str, float]) -> float:
        relaxation_contributions = []
        weights = []
        
        if 'hrv_normalized' in normalized:
            hrv_norm = normalized['hrv_normalized']
            relax = 0.5 + hrv_norm * 0.4
            relaxation_contributions.append(np.clip(relax, 0, 1))
            weights.append(0.3)
        
        if 'meditation_score' in normalized:
            relax = normalized['meditation_score']
            relaxation_contributions.append(relax)
            weights.append(0.25)
        
        if 'alpha_beta_ratio' in normalized:
            ab_ratio = normalized['alpha_beta_ratio']
            relax = ab_ratio
            relaxation_contributions.append(np.clip(relax, 0, 1))
            weights.append(0.25)
        
        if 'hr_normalized' in normalized:
            hr_norm = normalized['hr_normalized']
            relax = 0.5 - hr_norm * 0.3
            relaxation_contributions.append(np.clip(relax, 0, 1))
            weights.append(0.2)
        
        if not relaxation_contributions:
            return 0.5
        
        total_weight = sum(weights)
        if total_weight > 0:
            weighted_relax = sum(r * w for r, w in zip(relaxation_contributions, weights)) / total_weight
        else:
            weighted_relax = 0.5
        
        return float(np.clip(weighted_relax, 0, 1))
    
    def _calculate_arousal(self, normalized: Dict[str, float], raw: Dict[str, float]) -> float:
        arousal_contributions = []
        weights = []
        
        if 'hr_normalized' in normalized:
            hr_norm = normalized['hr_normalized']
            arousal_contributions.append(hr_norm)
            weights.append(0.35)
        
        if 'gsr_normalized' in normalized:
            gsr_norm = normalized['gsr_normalized']
            arousal_contributions.append(gsr_norm)
            weights.append(0.3)
        
        if 'beta_ratio' in normalized:
            beta_ratio = (normalized['beta_ratio'] - 0.25) * 2
            arousal_contributions.append(beta_ratio)
            weights.append(0.2)
        
        if 'alpha_ratio' in normalized:
            alpha_ratio = (0.3 - normalized['alpha_ratio']) * 2
            arousal_contributions.append(alpha_ratio)
            weights.append(0.15)
        
        if not arousal_contributions:
            return 0.0
        
        total_weight = sum(weights)
        if total_weight > 0:
            weighted_arousal = sum(a * w for a, w in zip(arousal_contributions, weights)) / total_weight
        else:
            weighted_arousal = 0.0
        
        return float(np.clip(weighted_arousal, -1, 1))
    
    def _calculate_valence(
        self, 
        normalized: Dict[str, float], 
        raw: Dict[str, float],
        stress_level: float,
        relaxation_index: float
    ) -> float:
        valence_base = (relaxation_index - stress_level)
        
        if 'alpha_beta_ratio' in normalized:
            ab_effect = (normalized['alpha_beta_ratio'] - 0.5) * 0.5
            valence_base += ab_effect
        
        if 'meditation_score' in normalized:
            med_effect = (normalized['meditation_score'] - 0.5) * 0.3
            valence_base += med_effect
        
        return float(np.clip(valence_base, -1, 1))
    
    def _calculate_anxiety_index(
        self, 
        stress_level: float, 
        arousal: float,
        normalized: Dict[str, float]
    ) -> float:
        anxiety = (stress_level * 0.6 + (arousal + 1) / 2 * 0.4)
        
        if 'theta_alpha_ratio' in normalized:
            theta_alpha = normalized.get('theta_alpha_ratio', 0.5)
            anxiety += (theta_alpha - 0.5) * 0.2
        
        return float(np.clip(anxiety, 0, 1))
    
    def _determine_emotion_state(
        self, 
        stress: float, 
        relaxation: float, 
        arousal: float, 
        valence: float
    ) -> tuple:
        emotion_states = []
        
        if stress > 0.8:
            emotion_states.append((EmotionState.VERY_STRESSED, stress))
        elif stress > 0.65:
            emotion_states.append((EmotionState.STRESSED, stress * 0.9))
        
        if relaxation > 0.8:
            emotion_states.append((EmotionState.VERY_RELAXED, relaxation))
        elif relaxation > 0.65:
            emotion_states.append((EmotionState.RELAXED, relaxation * 0.9))
        
        if arousal > 0.5 and valence < 0:
            emotion_states.append((EmotionState.ANXIOUS, (arousal + 1) / 2 * (1 - valence) / 2))
        elif arousal > 0.3 and valence > 0.3:
            emotion_states.append((EmotionState.EXCITED, (arousal + 1) / 2 * valence))
        
        if 0.4 <= stress <= 0.6 and 0.4 <= relaxation <= 0.6:
            emotion_states.append((EmotionState.NEUTRAL, 0.6))
        
        if relaxation > 0.5 and arousal < 0.2:
            emotion_states.append((EmotionState.CALM, relaxation * 0.8))
        
        if not emotion_states:
            return EmotionState.NEUTRAL, 0.5
        
        emotion_states.sort(key=lambda x: x[1], reverse=True)
        primary_emotion = emotion_states[0][0]
        confidence = min(emotion_states[0][1], 0.95)
        
        return primary_emotion, confidence
    
    def _calculate_trend(self, metric_name: str) -> float:
        if len(self.analysis_history) < 5:
            return 0.0
        
        recent_values = []
        for analysis in list(self.analysis_history)[-10:]:
            if metric_name == 'stress_level':
                recent_values.append(analysis.stress_level)
            elif metric_name == 'relaxation_index':
                recent_values.append(analysis.relaxation_index)
            elif metric_name == 'arousal':
                recent_values.append(analysis.arousal)
            elif metric_name == 'valence':
                recent_values.append(analysis.valence)
        
        if len(recent_values) < 5:
            return 0.0
        
        x = np.arange(len(recent_values))
        y = np.array(recent_values)
        
        slope, _ = np.polyfit(x, y, 1)
        
        return float(slope * 10)
    
    def _calculate_emotional_stability(self) -> float:
        if len(self.analysis_history) < 10:
            return 0.5
        
        recent_stress = [a.stress_level for a in list(self.analysis_history)[-10:]]
        recent_arousal = [a.arousal for a in list(self.analysis_history)[-10:]]
        
        stress_std = np.std(recent_stress)
        arousal_std = np.std(recent_arousal)
        
        variability = (stress_std * 0.5 + arousal_std * 0.5) * 5
        stability = 1.0 - np.clip(variability, 0, 1)
        
        return float(stability)
    
    def get_history_summary(self) -> Dict[str, Any]:
        if not self.analysis_history:
            return {}
        
        recent = list(self.analysis_history)[-10:]
        
        return {
            'average_stress': float(np.mean([a.stress_level for a in recent])),
            'average_relaxation': float(np.mean([a.relaxation_index for a in recent])),
            'average_arousal': float(np.mean([a.arousal for a in recent])),
            'average_valence': float(np.mean([a.valence for a in recent])),
            'dominant_emotion': max(set([a.primary_emotion for a in recent]), 
                                    key=lambda x: [a.primary_emotion for a in recent].count(x)),
            'samples_analyzed': len(self.analysis_history)
        }

emotion_analyzer = EmotionAnalyzer()
