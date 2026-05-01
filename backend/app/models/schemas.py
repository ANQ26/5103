from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class EmotionState(str, Enum):
    VERY_STRESSED = "very_stressed"
    STRESSED = "stressed"
    NEUTRAL = "neutral"
    RELAXED = "relaxed"
    VERY_RELAXED = "very_relaxed"
    ANXIOUS = "anxious"
    EXCITED = "excited"
    CALM = "calm"

class ArtStyle(str, Enum):
    PARTICLES = "particles"
    FRACTAL = "fractal"
    WAVES = "waves"
    GEOMETRIC = "geometric"
    AURORA = "aurora"

class BiofeedbackData(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    
    heart_rate: float = Field(..., description="实时心率 BPM")
    hrv: Optional[float] = Field(None, description="心率变异性 (ms)")
    hrv_sdnn: Optional[float] = Field(None, description="SDNN 时域指标")
    hrv_rmssd: Optional[float] = Field(None, description="RMSSD 时域指标")
    
    eeg_alpha: Optional[List[float]] = Field(None, description="Alpha 频段功率 8-13Hz")
    eeg_beta: Optional[List[float]] = Field(None, description="Beta 频段功率 13-30Hz")
    eeg_theta: Optional[List[float]] = Field(None, description="Theta 频段功率 4-8Hz")
    eeg_delta: Optional[List[float]] = Field(None, description="Delta 频段功率 0.5-4Hz")
    eeg_gamma: Optional[List[float]] = Field(None, description="Gamma 频段功率 30-100Hz")
    
    gsr_tonic: Optional[float] = Field(None, description="皮肤电导水平 (μS)")
    gsr_phasic: Optional[float] = Field(None, description="皮肤电反应瞬态变化")
    skin_temperature: Optional[float] = Field(None, description="皮肤温度 (°C)")
    
    respiration_rate: Optional[float] = Field(None, description="呼吸频率 (次/分钟)")

class EmotionAnalysisResult(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    
    primary_emotion: EmotionState
    confidence: float = Field(..., ge=0, le=1)
    
    arousal: float = Field(..., ge=-1, le=1, description="唤醒度 -1到1")
    valence: float = Field(..., ge=-1, le=1, description="效价 -1到1")
    
    stress_level: float = Field(..., ge=0, le=1, description="压力水平 0-1")
    relaxation_index: float = Field(..., ge=0, le=1, description="放松指数 0-1")
    anxiety_index: float = Field(..., ge=0, le=1, description="焦虑指数 0-1")
    
    attention_score: Optional[float] = Field(None, ge=0, le=1, description="注意力分数")
    meditation_score: Optional[float] = Field(None, ge=0, le=1, description="冥想分数")
    
    emotional_features: Dict[str, float] = Field(default_factory=dict)

class ArtGenerationParams(BaseModel):
    style: ArtStyle = ArtStyle.PARTICLES
    intensity: float = Field(..., ge=0, le=1)
    color_temperature: float = Field(..., ge=-1, le=1)
    movement_speed: float = Field(..., ge=0, le=2)
    complexity: float = Field(..., ge=0, le=1)
    harmony: float = Field(..., ge=0, le=1)
    
    audio_frequency: Optional[float] = Field(None)
    audio_volume: Optional[float] = Field(None, ge=0, le=1)
    rhythm_pattern: Optional[str] = Field(None)
    
    additional_params: Dict[str, Any] = Field(default_factory=dict)

class FeedbackLoopState(BaseModel):
    session_id: str
    start_time: datetime
    current_emotion: EmotionState
    target_emotion: EmotionState
    is_adapting: bool
    
    adaptation_strength: float = Field(..., ge=0, le=1)
    progress_to_target: float = Field(..., ge=0, le=1)
    
    recent_history: List[EmotionAnalysisResult] = Field(default_factory=list)
    session_statistics: Dict[str, Any] = Field(default_factory=dict)

class TherapySession(BaseModel):
    session_id: str
    user_id: Optional[str] = None
    start_time: datetime
    end_time: Optional[datetime] = None
    
    initial_emotion: EmotionState
    target_emotion: EmotionState
    selected_style: ArtStyle
    
    is_active: bool = True
    
    metadata: Dict[str, Any] = Field(default_factory=dict)

class WebSocketMessage(BaseModel):
    message_type: str
    payload: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.now)
