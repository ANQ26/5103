import asyncio
import json
from datetime import datetime
from typing import Dict, Any, Optional, List
from uuid import UUID

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.config import settings
from app.models.schemas import (
    EmotionState, 
    ArtStyle,
    TherapySession,
    EmotionAnalysisResult,
    ArtGenerationParams
)
from app.services.data_simulator import simulator
from app.services.data_processor import processor
from app.services.emotion_analyzer import emotion_analyzer
from app.services.feedback_controller import feedback_controller

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="基于多模态生物反馈的生成式神经美学疗愈系统"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SessionCreateRequest(BaseModel):
    initial_emotion: EmotionState = EmotionState.NEUTRAL
    target_emotion: EmotionState = EmotionState.RELAXED
    selected_style: Optional[ArtStyle] = None
    user_id: Optional[str] = None

class SessionResponse(BaseModel):
    session_id: str
    start_time: datetime
    initial_emotion: EmotionState
    target_emotion: EmotionState
    selected_style: ArtStyle
    is_active: bool

class EmotionStateResponse(BaseModel):
    current_emotion: EmotionState
    stress_level: float
    relaxation_index: float
    arousal: float
    valence: float
    confidence: float

class ArtParamsResponse(BaseModel):
    session_id: str
    params: Dict[str, Any]

class SessionSummaryResponse(BaseModel):
    session_id: str
    start_time: datetime
    end_time: Optional[datetime]
    duration_seconds: float
    initial_emotion: EmotionState
    target_emotion: EmotionState
    final_emotion: Optional[EmotionState]
    progress: float
    statistics: Dict[str, Any]

active_connections: Dict[str, WebSocket] = {}
simulation_tasks: Dict[str, asyncio.Task] = {}

@app.get("/")
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "running",
        "description": "基于多模态生物反馈的生成式神经美学疗愈系统"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.post("/api/v1/sessions", response_model=SessionResponse)
async def create_session(request: SessionCreateRequest):
    session = feedback_controller.create_session(
        initial_emotion=request.initial_emotion,
        target_emotion=request.target_emotion,
        selected_style=request.selected_style,
        user_id=request.user_id
    )
    
    simulator.set_emotion_state(request.initial_emotion)
    await simulator.start_simulation()
    
    return SessionResponse(
        session_id=session.session_id,
        start_time=session.start_time,
        initial_emotion=session.initial_emotion,
        target_emotion=session.target_emotion,
        selected_style=session.selected_style,
        is_active=session.is_active
    )

@app.get("/api/v1/sessions/{session_id}")
async def get_session(session_id: str):
    session = feedback_controller.get_session(session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    loop_state = feedback_controller.get_loop_state(session_id)
    current_params = feedback_controller.get_current_params(session_id)
    
    return {
        "session": {
            "session_id": session.session_id,
            "start_time": session.start_time,
            "initial_emotion": session.initial_emotion,
            "target_emotion": session.target_emotion,
            "is_active": session.is_active
        },
        "loop_state": {
            "current_emotion": loop_state.current_emotion if loop_state else None,
            "progress_to_target": loop_state.progress_to_target if loop_state else 0.0,
            "is_adapting": loop_state.is_adapting if loop_state else False
        },
        "current_params": current_params.model_dump() if current_params else None
    }

@app.get("/api/v1/sessions/{session_id}/emotion")
async def get_current_emotion(session_id: str):
    loop_state = feedback_controller.get_loop_state(session_id)
    if not loop_state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    history = emotion_analyzer.get_history_summary()
    
    return {
        "current_emotion": loop_state.current_emotion,
        "target_emotion": loop_state.target_emotion,
        "progress": loop_state.progress_to_target,
        "history_summary": history
    }

@app.get("/api/v1/sessions/{session_id}/art-params")
async def get_art_params(session_id: str):
    params = feedback_controller.get_current_params(session_id)
    if not params:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found or no params available"
        )
    
    return ArtParamsResponse(
        session_id=session_id,
        params=params.model_dump()
    )

@app.post("/api/v1/sessions/{session_id}/adaptation-strength")
async def set_adaptation_strength(session_id: str, strength: float):
    if strength < 0 or strength > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Adaptation strength must be between 0 and 1"
        )
    
    success = feedback_controller.set_adaptation_strength(session_id, strength)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return {"session_id": session_id, "adaptation_strength": strength}

@app.post("/api/v1/sessions/{session_id}/toggle-adaptation")
async def toggle_adaptation(session_id: str):
    is_adapting = feedback_controller.toggle_adaptation(session_id)
    if is_adapting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return {"session_id": session_id, "is_adapting": is_adapting}

@app.post("/api/v1/sessions/{session_id}/end")
async def end_session(session_id: str):
    summary = feedback_controller.end_session(session_id)
    if not summary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    if session_id in simulation_tasks:
        simulation_tasks[session_id].cancel()
        del simulation_tasks[session_id]
    
    if session_id in active_connections:
        try:
            await active_connections[session_id].close()
        except:
            pass
        del active_connections[session_id]
    
    await simulator.stop_simulation()
    
    return summary

@app.get("/api/v1/emotion-states")
async def get_emotion_states():
    return {
        "emotion_states": [state.value for state in EmotionState],
        "art_styles": [style.value for style in ArtStyle]
    }

