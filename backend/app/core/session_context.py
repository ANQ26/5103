import asyncio
import uuid
from typing import Dict, Optional, Any, List
from datetime import datetime
from dataclasses import dataclass, field
from contextlib import asynccontextmanager
from collections import OrderedDict

from app.core.logging import get_logger
from app.models.schemas import (
    EmotionState,
    ArtStyle,
    TherapySession,
    FeedbackLoopState,
    ArtGenerationParams,
    EmotionAnalysisResult,
    BiofeedbackData,
)

from app.services.data_simulator import WearableDataSimulator
from app.services.data_processor import BiofeedbackDataProcessor
from app.services.emotion_analyzer import EmotionAnalyzer
from app.services.feedback_controller import BiofeedbackController

logger = get_logger(__name__)


@dataclass
class SessionStatistics:
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    total_samples: int = 0
    emotion_transitions: List[Dict[str, Any]] = field(default_factory=list)
    avg_stress: float = 0.0
    avg_relaxation: float = 0.0
    peak_stress: float = 0.0
    peak_relaxation: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "total_samples": self.total_samples,
            "emotion_transitions": self.emotion_transitions,
            "avg_stress": self.avg_stress,
            "avg_relaxation": self.avg_relaxation,
            "peak_stress": self.peak_stress,
            "peak_relaxation": self.peak_relaxation,
        }


