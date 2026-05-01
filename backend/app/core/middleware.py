import time
import uuid
import secrets
from typing import Callable, Awaitable, Any, Optional, List
from datetime import datetime

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.logging import get_logger
from app.core.rate_limiter import ip_limiter, rate_limiter
from app.core.security import session_auth
from app.core.exceptions import RateLimitError, AuthenticationError, create_error_response
from app.config import settings

logger = get_logger(__name__)


class RequestIDMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        request_id = secrets.token_hex(8)
        
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode()))
                message["headers"] = headers
            await send(message)
        
        original_scope = dict(scope)
        original_scope["state"] = dict(scope.get("state", {}))
        original_scope["state"]["request_id"] = request_id
        
        await self.app(original_scope, receive, send_wrapper)


class AccessLogMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
        self._health_paths = {"/health", "/", "/docs", "/openapi.json", "/redoc"}
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        start_time = time.perf_counter()
        method = scope.get("method", "UNKNOWN")
        path = scope.get("path", "")
        client = scope.get("client")
        client_ip = client[0] if client else "unknown"
        request_id = scope.get("state", {}).get("request_id", "unknown")
        
        if path not in self._health_paths:
            logger.info(
                f"[{request_id}] Request start: {method} {path} from {client_ip}"
            )
        
        response_status = 500
        response_length = 0
        
        async def send_wrapper(message):
            nonlocal response_status, response_length
            
            if message["type"] == "http.response.start":
                response_status = message.get("status", 500)
            elif message["type"] == "http.response.body":
                response_length += len(message.get("body", b""))
            
            await send(message)
        
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            logger.error(
                f"[{request_id}] Unhandled exception in middleware: {exc}"
            )
            raise
        finally:
            duration_ms = (time.perf_counter() - start_time) * 1000
            
            if path not in self._health_paths:
                log_level = logger.info
                if response_status >= 500:
                    log_level = logger.error
                elif response_status >= 400:
                    log_level = logger.warning
                
                log_level(
                    f"[{request_id}] Request complete: {method} {path} "
                    f"-> {response_status} ({response_length} bytes) "
                    f"in {duration_ms:.2f}ms"
                )


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
        self._skip_paths = {"/health", "/", "/docs", "/openapi.json", "/redoc"}
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        path = scope.get("path", "")
        client = scope.get("client")
        client_ip = client[0] if client else "unknown"
        request_id = scope.get("state", {}).get("request_id", "unknown")
        
        if path in self._skip_paths:
            await self.app(scope, receive, send)
            return
        
        if not ip_limiter.check(client_ip):
            remaining = ip_limiter.get_remaining(client_ip)
            logger.warning(
                f"[{request_id}] IP rate limit exceeded: {client_ip}, "
                f"path: {path}, remaining: {remaining}"
            )
            
            error_response = create_error_response(
                error_code="IP_RATE_LIMIT_EXCEEDED",
                message="Too many requests from this IP. Please try again later.",
                request_id=request_id
            )
            
            response = JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content=error_response.to_dict()
            )
            await response(scope, receive, send)
            return
        
        await self.app(scope, receive, send)


