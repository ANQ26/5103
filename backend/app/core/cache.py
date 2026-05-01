import time
import asyncio
from functools import wraps
from typing import Any, Optional, Dict, Callable, Awaitable, TypeVar, Generic
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar('T')


@dataclass
class CacheEntry(Generic[T]):
    value: T
    expires_at: float
    created_at: float = field(default_factory=time.time)
    access_count: int = 0
    
    def is_expired(self) -> bool:
        return time.time() > self.expires_at
    
    def remaining_ttl(self) -> float:
        return max(0.0, self.expires_at - time.time())


class SimpleCache(Generic[T]):
    _instances: Dict[str, 'SimpleCache'] = {}
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 60):
        self._cache: OrderedDict[str, CacheEntry[T]] = OrderedDict()
        self._max_size = max_size
        self._default_ttl = default_ttl
        self._hits = 0
        self._misses = 0
    
    @classmethod
    def get_instance(cls, name: str = "default") -> 'SimpleCache':
        if name not in cls._instances:
            cls._instances[name] = cls()
            logger.info(f"Created cache instance: {name}")
        return cls._instances[name]
    
    def get(self, key: str) -> Optional[T]:
        if key not in self._cache:
            self._misses += 1
            return None
        
        entry = self._cache[key]
        
        if entry.is_expired():
            del self._cache[key]
            self._misses += 1
            logger.debug(f"Cache expired for key: {key}")
            return None
        
        entry.access_count += 1
        self._cache.move_to_end(key)
        self._hits += 1
        
        return entry.value
    
    def set(
        self,
        key: str,
        value: T,
        ttl: Optional[int] = None
    ) -> None:
        ttl_seconds = ttl if ttl is not None else self._default_ttl
        expires_at = time.time() + ttl_seconds
        
        if key in self._cache:
            del self._cache[key]
        elif len(self._cache) >= self._max_size:
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]
            logger.debug(f"Evicted oldest cache entry due to size limit")
        
        self._cache[key] = CacheEntry(
            value=value,
            expires_at=expires_at
        )
        
        logger.debug(f"Cached key: {key}, TTL: {ttl_seconds}s")
    
    def delete(self, key: str) -> bool:
        if key in self._cache:
            del self._cache[key]
            logger.debug(f"Deleted cache key: {key}")
            return True
        return False
    
    def clear(self, pattern: Optional[str] = None) -> int:
        if pattern is None:
            count = len(self._cache)
            self._cache.clear()
            logger.info(f"Cleared entire cache ({count} entries)")
            return count
        
        keys_to_delete = [k for k in self._cache if pattern in k]
        for k in keys_to_delete:
            del self._cache[k]
        
        logger.info(f"Cleared {len(keys_to_delete)} cache entries matching: {pattern}")
        return len(keys_to_delete)
    
    def get_or_set(
        self,
        key: str,
        default_factory: Callable[[], T],
        ttl: Optional[int] = None
    ) -> T:
        value = self.get(key)
        if value is not None:
            return value
        
        value = default_factory()
        self.set(key, value, ttl)
        return value
    
    async def get_or_set_async(
        self,
        key: str,
        default_factory: Callable[[], Awaitable[T]],
        ttl: Optional[int] = None
    ) -> T:
        value = self.get(key)
        if value is not None:
            return value
        
        value = await default_factory()
        self.set(key, value, ttl)
        return value
    
    def get_stats(self) -> Dict[str, Any]:
        total = self._hits + self._misses
        hit_rate = self._hits / total if total > 0 else 0.0
        
        active_entries = sum(1 for e in self._cache.values() if not e.is_expired())
        expired_entries = len(self._cache) - active_entries
        
        return {
            "size": len(self._cache),
            "max_size": self._max_size,
            "active_entries": active_entries,
            "expired_entries": expired_entries,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": hit_rate,
            "default_ttl": self._default_ttl,
        }
    
    def keys(self) -> list:
        return list(self._cache.keys())
    
    def __contains__(self, key: str) -> bool:
        if key not in self._cache:
            return False
        return not self._cache[key].is_expired()
    
    def __len__(self) -> int:
        return len(self._cache)


def cache_decorator(
    ttl: int = 60,
    key_prefix: str = "",
    cache_instance: Optional[SimpleCache] = None
):
    cache = cache_instance or SimpleCache.get_instance("default")
    
    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            key_parts = [key_prefix, func.__module__, func.__name__]
            key_parts.extend(str(a) for a in args)
            key_parts.extend(f"{k}:{v}" for k, v in sorted(kwargs.items()))
            cache_key = ":".join(key_parts)
            
            cached_value = cache.get(cache_key)
            if cached_value is not None:
                logger.debug(f"Cache hit for: {func.__name__}")
                return cached_value
            
            result = await func(*args, **kwargs)
            cache.set(cache_key, result, ttl)
            
            logger.debug(f"Cache miss, computed: {func.__name__}")
            return result
        
        return wrapper
    
    return decorator


class MultiLevelCache:
    def __init__(self):
        self._l1_cache = SimpleCache(max_size=1000, default_ttl=10)
        self._l2_cache = SimpleCache(max_size=5000, default_ttl=60)
    
    def get(self, key: str) -> Optional[Any]:
        value = self._l1_cache.get(key)
        if value is not None:
            return value
        
        value = self._l2_cache.get(key)
        if value is not None:
            self._l1_cache.set(key, value)
            return value
        
        return None
    
    def set(self, key: str, value: Any, ttl: int = 60):
        self._l1_cache.set(key, value, min(ttl, 10))
        self._l2_cache.set(key, value, ttl)
    
    def delete(self, key: str):
        self._l1_cache.delete(key)
        self._l2_cache.delete(key)
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "l1": self._l1_cache.get_stats(),
            "l2": self._l2_cache.get_stats()
        }


session_cache = SimpleCache.get_instance("sessions")
art_params_cache = SimpleCache.get_instance("art_params")
emotion_cache = SimpleCache.get_instance("emotion")
multi_cache = MultiLevelCache()