class SessionContext:
    def __init__(
        self,
        session_id: str,
        initial_emotion: EmotionState = EmotionState.NEUTRAL,
        target_emotion: EmotionState = EmotionState.RELAXED,
        selected_style: ArtStyle = ArtStyle.PARTICLES,
        user_id: Optional[str] = None,
    ):
        self.session_id = session_id
        self.user_id = user_id
        self.created_at = datetime.now()
        self._is_active = True
        self._lock = asyncio.Lock()
        
        logger.info(
            f"Creating session context: {session_id}, "
            f"initial: {initial_emotion.value}, "
            f"target: {target_emotion.value}, "
            f"style: {selected_style.value}"
        )
        
        self.simulator = WearableDataSimulator()
        self.processor = BiofeedbackDataProcessor()
        self.emotion_analyzer = EmotionAnalyzer()
        self.feedback_controller = BiofeedbackController()
        
        self._therapy_session: Optional[TherapySession] = None
        self._statistics = SessionStatistics()
        self._current_emotion: Optional[EmotionState] = initial_emotion
        self._previous_emotion: Optional[EmotionState] = None
        
        self._initialize_services(
            initial_emotion,
            target_emotion,
            selected_style
        )
    
    def _initialize_services(
        self,
        initial_emotion: EmotionState,
        target_emotion: EmotionState,
        selected_style: ArtStyle
    ):
        self._therapy_session = TherapySession(
            session_id=self.session_id,
            user_id=self.user_id,
            start_time=self.created_at,
            initial_emotion=initial_emotion,
            target_emotion=target_emotion,
            selected_style=selected_style,
            is_active=True,
            metadata={
                "created_at": self.created_at.isoformat()
            }
        )
        
        self.feedback_controller.create_session(
            initial_emotion=initial_emotion,
            target_emotion=target_emotion,
            selected_style=selected_style,
            user_id=self.user_id
        )
        
        self.simulator.set_emotion_state(initial_emotion)
        
        logger.info(f"Session context initialized: {self.session_id}")
    
    async def start(self) -> bool:
        async with self._lock:
            if not self._is_active:
                return False
            
            await self.simulator.start_simulation()
            logger.info(f"Session started: {self.session_id}")
            return True
    
    async def stop(self) -> Optional[Dict[str, Any]]:
        async with self._lock:
            if not self._is_active:
                return None
            
            self._is_active = False
            self._statistics.end_time = datetime.now()
            
            if self._therapy_session:
                self._therapy_session.end_time = datetime.now()
                self._therapy_session.is_active = False
            
            await self.simulator.stop_simulation()
            
            summary = {
                "session_id": self.session_id,
                **self._statistics.to_dict(),
                "initial_emotion": self._therapy_session.initial_emotion.value if self._therapy_session else None,
                "target_emotion": self._therapy_session.target_emotion.value if self._therapy_session else None,
                "final_emotion": self._current_emotion.value if self._current_emotion else None,
            }
            
            logger.info(
                f"Session stopped: {self.session_id}, "
                f"duration: {(self._statistics.end_time - self.created_at).total_seconds():.1f}s, "
                f"samples: {self._statistics.total_samples}"
            )
            
            return summary
    
    async def process_next_sample(self) -> Optional[Dict[str, Any]]:
        async with self._lock:
            if not self._is_active:
                return None
            
            bio_data = self.simulator.generate_sample()
            
            processed_data = self.processor.process_sample(bio_data)
            
            analysis_result = self.emotion_analyzer.analyze(processed_data)
            
            self._update_statistics(analysis_result)
            
            feedback_result = self.feedback_controller.update_feedback(
                self.session_id,
                analysis_result
            )
            
            art_params = self.feedback_controller.get_current_params(self.session_id)
            loop_state = self.feedback_controller.get_loop_state(self.session_id)
            
            if loop_state:
                self._previous_emotion = self._current_emotion
                self._current_emotion = loop_state.current_emotion
                
                if (self._previous_emotion is not None and 
                    self._previous_emotion != self._current_emotion):
                    self._statistics.emotion_transitions.append({
                        "from": self._previous_emotion.value,
                        "to": self._current_emotion.value,
                        "timestamp": datetime.now().isoformat()
                    })
                    logger.debug(
                        f"Emotion transition: {self._previous_emotion.value} -> {self._current_emotion.value}"
                    )
            
            return {
                "biofeedback": bio_data,
                "analysis": analysis_result,
                "feedback": feedback_result,
                "art_params": art_params,
                "loop_state": loop_state,
            }
    
    def _update_statistics(self, analysis: EmotionAnalysisResult):
        self._statistics.total_samples += 1
        
        total = self._statistics.total_samples
        self._statistics.avg_stress = (
            (self._statistics.avg_stress * (total - 1) + analysis.stress_level) / total
        )
        self._statistics.avg_relaxation = (
            (self._statistics.avg_relaxation * (total - 1) + analysis.relaxation_index) / total
        )
        
        self._statistics.peak_stress = max(self._statistics.peak_stress, analysis.stress_level)
        self._statistics.peak_relaxation = max(self._statistics.peak_relaxation, analysis.relaxation_index)
    
    def set_emotion_state(self, emotion: EmotionState) -> bool:
        if not self._is_active:
            return False
        
        self.simulator.set_emotion_state(emotion)
        logger.info(f"Manual emotion set: {emotion.value} for session: {self.session_id}")
        return True
    
    def get_current_params(self) -> Optional[ArtGenerationParams]:
        return self.feedback_controller.get_current_params(self.session_id)
    
    def get_loop_state(self) -> Optional[FeedbackLoopState]:
        return self.feedback_controller.get_loop_state(self.session_id)
    
    def get_session(self) -> Optional[TherapySession]:
        return self._therapy_session
    
    def get_statistics(self) -> SessionStatistics:
        return self._statistics
    
    @property
    def is_active(self) -> bool:
        return self._is_active
    
    def __del__(self):
        if self._is_active:
            logger.warning(f"Session {self.session_id} was not properly stopped!")


