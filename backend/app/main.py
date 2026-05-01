import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any, Optional
from dataclasses import dataclass, field

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, status, Depends
from fastapi.responses import JSONResponse
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel, Field
import uvicorn

from app.core import (
    setup_logging,
    get_logger,
    settings,
    session_auth,
    SessionToken,
    rate_limit,
    rate_limiter,
    session_cache,
    art_params_cache,
    emotion_cache,
    get_session_manager,
    SessionContext,
    SessionManager,
    AppBaseError,
    SessionNotFoundError,
    InvalidParameterError,
    AuthenticationError,
    ErrorResponse,
    create_error_response,
    register_exception_handlers,
    handle_exceptions,
    register_middlewares,
)
from app.models.schemas import (
    EmotionState, 
    ArtStyle,
    TherapySession,
    EmotionAnalysisResult,
    ArtGenerationParams,
    FeedbackLoopState,
)


setup_logging(log_level="INFO")
logger = get_logger(__name__)


active_connections: Dict[str, WebSocket] = {}
simulation_tasks: Dict[str, asyncio.Task] = {}
connection_locks: Dict[str, asyncio.Lock] = {}


@dataclass
class SessionInfo:
    context: SessionContext
    token: SessionToken
    created_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)


session_info_map: Dict[str, SessionInfo] = {}


class SessionCreateRequest(BaseModel):
    initial_emotion: EmotionState = Field(
        default=EmotionState.NEUTRAL,
        description="初始情绪状态"
    )
    target_emotion: EmotionState = Field(
        default=EmotionState.RELAXED,
        description="目标情绪状态"
    )
    selected_style: Optional[ArtStyle] = Field(
        default=None,
        description="选择的艺术风格"
    )
    user_id: Optional[str] = Field(
        default=None,
        description="用户ID（可选）"
    )
    
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "initial_emotion": "neutral",
                    "target_emotion": "relaxed",
                    "selected_style": "particles"
                }
            ]
        }
    }


class SessionResponse(BaseModel):
    session_id: str = Field(..., description="会话ID")
    token: str = Field(..., description="会话认证令牌")
    start_time: datetime = Field(..., description="开始时间")
    initial_emotion: EmotionState = Field(..., description="初始情绪")
    target_emotion: EmotionState = Field(..., description="目标情绪")
    selected_style: ArtStyle = Field(..., description="选择的风格")
    is_active: bool = Field(..., description="是否活跃")


class EmotionStateResponse(BaseModel):
    current_emotion: EmotionState
    stress_level: float = Field(..., ge=0, le=1)
    relaxation_index: float = Field(..., ge=0, le=1)
    arousal: float = Field(..., ge=-1, le=1)
    valence: float = Field(..., ge=-1, le=1)
    confidence: float = Field(..., ge=0, le=1)


class ArtParamsResponse(BaseModel):
    session_id: str
    params: Dict[str, Any]


class SessionSummaryResponse(BaseModel):
    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: float
    initial_emotion: EmotionState
    target_emotion: EmotionState
    final_emotion: Optional[EmotionState] = None
    progress: float = Field(..., ge=0, le=1)
    statistics: Dict[str, Any]


def get_session_context(session_id: str) -> SessionContext:
    manager = get_session_manager()
    context = manager.get_session(session_id)
    
    if not context:
        raise SessionNotFoundError(
            message=f"Session {session_id} not found or has ended",
            detail=f"Session ID: {session_id}"
        )
    
    if not context.is_active:
        raise SessionNotFoundError(
            message=f"Session {session_id} is no longer active",
            detail=f"Session was previously ended"
        )
    
    return context


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    
    manager = get_session_manager()
    logger.info(f"Session manager initialized, max sessions: {manager.MAX_ACTIVE_SESSIONS}")
    
    rate_limiter.configure_endpoint("create_session", requests_per_second=5.0, burst=10)
    rate_limiter.configure_endpoint("get_session", requests_per_second=10.0, burst=20)
    rate_limiter.configure_endpoint("websocket", requests_per_second=100.0, burst=200)
    
    logger.info("Rate limits configured")
    
    yield
    
    logger.warning("Shutting down application...")
    
    for task_id, task in list(simulation_tasks.items()):
        if not task.done():
            task.cancel()
            logger.debug(f"Cancelled simulation task: {task_id}")
    
    manager = get_session_manager()
    await manager.shutdown_all()
    
    logger.info(f"Cache stats: {session_cache.get_stats()}")
    
    logger.info("Shutdown complete")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="基于多模态生物反馈的生成式神经美学疗愈系统 - 后端API服务",
    lifespan=lifespan,
    openapi_tags=[
        {
            "name": "Session",
            "description": "疗愈会话管理相关接口"
        },
        {
            "name": "Health",
            "description": "健康检查接口"
        },
        {
            "name": "Metadata",
            "description": "元数据接口"
        }
    ],
)