class CORSMiddlewareCustom:
    def __init__(
        self, 
        app: ASGIApp,
        allow_origins: List[str] = ["*"],
        allow_credentials: bool = True,
        allow_methods: List[str] = ["*"],
        allow_headers: List[str] = ["*"]
    ):
        self.app = app
        self.allow_origins = allow_origins
        self.allow_credentials = allow_credentials
        self.allow_methods = allow_methods
        self.allow_headers = allow_headers
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            origin = None
            
            for key, value in headers.items():
                if key.lower() == b"origin":
                    origin = value.decode()
                    break
            
            if scope.get("method") == "OPTIONS":
                response = Response(status_code=200)
                
                if origin:
                    if self.allow_origins == ["*"] or origin in self.allow_origins:
                        response.headers["Access-Control-Allow-Origin"] = origin
                        response.headers["Access-Control-Allow-Credentials"] = str(self.allow_credentials).lower()
                        
                        if self.allow_methods == ["*"]:
                            response.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS,PATCH"
                        else:
                            response.headers["Access-Control-Allow-Methods"] = ",".join(self.allow_methods)
                        
                        if self.allow_headers == ["*"]:
                            response.headers["Access-Control-Allow-Headers"] = "*"
                        else:
                            response.headers["Access-Control-Allow-Headers"] = ",".join(self.allow_headers)
                        
                        response.headers["Access-Control-Max-Age"] = "86400"
                
                await response(scope, receive, send)
                return
            
            if origin:
                async def send_wrapper(message):
                    if message["type"] == "http.response.start":
                        headers_list = list(message.get("headers", []))
                        
                        if self.allow_origins == ["*"] or origin in self.allow_origins:
                            headers_list.append((b"access-control-allow-origin", origin.encode()))
                            headers_list.append((b"access-control-allow-credentials", str(self.allow_credentials).lower().encode()))
                        
                        message["headers"] = headers_list
                    
                    await send(message)
                
                await self.app(scope, receive, send_wrapper)
                return
        
        await self.app(scope, receive, send)


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        security_headers = [
            (b"x-content-type-options", b"nosniff"),
            (b"x-frame-options", b"DENY"),
            (b"x-xss-protection", b"1; mode=block"),
            (b"referrer-policy", b"strict-origin-when-cross-origin"),
        ]
        
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers_list = list(message.get("headers", []))
                headers_list.extend(security_headers)
                message["headers"] = headers_list
            
            await send(message)
        
        await self.app(scope, receive, send_wrapper)


class SessionAuthMiddleware:
    def __init__(self, app: ASGIApp, protected_paths: Optional[List[str]] = None):
        self.app = app
        self._protected_paths = protected_paths or ["/api/v1/sessions/"]
        self._skip_paths = {"/health", "/", "/docs", "/openapi.json", "/redoc", "/api/v1/sessions"}
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        path = scope.get("path", "")
        request_id = scope.get("state", {}).get("request_id", "unknown")
        
        is_protected = any(p in path for p in self._protected_paths)
        is_skip = any(p == path or path.startswith(p) for p in self._skip_paths)
        
        if not is_protected or is_skip:
            await self.app(scope, receive, send)
            return
        
        headers = dict(scope.get("headers", []))
        auth_header = None
        
        for key, value in headers.items():
            if key.lower() == b"authorization":
                auth_header = value.decode()
                break
        
        if not auth_header:
            for key, value in headers.items():
                if key.lower() == b"x-session-token":
                    auth_header = f"Bearer {value.decode()}"
                    break
        
        if not auth_header or not auth_header.startswith("Bearer "):
            logger.warning(
                f"[{request_id}] Missing auth token for protected path: {path}"
            )
            
            error_response = create_error_response(
                error_code="MISSING_AUTH_TOKEN",
                message="Authentication token is required",
                request_id=request_id
            )
            
            response = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content=error_response.to_dict()
            )
            await response(scope, receive, send)
            return
        
        token = auth_header.replace("Bearer ", "").strip()
        
        session_token = session_auth.validate_token(token)
        
        if not session_token:
            logger.warning(
                f"[{request_id}] Invalid or expired token for path: {path}"
            )
            
            error_response = create_error_response(
                error_code="INVALID_TOKEN",
                message="Invalid or expired authentication token",
                request_id=request_id
            )
            
            response = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content=error_response.to_dict()
            )
            await response(scope, receive, send)
            return
        
        scope["state"]["session_token"] = session_token
        scope["state"]["session_id"] = session_token.session_id
        scope["state"]["user_id"] = session_token.user_id
        
        logger.debug(
            f"[{request_id}] Authenticated session: {session_token.session_id}"
        )
        
        await self.app(scope, receive, send)


def register_middlewares(app):
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(RateLimitMiddleware)
    
    app.add_middleware(
        CORSMiddlewareCustom,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    app.add_middleware(SessionAuthMiddleware)
    
    logger.info("All middlewares registered")