class SessionManager:
    _instance = None
    
    MAX_ACTIVE_SESSIONS = 100
    SESSION_TIMEOUT_SECONDS = 3600
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        self._sessions: OrderedDict[str, SessionContext] = OrderedDict()
        self._session_user_map: Dict[str, List[str]] = {}
        self._lock = asyncio.Lock()
        self._initialized = True
    
    async def create_session(
        self,
        initial_emotion: EmotionState = EmotionState.NEUTRAL,
        target_emotion: EmotionState = EmotionState.RELAXED,
        selected_style: ArtStyle = ArtStyle.PARTICLES,
        user_id: Optional[str] = None,
    ) -> SessionContext:
        async with self._lock:
            if len(self._sessions) >= self.MAX_ACTIVE_SESSIONS:
                oldest_key = next(iter(self._sessions))
                old_session = self._sessions[oldest_key]
                await old_session.stop()
                del self._sessions[oldest_key]
                logger.warning(
                    f"Evicted oldest session {oldest_key} due to max session limit"
                )
            
            session_id = str(uuid.uuid4())
            
            context = SessionContext(
                session_id=session_id,
                initial_emotion=initial_emotion,
                target_emotion=target_emotion,
                selected_style=selected_style,
                user_id=user_id
            )
            
            self._sessions[session_id] = context
            
            if user_id:
                if user_id not in self._session_user_map:
                    self._session_user_map[user_id] = []
                self._session_user_map[user_id].append(session_id)
            
            await context.start()
            
            logger.info(
                f"Created new session: {session_id}, "
                f"total active: {len(self._sessions)}"
            )
            
            return context
    
    def get_session(self, session_id: str) -> Optional[SessionContext]:
        return self._sessions.get(session_id)
    
    async def end_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        async with self._lock:
            if session_id not in self._sessions:
                return None
            
            session = self._sessions[session_id]
            summary = await session.stop()
            
            if session.user_id and session.user_id in self._session_user_map:
                if session_id in self._session_user_map[session.user_id]:
                    self._session_user_map[session.user_id].remove(session_id)
            
            del self._sessions[session_id]
            
            logger.info(
                f"Ended session: {session_id}, "
                f"remaining active: {len(self._sessions)}"
            )
            
            return summary
    
    def get_active_count(self) -> int:
        return len(self._sessions)
    
    def get_user_sessions(self, user_id: str) -> List[SessionContext]:
        session_ids = self._session_user_map.get(user_id, [])
        return [self._sessions[sid] for sid in session_ids if sid in self._sessions]
    
    async def cleanup_expired_sessions(self):
        async with self._lock:
            now = datetime.now()
            expired_count = 0
            
            expired_ids = [
                sid for sid, ctx in self._sessions.items()
                if (now - ctx.created_at).total_seconds() > self.SESSION_TIMEOUT_SECONDS
            ]
            
            for sid in expired_ids:
                session = self._sessions[sid]
                await session.stop()
                
                if session.user_id and session.user_id in self._session_user_map:
                    if sid in self._session_user_map[session.user_id]:
                        self._session_user_map[session.user_id].remove(sid)
                
                del self._sessions[sid]
                expired_count += 1
            
            if expired_count > 0:
                logger.info(f"Cleaned up {expired_count} expired sessions")
            
            return expired_count
    
    async def shutdown_all(self):
        async with self._lock:
            logger.warning(
                f"Shutting down all {len(self._sessions)} active sessions..."
            )
            
            for session_id in list(self._sessions.keys()):
                session = self._sessions[session_id]
                await session.stop()
                del self._sessions[session_id]
            
            self._session_user_map.clear()
            
            logger.info("All sessions shut down")


_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


@asynccontextmanager
async def session_scope(
    initial_emotion: EmotionState = EmotionState.NEUTRAL,
    target_emotion: EmotionState = EmotionState.RELAXED,
    selected_style: ArtStyle = ArtStyle.PARTICLES,
    user_id: Optional[str] = None,
):
    manager = get_session_manager()
    context = await manager.create_session(
        initial_emotion=initial_emotion,
        target_emotion=target_emotion,
        selected_style=selected_style,
        user_id=user_id
    )
    
    try:
        yield context
    finally:
        await manager.end_session(context.session_id)
