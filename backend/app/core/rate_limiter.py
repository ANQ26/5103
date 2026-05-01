import time
import asyncio
from functools import wraps
from collections import defaultdict, deque
from typing import Dict, Optional, Callable, Any, Awaitable
from dataclasses import dataclass, field

from app.core.logging import get_logger
from app.config import settings

logger = get_logger(__name__)


@dataclass
class RateLimitConfig:
    requests_per_second: float = 10.0
    burst: int = 20
    window_seconds: float = 1.0


@dataclass
class TokenBucket:
    rate: float
    capacity: int
    tokens: float = field(default=0)
    last_refill: float = field(default_factory=time.time)
    
    def __post_init__(self):
        if self.tokens == 0:
            self.tokens = self.capacity


class RateLimiter:
    _instance = None
    _buckets: Dict[str, TokenBucket] = {}
    _default_config: RateLimitConfig = RateLimitConfig(
        requests_per_second=10.0,
        burst=20,
        window_seconds=1.0
    )
    _endpoint_configs: Dict[str, RateLimitConfig] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def configure_endpoint(
        self,
        endpoint: str,
        requests_per_second: float = 10.0,
        burst: int = 20
    ):
        self._endpoint_configs[endpoint] = RateLimitConfig(
            requests_per_second=requests_per_second,
            burst=burst
        )
        logger.info(f"Rate limit configured for {endpoint}: {requests_per_second}/s, burst={burst}")
    
    def _get_or_create_bucket(
        self,
        key: str,
        config: Optional[RateLimitConfig] = None
    ) -> TokenBucket:
        config = config or self._default_config
        
        if key not in self._buckets:
            self._buckets[key] = TokenBucket(
                rate=config.requests_per_second,
                capacity=config.burst
            )
        
        return self._buckets[key]
    
    def _refill_bucket(self, bucket: TokenBucket):
        now = time.time()
        elapsed = now - bucket.last_refill
        tokens_to_add = elapsed * bucket.rate
        bucket.tokens = min(bucket.capacity, bucket.tokens + tokens_to_add)
        bucket.last_refill = now
    
    def try_acquire(
        self,
        key: str,
        tokens: int = 1,
        endpoint: Optional[str] = None
    ) -> bool:
        config = self._endpoint_configs.get(endpoint) if endpoint else None
        bucket = self._get_or_create_bucket(key, config)
        
        self._refill_bucket(bucket)
        
        if bucket.tokens >= tokens:
            bucket.tokens -= tokens
            return True
        
        return False
    
    def get_wait_time(
        self,
        key: str,
        tokens: int = 1
    ) -> float:
        bucket = self._buckets.get(key)
        if not bucket:
            return 0.0
        
        if bucket.tokens >= tokens:
            return 0.0
        
        tokens_needed = tokens - bucket.tokens
        wait_time = tokens_needed / bucket.rate
        
        return wait_time
    
    async def acquire_or_wait(
        self,
        key: str,
        tokens: int = 1,
        max_wait: float = 5.0,
        endpoint: Optional[str] = None
    ) -> bool:
        config = self._endpoint_configs.get(endpoint) if endpoint else None
        bucket = self._get_or_create_bucket(key, config)
        
        while True:
            self._refill_bucket(bucket)
            
            if bucket.tokens >= tokens:
                bucket.tokens -= tokens
                return True
            
            wait_time = min(self.get_wait_time(key, tokens), max_wait)
            if wait_time <= 0:
                return False
            
            await asyncio.sleep(wait_time * 0.1)
    
    def reset(self, key: str):
        if key in self._buckets:
            del self._buckets[key]
            logger.debug(f"Rate limiter reset for key: {key}")
    
    def get_stats(self, key: str) -> Optional[Dict[str, Any]]:
        bucket = self._buckets.get(key)
        if not bucket:
            return None
        
        return {
            "rate": bucket.rate,
            "capacity": bucket.capacity,
            "available_tokens": bucket.tokens,
            "last_refill": bucket.last_refill,
        }


def rate_limit(
    requests_per_second: float = 10.0,
    burst: int = 20,
    key_func: Optional[Callable[..., str]] = None,
    block: bool = False
):
    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            limiter = RateLimiter()
            
            if key_func:
                key = key_func(*args, **kwargs)
            else:
                key = f"{func.__module__}.{func.__name__}"
            
            if block:
                acquired = await limiter.acquire_or_wait(key, endpoint=func.__name__)
                if not acquired:
                    logger.warning(f"Rate limit timeout for: {func.__name__}")
                    raise RateLimitExceededError(
                        "Rate limit exceeded, please try again later"
                    )
            else:
                if not limiter.try_acquire(key, endpoint=func.__name__):
                    stats = limiter.get_stats(key)
                    logger.warning(f"Rate limit exceeded for: {func.__name__}, stats: {stats}")
                    raise RateLimitExceededError(
                        "Rate limit exceeded, please try again later"
                    )
            
            return await func(*args, **kwargs)
        
        return wrapper
    
    return decorator


class RateLimitExceededError(Exception):
    def __init__(self, message: str = "Rate limit exceeded"):
        self.message = message
        super().__init__(self.message)


class IPSlidingWindowLimiter:
    def __init__(self, max_requests: int = 100, window_seconds: float = 60.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: Dict[str, deque] = defaultdict(deque)
    
    def check(self, client_ip: str) -> bool:
        now = time.time()
        requests = self._requests[client_ip]
        
        while requests and requests[0] < now - self.window_seconds:
            requests.popleft()
        
        if len(requests) >= self.max_requests:
            return False
        
        requests.append(now)
        return True
    
    def get_remaining(self, client_ip: str) -> int:
        now = time.time()
        requests = self._requests.get(client_ip, deque())
        
        while requests and requests[0] < now - self.window_seconds:
            requests.popleft()
        
        return max(0, self.max_requests - len(requests))


rate_limiter = RateLimiter()
ip_limiter = IPSlidingWindowLimiter()