register_middlewares(app)
register_exception_handlers(app)


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description="""
# 神经美学疗愈系统 API

基于多模态生物反馈的生成式神经美学疗愈系统，通过可穿戴设备实时捕捉用户的生理情绪指标，
利用深度学习模型将这些数据转化为动态变化的视听艺术内容，构建出一个能够实时感知并主动
调节用户情绪的生物反馈闭环。

## 主要功能

- **会话管理**: 创建、获取、结束疗愈会话
- **实时数据**: 通过WebSocket推送生物反馈数据和情绪分析结果
- **情绪分析**: 基于多模态生理信号的情绪识别
- **反馈控制**: 根据情绪状态动态调整艺术生成参数

## 认证流程

1. 调用 `POST /api/v1/sessions` 创建会话，获取 `session_id` 和 `token`
2. 在后续请求中，在 `Authorization` 头中使用 `Bearer {token}` 进行认证
3. WebSocket连接时，将token作为查询参数 `?token={token}` 传入
        """,
        routes=app.routes,
    )
    
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "UUID",
            "description": "会话认证令牌，从创建会话接口获取"
        }
    }
    
    openapi_schema["security"] = [{"BearerAuth": []}]
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


@app.get("/", tags=["Health"])
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "running",
        "description": "基于多模态生物反馈的生成式神经美学疗愈系统",
        "docs_url": "/docs",
        "openapi_url": "/openapi.json"
    }


@app.get("/health", tags=["Health"], response_description="健康检查")
async def health_check():
    manager = get_session_manager()
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": settings.VERSION,
        "active_sessions": manager.get_active_count(),
        "cache_entries": session_cache.get_stats()["size"]
    }


@app.post(
    "/api/v1/sessions", 
    response_model=SessionResponse,
    tags=["Session"],
    summary="创建疗愈会话",
    response_description="返回会话信息和认证令牌"
)
@handle_exceptions()
@rate_limit(requests_per_second=5.0, burst=10)
async def create_session(request: SessionCreateRequest):
    manager = get_session_manager()
    
    logger.info(
        f"Creating session: initial={request.initial_emotion.value}, "
        f"target={request.target_emotion.value}, "
        f"style={request.selected_style.value if request.selected_style else 'default'}"
    )
    
    context = await manager.create_session(
        initial_emotion=request.initial_emotion,
        target_emotion=request.target_emotion,
        selected_style=request.selected_style or ArtStyle.PARTICLES,
        user_id=request.user_id
    )
    
    token = session_auth.create_token(
        session_id=context.session_id,
        user_id=request.user_id,
        ttl_hours=24.0
    )
    
    session_info_map[context.session_id] = SessionInfo(
        context=context,
        token=token
    )
    
    session_cache.set(
        f"session:{context.session_id}",
        {
            "session_id": context.session_id,
            "initial_emotion": request.initial_emotion.value,
            "target_emotion": request.target_emotion.value,
            "created_at": datetime.now().isoformat()
        },
        ttl=3600
    )
    
    logger.info(f"Session created: {context.session_id}")
    
    return SessionResponse(
        session_id=context.session_id,
        token=token.token,
        start_time=context.created_at,
        initial_emotion=request.initial_emotion,
        target_emotion=request.target_emotion,
        selected_style=request.selected_style or ArtStyle.PARTICLES,
        is_active=True
    )


@app.get(
    "/api/v1/sessions/{session_id}",
    tags=["Session"],
    summary="获取会话信息"
)
@rate_limit(requests_per_second=10.0, burst=20)
async def get_session(session_id: str):
    context = get_session_context(session_id)
    
    cache_key = f"session_info:{session_id}"
    cached = session_cache.get(cache_key)
    
    if cached:
        return JSONResponse(content=cached)
    
    loop_state = context.get_loop_state()
    current_params = context.get_current_params()
    therapy_session = context.get_session()
    
    response = {
        "session": {
            "session_id": context.session_id,
            "start_time": context.created_at.isoformat(),
            "initial_emotion": therapy_session.initial_emotion.value if therapy_session else None,
            "target_emotion": therapy_session.target_emotion.value if therapy_session else None,
            "is_active": context.is_active
        },
        "loop_state": {
            "current_emotion": loop_state.current_emotion.value if loop_state else None,
            "progress_to_target": loop_state.progress_to_target if loop_state else 0.0,
            "is_adapting": loop_state.is_adapting if loop_state else False
        },
        "current_params": current_params.model_dump() if current_params else None
    }
    
    session_cache.set(cache_key, response, ttl=1)
    
    return response