@app.get("/api/v1/simulator/status")
async def get_simulator_status():
    return {
        "is_active": simulator.is_active(),
        "current_emotion": simulator.get_current_emotion()
    }

@app.post("/api/v1/simulator/emotion/{emotion}")
async def set_simulator_emotion(emotion: EmotionState):
    simulator.set_emotion_state(emotion)
    return {"current_emotion": emotion}

async def run_simulation_loop(session_id: str, websocket: WebSocket):
    interval = 1.0 / 10
    
    while simulator.is_active():
        try:
            bio_data = simulator.generate_sample()
            
            processed_data = processor.process_sample(bio_data)
            
            analysis_result = emotion_analyzer.analyze(processed_data)
            
            feedback_result = feedback_controller.update_feedback(session_id, analysis_result)
            
            art_params = feedback_controller.get_current_params(session_id)
            
            message = {
                "type": "data_update",
                "timestamp": datetime.now().isoformat(),
                "biofeedback": {
                    "heart_rate": bio_data.heart_rate,
                    "hrv": bio_data.hrv,
                    "gsr_tonic": bio_data.gsr_tonic,
                    "gsr_phasic": bio_data.gsr_phasic,
                    "skin_temperature": bio_data.skin_temperature,
                    "respiration_rate": bio_data.respiration_rate,
                    "eeg_alpha": bio_data.eeg_alpha,
                    "eeg_beta": bio_data.eeg_beta
                },
                "emotion_analysis": {
                    "primary_emotion": analysis_result.primary_emotion.value,
                    "stress_level": analysis_result.stress_level,
                    "relaxation_index": analysis_result.relaxation_index,
                    "arousal": analysis_result.arousal,
                    "valence": analysis_result.valence,
                    "confidence": analysis_result.confidence,
                    "anxiety_index": analysis_result.anxiety_index,
                    "attention_score": analysis_result.attention_score,
                    "meditation_score": analysis_result.meditation_score
                },
                "feedback_loop": {
                    "current_emotion": feedback_result.get('current_emotion', '').value if feedback_result.get('current_emotion') else None,
                    "target_emotion": feedback_result.get('target_emotion', '').value if feedback_result.get('target_emotion') else None,
                    "progress": feedback_result.get('progress', 0.0),
                    "is_adapting": feedback_result.get('is_adapting', True),
                    "adaptation_strength": feedback_result.get('adaptation_strength', 0.5)
                },
                "art_params": art_params.model_dump() if art_params else None
            }
            
            await websocket.send_json(message)
            await asyncio.sleep(interval)
            
        except WebSocketDisconnect:
            break
        except Exception as e:
            print(f"Simulation loop error: {e}")
            await asyncio.sleep(interval)

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    
    active_connections[session_id] = websocket
    
    try:
        welcome_message = {
            "type": "connection_established",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        }
        await websocket.send_json(welcome_message)
        
        simulation_task = asyncio.create_task(
            run_simulation_loop(session_id, websocket)
        )
        simulation_tasks[session_id] = simulation_task
        
        while True:
            try:
                data = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=0.1
                )
                
                message = json.loads(data)
                await handle_client_message(message, session_id, websocket)
                
            except asyncio.TimeoutError:
                continue
            except WebSocketDisconnect:
                break
                
    except WebSocketDisconnect:
        pass
    finally:
        if session_id in active_connections:
            del active_connections[session_id]
        
        if session_id in simulation_tasks:
            simulation_tasks[session_id].cancel()
            del simulation_tasks[session_id]

async def handle_client_message(message: Dict[str, Any], session_id: str, websocket: WebSocket):
    message_type = message.get("type")
    
    if message_type == "set_emotion":
        emotion_str = message.get("emotion")
        try:
            emotion = EmotionState(emotion_str)
            simulator.set_emotion_state(emotion)
            
            response = {
                "type": "emotion_changed",
                "new_emotion": emotion.value,
                "timestamp": datetime.now().isoformat()
            }
            await websocket.send_json(response)
        except ValueError:
            pass
    
    elif message_type == "set_adaptation_strength":
        strength = message.get("strength", 0.5)
        feedback_controller.set_adaptation_strength(session_id, strength)
    
    elif message_type == "toggle_adaptation":
        feedback_controller.toggle_adaptation(session_id)
    
    elif message_type == "set_art_style":
        style_str = message.get("style")
        try:
            style = ArtStyle(style_str)
            current_params = feedback_controller.get_current_params(session_id)
            if current_params:
                current_params.style = style
        except ValueError:
            pass
    
    elif message_type == "request_status":
        loop_state = feedback_controller.get_loop_state(session_id)
        current_params = feedback_controller.get_current_params(session_id)
        
        status_response = {
            "type": "status_response",
            "timestamp": datetime.now().isoformat(),
            "loop_state": loop_state.model_dump() if loop_state else None,
            "art_params": current_params.model_dump() if current_params else None
        }
        await websocket.send_json(status_response)

@app.on_event("startup")
async def startup_event():
    print(f"Starting {settings.PROJECT_NAME} v{settings.VERSION}")

@app.on_event("shutdown")
async def shutdown_event():
    for task in simulation_tasks.values():
        task.cancel()
    
    for conn in active_connections.values():
        try:
            await conn.close()
        except:
            pass
    
    await simulator.stop_simulation()
    print("Shutdown complete")
