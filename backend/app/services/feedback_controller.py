import numpy as np
from typing import Dict, Any, Optional, List
from collections import deque
from datetime import datetime
import uuid

from app.models.schemas import (
    EmotionAnalysisResult, 
    EmotionState, 
    ArtGenerationParams,
    ArtStyle,
    FeedbackLoopState,
    TherapySession
)

class BiofeedbackController:
    def __init__(self):
        self._sessions: Dict[str, TherapySession] = {}
        self._loop_states: Dict[str, FeedbackLoopState] = {}
        
        self._adaptation_rate = 0.3
        self._max_adaptation = 1.0
        
        self._emotion_mapping = {
            EmotionState.VERY_STRESSED: {
                'target_params': {
                    'intensity': 0.2,
                    'color_temperature': -0.8,
                    'movement_speed': 0.3,
                    'complexity': 0.3,
                    'harmony': 0.9
                },
                'preferred_style': ArtStyle.WAVES
            },
            EmotionState.STRESSED: {
                'target_params': {
                    'intensity': 0.3,
                    'color_temperature': -0.5,
                    'movement_speed': 0.4,
                    'complexity': 0.4,
                    'harmony': 0.8
                },
                'preferred_style': ArtStyle.AURORA
            },
            EmotionState.ANXIOUS: {
                'target_params': {
                    'intensity': 0.25,
                    'color_temperature': -0.6,
                    'movement_speed': 0.35,
                    'complexity': 0.35,
                    'harmony': 0.85
                },
                'preferred_style': ArtStyle.WAVES
            },
            EmotionState.NEUTRAL: {
                'target_params': {
                    'intensity': 0.5,
                    'color_temperature': 0.0,
                    'movement_speed': 0.6,
                    'complexity': 0.5,
                    'harmony': 0.6
                },
                'preferred_style': ArtStyle.PARTICLES
            },
            EmotionState.RELAXED: {
                'target_params': {
                    'intensity': 0.7,
                    'color_temperature': 0.4,
                    'movement_speed': 0.7,
                    'complexity': 0.6,
                    'harmony': 0.7
                },
                'preferred_style': ArtStyle.FRACTAL
            },
            EmotionState.VERY_RELAXED: {
                'target_params': {
                    'intensity': 0.85,
                    'color_temperature': 0.7,
                    'movement_speed': 0.8,
                    'complexity': 0.7,
                    'harmony': 0.8
                },
                'preferred_style': ArtStyle.GEOMETRIC
            },
            EmotionState.CALM: {
                'target_params': {
                    'intensity': 0.6,
                    'color_temperature': 0.2,
                    'movement_speed': 0.5,
                    'complexity': 0.5,
                    'harmony': 0.75
                },
                'preferred_style': ArtStyle.AURORA
            },
            EmotionState.EXCITED: {
                'target_params': {
                    'intensity': 0.9,
                    'color_temperature': 0.8,
                    'movement_speed': 1.2,
                    'complexity': 0.8,
                    'harmony': 0.5
                },
                'preferred_style': ArtStyle.PARTICLES
            }
        }
        
        self._audio_params = {
            'relaxed': {
                'base_frequency': 220,
                'volume': 0.3,
                'rhythm': 'slow_pad',
                'scale': 'major_pentatonic'
            },
            'neutral': {
                'base_frequency': 330,
                'volume': 0.4,
                'rhythm': 'ambient',
                'scale': 'dorian'
            },
            'stressed': {
                'base_frequency': 174,
                'volume': 0.25,
                'rhythm': 'slow_drone',
                'scale': 'natural_minor'
            }
        }
        
        self._current_params: Dict[str, ArtGenerationParams] = {}
        self._param_history: Dict[str, deque] = {}
    
    def create_session(
        self, 
        initial_emotion: EmotionState,
        target_emotion: EmotionState,
        selected_style: Optional[ArtStyle] = None,
        user_id: Optional[str] = None
    ) -> TherapySession:
        session_id = str(uuid.uuid4())
        
        session = TherapySession(
            session_id=session_id,
            user_id=user_id,
            start_time=datetime.now(),
            initial_emotion=initial_emotion,
            target_emotion=target_emotion,
            selected_style=selected_style or ArtStyle.PARTICLES,
            is_active=True,
            metadata={
                'created_at': datetime.now().isoformat()
            }
        )
        
        self._sessions[session_id] = session
        
        loop_state = FeedbackLoopState(
            session_id=session_id,
            start_time=datetime.now(),
            current_emotion=initial_emotion,
            target_emotion=target_emotion,
            is_adapting=True,
            adaptation_strength=0.5,
            progress_to_target=0.0,
            recent_history=[],
            session_statistics={
                'emotion_transitions': [],
                'average_stress': 0.5,
                'average_relaxation': 0.5,
                'total_duration_seconds': 0
            }
        )
        
        self._loop_states[session_id] = loop_state
        self._param_history[session_id] = deque(maxlen=50)
        
        initial_style = selected_style or self._emotion_mapping[initial_emotion]['preferred_style']
        initial_params = self._calculate_initial_params(initial_emotion, initial_style)
        self._current_params[session_id] = initial_params
        
        return session
    
    def _calculate_initial_params(self, emotion: EmotionState, style: ArtStyle) -> ArtGenerationParams:
        emotion_config = self._emotion_mapping.get(emotion, self._emotion_mapping[EmotionState.NEUTRAL])
        target_params = emotion_config['target_params']
        
        audio_category = self._get_audio_category(emotion)
        audio_config = self._audio_params[audio_category]
        
        return ArtGenerationParams(
            style=style,
            intensity=target_params['intensity'],
            color_temperature=target_params['color_temperature'],
            movement_speed=target_params['movement_speed'],
            complexity=target_params['complexity'],
            harmony=target_params['harmony'],
            audio_frequency=audio_config['base_frequency'],
            audio_volume=audio_config['volume'],
            rhythm_pattern=audio_config['rhythm'],
            additional_params={
                'scale': audio_config['scale']
            }
        )
    
    def _get_audio_category(self, emotion: EmotionState) -> str:
        if emotion in [EmotionState.VERY_STRESSED, EmotionState.STRESSED, EmotionState.ANXIOUS]:
            return 'stressed'
        elif emotion in [EmotionState.RELAXED, EmotionState.VERY_RELAXED, EmotionState.CALM]:
            return 'relaxed'
        else:
            return 'neutral'
    
    def update_feedback(
        self, 
        session_id: str, 
        analysis_result: EmotionAnalysisResult
    ) -> Dict[str, Any]:
        if session_id not in self._loop_states:
            return {'error': 'Session not found'}
        
        loop_state = self._loop_states[session_id]
        session = self._sessions.get(session_id)
        
        loop_state.recent_history.append(analysis_result)
        if len(loop_state.recent_history) > 20:
            loop_state.recent_history = loop_state.recent_history[-20:]
        
        previous_emotion = loop_state.current_emotion
        loop_state.current_emotion = analysis_result.primary_emotion
        
        if previous_emotion != analysis_result.primary_emotion:
            loop_state.session_statistics['emotion_transitions'].append({
                'from': previous_emotion,
                'to': analysis_result.primary_emotion,
                'timestamp': datetime.now().isoformat()
            })
        
        progress = self._calculate_progress(
            loop_state.current_emotion,
            loop_state.target_emotion,
            analysis_result
        )
        loop_state.progress_to_target = progress
        
        current_params = self._current_params.get(session_id)
        if current_params is None:
            current_params = self._calculate_initial_params(
                loop_state.current_emotion,
                session.selected_style if session else ArtStyle.PARTICLES
            )
        
        new_params = self._adapt_params(
            current_params,
            analysis_result,
            loop_state
        )
        
        self._current_params[session_id] = new_params
        self._param_history[session_id].append(new_params)
        
        self._update_statistics(loop_state, analysis_result)
        
        return {
            'session_id': session_id,
            'current_emotion': loop_state.current_emotion,
            'target_emotion': loop_state.target_emotion,
            'progress': progress,
            'art_params': new_params.model_dump(),
            'is_adapting': loop_state.is_adapting,
            'adaptation_strength': loop_state.adaptation_strength
        }
    
    def _calculate_progress(
        self, 
        current_emotion: EmotionState,
        target_emotion: EmotionState,
        analysis: EmotionAnalysisResult
    ) -> float:
        emotion_scores = {
            EmotionState.VERY_STRESSED: 0.0,
            EmotionState.STRESSED: 0.15,
            EmotionState.ANXIOUS: 0.1,
            EmotionState.NEUTRAL: 0.5,
            EmotionState.CALM: 0.6,
            EmotionState.RELAXED: 0.8,
            EmotionState.VERY_RELAXED: 1.0,
            EmotionState.EXCITED: 0.7
        }
        
        current_score = emotion_scores.get(current_emotion, 0.5)
        target_score = emotion_scores.get(target_emotion, 0.5)
        
        if target_score >= current_score:
            progress = current_score / max(target_score, 0.1)
        else:
            progress = 1.0 - abs(target_score - current_score)
        
        relax_factor = analysis.relaxation_index
        stress_factor = 1.0 - analysis.stress_level
        
        combined_progress = (progress * 0.6 + relax_factor * 0.25 + stress_factor * 0.15)
        
        return float(np.clip(combined_progress, 0.0, 1.0))
    
    def _adapt_params(
        self,
        current_params: ArtGenerationParams,
        analysis: EmotionAnalysisResult,
        loop_state: FeedbackLoopState
    ) -> ArtGenerationParams:
        target_emotion = loop_state.target_emotion
        target_config = self._emotion_mapping.get(target_emotion, self._emotion_mapping[EmotionState.RELAXED])
        target_vals = target_config['target_params']
        
        stress_level = analysis.stress_level
        relaxation_index = analysis.relaxation_index
        arousal = analysis.arousal
        
        need_adaptation = False
        adaptation_direction = 0
        
        if target_emotion in [EmotionState.RELAXED, EmotionState.VERY_RELAXED, EmotionState.CALM]:
            if stress_level > 0.6:
                need_adaptation = True
                adaptation_direction = -1
            elif relaxation_index < 0.5:
                need_adaptation = True
                adaptation_direction = -1
        elif target_emotion in [EmotionState.EXCITED]:
            if arousal < 0.2:
                need_adaptation = True
                adaptation_direction = 1
        
        if not need_adaptation:
            return current_params
        
        adaptation_rate = self._adaptation_rate * loop_state.adaptation_strength
        
        new_intensity = current_params.intensity
        new_color_temp = current_params.color_temperature
        new_speed = current_params.movement_speed
        new_complexity = current_params.complexity
        new_harmony = current_params.harmony
        
        if adaptation_direction < 0:
            target_intensity = target_vals['intensity'] * 0.8
            target_color = target_vals['color_temperature'] * 1.2
            target_speed = target_vals['movement_speed'] * 0.7
            target_complexity = target_vals['complexity'] * 0.7
            target_harmony = min(target_vals['harmony'] * 1.1, 1.0)
        else:
            target_intensity = min(target_vals['intensity'] * 1.2, 1.0)
            target_color = target_vals['color_temperature'] * 1.1
            target_speed = min(target_vals['movement_speed'] * 1.2, 2.0)
            target_complexity = min(target_vals['complexity'] * 1.1, 1.0)
            target_harmony = target_vals['harmony'] * 0.9
        
        new_intensity = current_params.intensity + (target_intensity - current_params.intensity) * adaptation_rate
        new_color_temp = current_params.color_temperature + (target_color - current_params.color_temperature) * adaptation_rate
        new_speed = current_params.movement_speed + (target_speed - current_params.movement_speed) * adaptation_rate
        new_complexity = current_params.complexity + (target_complexity - current_params.complexity) * adaptation_rate
        new_harmony = current_params.harmony + (target_harmony - current_params.harmony) * adaptation_rate
        
        audio_category = self._get_audio_category(loop_state.current_emotion)
        audio_config = self._audio_params[audio_category]
        
        return ArtGenerationParams(
            style=current_params.style,
            intensity=float(np.clip(new_intensity, 0.0, 1.0)),
            color_temperature=float(np.clip(new_color_temp, -1.0, 1.0)),
            movement_speed=float(np.clip(new_speed, 0.0, 2.0)),
            complexity=float(np.clip(new_complexity, 0.0, 1.0)),
            harmony=float(np.clip(new_harmony, 0.0, 1.0)),
            audio_frequency=audio_config['base_frequency'],
            audio_volume=audio_config['volume'],
            rhythm_pattern=audio_config['rhythm'],
            additional_params={
                'scale': audio_config['scale'],
                'stress_level': stress_level,
                'relaxation_index': relaxation_index
            }
        )
    
    def _update_statistics(self, loop_state: FeedbackLoopState, analysis: EmotionAnalysisResult):
        stats = loop_state.session_statistics
        
        if 'stress_history' not in stats:
            stats['stress_history'] = []
        if 'relaxation_history' not in stats:
            stats['relaxation_history'] = []
        
        stats['stress_history'].append(analysis.stress_level)
        stats['relaxation_history'].append(analysis.relaxation_index)
        
        if len(stats['stress_history']) > 100:
            stats['stress_history'] = stats['stress_history'][-100:]
            stats['relaxation_history'] = stats['relaxation_history'][-100:]
        
        stats['average_stress'] = float(np.mean(stats['stress_history']))
        stats['average_relaxation'] = float(np.mean(stats['relaxation_history']))
        
        duration = (datetime.now() - loop_state.start_time).total_seconds()
        stats['total_duration_seconds'] = duration
    
    def get_current_params(self, session_id: str) -> Optional[ArtGenerationParams]:
        return self._current_params.get(session_id)
    
    def get_loop_state(self, session_id: str) -> Optional[FeedbackLoopState]:
        return self._loop_states.get(session_id)
    
    def get_session(self, session_id: str) -> Optional[TherapySession]:
        return self._sessions.get(session_id)
    
    def end_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        if session_id not in self._sessions:
            return None
        
        session = self._sessions[session_id]
        loop_state = self._loop_states.get(session_id)
        
        session.end_time = datetime.now()
        session.is_active = False
        
        summary = {
            'session_id': session_id,
            'start_time': session.start_time.isoformat(),
            'end_time': session.end_time.isoformat() if session.end_time else None,
            'duration_seconds': (session.end_time - session.start_time).total_seconds() if session.end_time else 0,
            'initial_emotion': session.initial_emotion,
            'target_emotion': session.target_emotion,
            'final_emotion': loop_state.current_emotion if loop_state else None,
            'statistics': loop_state.session_statistics if loop_state else {},
            'progress': loop_state.progress_to_target if loop_state else 0.0
        }
        
        del self._sessions[session_id]
        if session_id in self._loop_states:
            del self._loop_states[session_id]
        if session_id in self._current_params:
            del self._current_params[session_id]
        if session_id in self._param_history:
            del self._param_history[session_id]
        
        return summary
    
    def set_adaptation_strength(self, session_id: str, strength: float) -> bool:
        if session_id not in self._loop_states:
            return False
        
        self._loop_states[session_id].adaptation_strength = np.clip(strength, 0.0, 1.0)
        return True
    
    def toggle_adaptation(self, session_id: str) -> Optional[bool]:
        if session_id not in self._loop_states:
            return None
        
        self._loop_states[session_id].is_adapting = not self._loop_states[session_id].is_adapting
        return self._loop_states[session_id].is_adapting

feedback_controller = BiofeedbackController()