@app.get(
    "/api/v1/sessions/{session_id}/emotion",
    tags=["Session"],
    summary="获取当前情绪状态",
    response_model=EmotionStateResponse
)
@rate_limit(requests_per_second=10.0, burst=30)
async def get_current_emotion(session_id: str):
    context = get_session_context(session_id)
    
    loop_state = context.get_loop_state()
    if not loop_state:
        raise SessionNotFoundError(
            message="Loop state not available for this session",
            detail=f"Session ID: {session_id}"
        )
    
    stats = context.get_statistics()
    
    return EmotionStateResponse(
        current_emotion=loop_state.current_emotion,
        stress_level=stats.avg_stress,
        relaxation_index=stats.avg_relaxation,
        arousal=0.0,
        valence=0.0,
        confidence=0.8
    )


@app.get(
    "/api/v1/sessions/{session_id}/art-params",
    tags=["Session"],
    summary="获取艺术生成参数",
    response_model=ArtParamsResponse
)
@rate_limit(requests_per_second=20.0, burst=50)
async def get_art_params(session_id: str):
    context = get_session_context(session_id)
    
    cache_key = f"art_params:{session_id}"
    cached = art_params_cache.get(cache_key)
    
    if cached:
        return ArtParamsResponse(session_id=session_id, params=cached)
    
    params = context.get_current_params()
    if not params:
        raise SessionNotFoundError(
            message="Art params not available for this session",
            detail=f"Session ID: {session_id}"
        )
    
    params_dict = params.model_dump()
    art_params_cache.set(cache_key, params_dict, ttl=1)
    
    return ArtParamsResponse(session_id=session_id, params=params_dict)


@app.post(
    "/api/v1/sessions/{session_id}/adaptation-strength",
    tags=["Session"],
    summary="设置自适应强度"
)
async def set_adaptation_strength(session_id: str, strength: float):
    if strength < 0 or strength > 1:
        raise InvalidParameterError(
            message="Adaptation strength must be between 0 and 1",
            detail=f"Provided value: {strength}"
        )
    
    context = get_session_context(session_id)
    
    loop_state = context.get_loop_state()
    if loop_state:
        loop_state.adaptation_strength = strength
    
    logger.info(f"Set adaptation strength for session {session_id}: {strength}")
    
    return {"session_id": session_id, "adaptation_strength": strength}


@app.post(
    "/api/v1/sessions/{session_id}/toggle-adaptation",
    tags=["Session"],
    summary="切换自适应模式"
)
async def toggle_adaptation(session_id: str):
    context = get_session_context(session_id)
    
    loop_state = context.get_loop_state()
    if not loop_state:
        raise SessionNotFoundError(
            message="Loop state not available",
            detail=f"Session ID: {session_id}"
        )
    
    loop_state.is_adapting = not loop_state.is_adapting
    
    logger.info(
        f"Toggled adaptation for session {session_id}: "
        f"{'enabled' if loop_state.is_adapting else 'disabled'}"
    )
    
    return {"session_id": session_id, "is_adapting": loop_state.is_adapting}


@app.post(
    "/api/v1/sessions/{session_id}/end",
    tags=["Session"],
    summary="结束会话",
    response_model=SessionSummaryResponse
)
async def end_session(session_id: str):
    manager = get_session_manager()
    
    context = manager.get_session(session_id)
    if not context:
        raise SessionNotFoundError(
            message=f"Session {session_id} not found",
            detail=f"Session may have already ended"
        )
    
    if session_id in simulation_tasks:
        task = simulation_tasks[session_id]
        if not task.done():
            task.cancel()
            logger.debug(f"Cancelled simulation task: {session_id}")
        del simulation_tasks[session_id]
    
    if session_id in active_connections:
        try:
            await active_connections[session_id].close()
        except Exception as e:
            logger.warning(f"Error closing WebSocket for {session_id}: {e}")
        del active_connections[session_id]
    
    if session_id in connection_locks:
        del connection_locks[session_id]
    
    session_auth.invalidate_session(session_id)
    
    if session_id in session_info_map:
        del session_info_map[session_id]
    
    session_cache.delete(f"session:{session_id}")
    session_cache.delete(f"session_info:{session_id}")
    art_params_cache.delete(f"art_params:{session_id}")
    
    summary = await manager.end_session(session_id)
    
    if not summary:
        raise SessionNotFoundError(
            message=f"Failed to end session {session_id}",
            detail="Session may have already been ended"
        )
    
    logger.info(f"Session ended: {session_id}")
    
    return SessionSummaryResponse(
        session_id=session_id,
        start_time=summary["start_time"] if isinstance(summary["start_time"], datetime) 
            else datetime.fromisoformat(summary["start_time"]),
        end_time=summary["end_time"] if isinstance(summary.get("end_time"), datetime) 
            else (datetime.fromisoformat(summary["end_time"]) if summary.get("end_time") else None),
        duration_seconds=summary.get("duration_seconds", 0),
        initial_emotion=EmotionState(summary["initial_emotion"]) 
            if isinstance(summary["initial_emotion"], str) else summary["initial_emotion"],
        target_emotion=EmotionState(summary["target_emotion"])
            if isinstance(summary["target_emotion"], str) else summary["target_emotion"],
        final_emotion=EmotionState(summary["final_emotion"])
            if summary.get("final_emotion") else None,
        progress=summary.get("progress", 0.0),
        statistics=summary.get("statistics", {})
    )


