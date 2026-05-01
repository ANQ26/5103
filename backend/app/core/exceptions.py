import traceback
from typing import Dict, Any, Optional, Callable, Awaitable
from datetime import datetime
from functools import wraps
from dataclasses import dataclass, asdict

from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError, HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import ValidationError

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ErrorResponse:
    error_code: str
    error_message: str
    detail: Optional[str] = None
    timestamp: str = ""
    request_id: Optional[str] = None
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AppBaseError(Exception):
    error_code: str = "APP_ERROR"
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    def __init__(self, message: str, detail: Optional[str] = None):
        self.message = message
        self.detail = detail
        super().__init__(message)


class SessionNotFoundError(AppBaseError):
    error_code = "SESSION_NOT_FOUND"
    status_code = status.HTTP_404_NOT_FOUND


class SessionExpiredError(AppBaseError):
    error_code = "SESSION_EXPIRED"
    status_code = status.HTTP_410_GONE


class AuthenticationError(AppBaseError):
    error_code = "AUTHENTICATION_FAILED"
    status_code = status.HTTP_401_UNAUTHORIZED


class AuthorizationError(AppBaseError):
    error_code = "AUTHORIZATION_FAILED"
    status_code = status.HTTP_403_FORBIDDEN


class RateLimitError(AppBaseError):
    error_code = "RATE_LIMIT_EXCEEDED"
    status_code = status.HTTP_429_TOO_MANY_REQUESTS


class InvalidParameterError(AppBaseError):
    error_code = "INVALID_PARAMETER"
    status_code = status.HTTP_400_BAD_REQUEST


class ServiceUnavailableError(AppBaseError):
    error_code = "SERVICE_UNAVAILABLE"
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE


def create_error_response(
    error_code: str,
    message: str,
    detail: Optional[str] = None,
    request_id: Optional[str] = None
) -> ErrorResponse:
    return ErrorResponse(
        error_code=error_code,
        error_message=message,
        detail=detail,
        request_id=request_id
    )


async def app_exception_handler(request: Request, exc: AppBaseError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    
    error_response = create_error_response(
        error_code=exc.error_code,
        message=exc.message,
        detail=exc.detail,
        request_id=request_id
    )
    
    logger.warning(
        f"Application error: {exc.error_code} - {exc.message}, "
        f"path: {request.url.path}, "
        f"request_id: {request_id}"
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.to_dict()
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    
    error_response = create_error_response(
        error_code=f"HTTP_{exc.status_code}",
        message=exc.detail,
        request_id=request_id
    )
    
    logger.warning(
        f"HTTP error: {exc.status_code} - {exc.detail}, "
        f"path: {request.url.path}"
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.to_dict()
    )


async def starlette_http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return await http_exception_handler(request, HTTPException(status_code=exc.status_code, detail=exc.detail))


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    
    errors = []
    for error in exc.errors():
        field = ".".join(str(loc) for loc in error.get("loc", []))
        errors.append({
            "field": field,
            "type": error.get("type"),
            "message": error.get("msg")
        })
    
    error_response = create_error_response(
        error_code="VALIDATION_ERROR",
        message="Request validation failed",
        detail=str(errors),
        request_id=request_id
    )
    
    logger.warning(
        f"Validation error for path {request.url.path}: {errors}"
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_response.to_dict()
    )


async def pydantic_validation_handler(request: Request, exc: ValidationError) -> JSONResponse:
    return await validation_exception_handler(
        request,
        RequestValidationError(errors=exc.errors())
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    
    error_response = create_error_response(
        error_code="INTERNAL_ERROR",
        message="An unexpected error occurred",
        detail=str(exc),
        request_id=request_id
    )
    
    logger.error(
        f"Unhandled exception: {type(exc).__name__}: {exc}\n"
        f"Traceback: {traceback.format_exc()}"
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.to_dict()
    )


def register_exception_handlers(app):
    app.add_exception_handler(AppBaseError, app_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(StarletteHTTPException, starlette_http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(ValidationError, pydantic_validation_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    
    logger.info("Exception handlers registered")


def handle_exceptions(
    error_map: Optional[Dict[type, type]] = None,
    default_status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
):
    error_map = error_map or {}
    
    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            try:
                return await func(*args, **kwargs)
            except AppBaseError:
                raise
            except Exception as exc:
                for exc_type, target_type in error_map.items():
                    if isinstance(exc, exc_type):
                        if issubclass(target_type, AppBaseError):
                            raise target_type(message=str(exc))
                        else:
                            raise exc
                
                logger.error(
                    f"Unhandled exception in {func.__name__}: "
                    f"{type(exc).__name__}: {exc}\n"
                    f"{traceback.format_exc()}"
                )
                raise AppBaseError(
                    message="Operation failed",
                    detail=str(exc)
                )
        
        return wrapper
    
    return decorator
