import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dataclasses import dataclass, field
from collections import OrderedDict

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SessionToken:
    session_id: str
    token: str
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: datetime = None
    user_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    
    def __post_init__(self):
        if self.expires_at is None:
            self.expires_at = self.created_at + timedelta(hours=24)
    
    def is_valid(self) -> bool:
        return datetime.now() < self.expires_at
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "token": self.token,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "user_id": self.user_id,
            "metadata": self.metadata,
        }


class SessionAuth:
    _instance = None
    _tokens: OrderedDict = OrderedDict()
    _max_tokens: int = 10000
    
    TOKEN_LENGTH = 32
    SESSION_ID_LENGTH = 36
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        self._cleanup_lock = False
    
    @staticmethod
    def generate_token() -> str:
        return secrets.token_hex(SessionAuth.TOKEN_LENGTH // 2)
    
    @staticmethod
    def generate_session_id() -> str:
        return secrets.token_hex(SessionAuth.SESSION_ID_LENGTH // 2)
    
    @staticmethod
    def hash_token(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()
    
    def create_token(
        self,
        session_id: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        ttl_hours: float = 24.0
    ) -> SessionToken:
        token = self.generate_token()
        
        session_token = SessionToken(
            session_id=session_id,
            token=token,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata=metadata or {},
            created_at=datetime.now(),
            expires_at=datetime.now() + timedelta(hours=ttl_hours)
        )
        
        token_hash = self.hash_token(token)
        self._tokens[token_hash] = session_token
        
        self._cleanup_old_tokens()
        
        logger.info(
            f"Token created for session: {session_id}, "
            f"user: {user_id or 'anonymous'}, "
            f"ttl: {ttl_hours}h"
        )
        
        return session_token
    
    def validate_token(self, token: str, session_id: Optional[str] = None) -> Optional[SessionToken]:
        if not token:
            return None
        
        token_hash = self.hash_token(token)
        stored_token = self._tokens.get(token_hash)
        
        if not stored_token:
            logger.warning(f"Invalid token provided")
            return None
        
        if not stored_token.is_valid():
            logger.warning(f"Expired token for session: {stored_token.session_id}")
            del self._tokens[token_hash]
            return None
        
        if session_id and stored_token.session_id != session_id:
            logger.warning(
                f"Token session mismatch: expected {session_id}, "
                f"got {stored_token.session_id}"
            )
            return None
        
        return stored_token
    
    def invalidate_token(self, token: str) -> bool:
        token_hash = self.hash_token(token)
        if token_hash in self._tokens:
            session_id = self._tokens[token_hash].session_id
            del self._tokens[token_hash]
            logger.info(f"Token invalidated for session: {session_id}")
            return True
        return False
    
    def invalidate_session(self, session_id: str) -> int:
        tokens_to_remove = [
            h for h, t in self._tokens.items() 
            if t.session_id == session_id
        ]
        
        for h in tokens_to_remove:
            del self._tokens[h]
        
        count = len(tokens_to_remove)
        if count > 0:
            logger.info(f"Invalidated {count} tokens for session: {session_id}")
        
        return count
    
    def _cleanup_old_tokens(self):
        if len(self._tokens) > self._max_tokens * 0.8:
            current_time = datetime.now()
            expired_tokens = [
                h for h, t in self._tokens.items() 
                if t.expires_at < current_time
            ]
            
            for h in expired_tokens:
                del self._tokens[h]
            
            if expired_tokens:
                logger.info(f"Cleaned up {len(expired_tokens)} expired tokens")
            
            while len(self._tokens) > self._max_tokens * 0.9:
                oldest_key = next(iter(self._tokens))
                del self._tokens[oldest_key]
    
    def get_token_count(self) -> int:
        return len(self._tokens)
    
    def clear_all(self) -> int:
        count = len(self._tokens)
        self._tokens.clear()
        logger.warning(f"Cleared all {count} tokens - this should only be done for testing")
        return count


session_auth = SessionAuth()