@app.get(
    "/api/v1/emotion-states",
    tags=["Metadata"],
    summary="获取可用的情绪状态和艺术风格"
)
async def get_emotion_states():
    return {
        "emotion_states": [
            {"value": state.value, "description": state.name.replace("_", " ").title()}
            for state in EmotionState
        ],
        "art_styles": [
            {"value": style.value, "description": style.name.replace("_", " ").title()}
            for style in ArtStyle
        ]
    }


@app.get(
    "/api/v1/statistics",
    tags=["Metadata"],
    summary="获取系统统计信息"
)
async def get_statistics():
    manager = get_session_manager()
    
    return {
        "timestamp": datetime.now().isoformat(),
        "active_sessions": manager.get_active_count(),
        "max_sessions": manager.MAX_ACTIVE_SESSIONS,
        "cache_stats": {
            "session_cache": session_cache.get_stats(),
            "art_params_cache": art_params_cache.get_stats(),
            "emotion_cache": emotion_cache.get_stats()
        },
        "token_count": session_auth.get_token_count()
    }


async def run_simulation_loop(session_id: str, websocket: WebSocket):
    manager = get_session_manager()
    context = manager.get_session(session_id)
    
    if not context:
        logger.error(f"Simulation loop: session {session_id} not found")
        return
    
    interval = 1.0 / 10
    loop_count = 0
    
    logger.info(f"Starting simulation loop for session: {session_id}")
    
    try:
        while context.is_active:
            loop_count += 1
            
            result = await context.process_next_sample()
            
            if not result:
                await asyncio.sleep(interval)
                continue
            
            bio_data = result["biofeedback"]
            analysis = result["analysis"]
            feedback = result["feedback"]
            art_params = result["art_params"]
            loop_state = result["loop_state"]
            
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
                    "primary_emotion": analysis.primary_emotion.value,
                    "stress_level": analysis.stress_level,
                    "relaxation_index": analysis.relaxation_index,
                    "arousal": analysis.arousal,
                    "valence": analysis.valence,
                    "confidence": analysis.confidence,
                    "anxiety_index": analysis.anxiety_index,
                    "attention_score": analysis.attention_score or 0.5,
                    "meditation_score": analysis.meditation_score or 0.5
                },
                "feedback_loop": {
                    "current_emotion": loop_state.current_emotion.value if loop_state else None,
                    "target_emotion": loop_state.target_emotion.value if loop_state else None,
                    "progress": loop_state.progress_to_target if loop_state else 0.0,
                    "is_adapting": loop_state.is_adapting if loop_state else True,
                    "adaptation_strength": loop_state.adaptation_strength if loop_state else 0.5
                },
                "art_params": art_params.model_dump() if art_params else None
            }
            
            try:
                await websocket.send_json(message)
            except WebSocketDisconnect:
                logger.info(f"WebSocket disconnected during loop: {session_id}")
                break
            except Exception as e:
                logger.error(f"Error sending message to {session_id}: {e}")
                break
            
            await asyncio.sleep(interval)
            
            if loop_count % 600 == 0:
                logger.debug(f"Simulation loop {session_id}: {loop_count} messages sent")
    
    except asyncio.CancelledError:
        logger.info(f"Simulation loop cancelled: {session_id}")
    except Exception as e:
        logger.error(f"Simulation loop error for {session_id}: {e}", exc_info=True)
    finally:
        logger.info(f"Simulation loop ended for session: {session_id}")


async def handle_client_message(
    message: Dict[str, Any], 
    session_id: str, 
    websocket: WebSocket,
    context: SessionContext
):
    message_type = message.get("type")
    
    if message_type == "set_emotion":
        emotion_str = message.get("emotion")
        try:
            emotion = EmotionState(emotion_str)
            context.set_emotion_state(emotion)
            
            response = {
                "type": "emotion_changed",
                "new_emotion": emotion.value,
                "timestamp": datetime.now().isoformat()
            }
            await websocket.send_json(response)
            
            logger.info(f"Client {session_id} set emotion: {emotion.value}")
            
        except ValueError:
            logger.warning(f"Invalid emotion value from {session_id}: {emotion_str}")
    
    elif message_type == "set_adaptation_strength":
        strength = message.get("strength", 0.5)
        if 0 <= strength <= 1:
            loop_state = context.get_loop_state()
            if loop_state:
                loop_state.adaptation_strength = strength
                logger.info(f"Client {session_id} set adaptation strength: {strength}")
    
    elif message_type == "toggle_adaptation":
        loop_state = context.get_loop_state()
        if loop_state:
            loop_state.is_adapting = not loop_state.is_adapting
            logger.info(
                f"Client {session_id} toggled adaptation: "
                f"{'enabled' if loop_state.is_adapting else 'disabled'}"
            )
    
    elif message_type == "set_art_style":
        style_str = message.get("style")
        try:
            style = ArtStyle(style_str)
            current_params = context.get_current_params()
            if current_params:
                current_params.style = style
                logger.info(f"Client {session_id} set art style: {style.value}")
        except ValueError:
            logger.warning(f"Invalid art style from {session_id}: {style_str}")
    
    elif message_type == "request_status":
        loop_state = context.get_loop_state()
        current_params = context.get_current_params()
        stats = context.get_statistics()
        
        status_response = {
            "type": "status_response",
            "timestamp": datetime.now().isoformat(),
            "loop_state": loop_state.model_dump() if loop_state else None,
            "art_params": current_params.model_dump() if current_params else None,
            "statistics": stats.to_dict()
        }
        await websocket.send_json(status_response)
        
        logger.debug(f"Client {session_id} requested status")


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str, token: Optional[str] = None):
    manager = get_session_manager()
    
    if not token:
        token_header = websocket.headers.get("authorization", "")
        if token_header.startswith("Bearer "):
            token = token_header.replace("Bearer ", "").strip()
    
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        logger.warning(f"WebSocket connection rejected: no token provided for session {session_id}")
        return
    
    session_token = session_auth.validate_token(token, session_id)
    
    if not session_token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        logger.warning(f"WebSocket connection rejected: invalid token for session {session_id}")
        return
    
    context = manager.get_session(session_id)
    if not context or not context.is_active:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        logger.warning(f"WebSocket connection rejected: session {session_id} not active")
        return
    
    if session_id in active_connections:
        try:
            await active_connections[session_id].close()
            logger.warning(f"Closed existing WebSocket for session {session_id} (new connection)")
        except:
            pass
    
    await websocket.accept()
    active_connections[session_id] = websocket
    
    if session_id in connection_locks:
        connection_lock = connection_locks[session_id]
    else:
        connection_lock = asyncio.Lock()
        connection_locks[session_id] = connection_lock
    
    logger.info(f"WebSocket connected for session: {session_id}")
    
    try:
        welcome_message = {
            "type": "connection_established",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "authenticated": True
        }
        await websocket.send_json(welcome_message)
        
        async with connection_lock:
            if session_id in simulation_tasks:
                old_task = simulation_tasks[session_id]
                if not old_task.done():
                    old_task.cancel()
                    logger.debug(f"Cancelled old simulation task for {session_id}")
            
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
                await handle_client_message(message, session_id, websocket, context)
                
            except asyncio.TimeoutError:
                if not context.is_active:
                    break
                if simulation_task.done():
                    break
                continue
                
            except WebSocketDisconnect:
                logger.info(f"WebSocket disconnected: {session_id}")
                break
                
            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON from {session_id}")
                continue
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket clean disconnect: {session_id}")
        
    except Exception as e:
        logger.error(f"WebSocket error for {session_id}: {e}", exc_info=True)
        
    finally:
        logger.info(f"Cleaning up WebSocket for session: {session_id}")
        
        async with connection_lock:
            if session_id in simulation_tasks:
                task = simulation_tasks[session_id]
                if not task.done():
                    task.cancel()
                    logger.debug(f"Cancelled simulation task during cleanup: {session_id}")
                del simulation_tasks[session_id]
        
        if session_id in active_connections:
            del active_connections[session_id]
        
        if session_id in connection_locks:
            del connection_locks[session_id]
        
        logger.info(f"WebSocket cleanup complete for session: {session_id}")


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
