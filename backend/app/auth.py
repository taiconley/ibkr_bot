"""
Authentication module for the IBKR Trading Platform.

This module provides JWT-based authentication, user management,
and security utilities.
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from passlib.context import CryptContext
from jose import JWTError, jwt
import secrets
import logging

from app.config import settings

logger = logging.getLogger(__name__)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security scheme
security = HTTPBearer()


class AuthManager:
    """Authentication and user management."""
    
    def __init__(self):
        self.secret_key = settings.SECRET_KEY
        self.algorithm = "HS256"
        self.access_token_expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        self.refresh_token_expire_days = settings.REFRESH_TOKEN_EXPIRE_DAYS
        
        # In-memory user store for development (replace with database in production)
        self._users: Dict[str, Dict[str, Any]] = {
            "admin": {
                "user_id": 1,
                "username": "admin",
                "email": "admin@example.com",
                "hashed_password": self.get_password_hash("admin123"),
                "is_active": True,
                "is_admin": True,
                "permissions": ["read", "write", "admin"],
                "created_at": datetime.utcnow(),
                "last_login": None
            },
            "trader": {
                "user_id": 2,
                "username": "trader",
                "email": "trader@example.com",
                "hashed_password": self.get_password_hash("trader123"),
                "is_active": True,
                "is_admin": False,
                "permissions": ["read", "write"],
                "created_at": datetime.utcnow(),
                "last_login": None
            }
        }
        
        # Active sessions store (replace with Redis in production)
        self._active_sessions: Dict[str, Dict[str, Any]] = {}
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)
    
    def get_password_hash(self, password: str) -> str:
        """Generate password hash."""
        return pwd_context.hash(password)
    
    def authenticate_user(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Authenticate user with username and password.
        
        Args:
            username: Username
            password: Plain text password
            
        Returns:
            User data if authentication successful, None otherwise
        """
        user = self._users.get(username)
        if not user:
            return None
        
        if not self.verify_password(password, user["hashed_password"]):
            return None
        
        if not user["is_active"]:
            return None
        
        # Update last login
        user["last_login"] = datetime.utcnow()
        
        return user
    
    def create_access_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """
        Create JWT access token.
        
        Args:
            data: Data to encode in token
            expires_delta: Token expiration time
            
        Returns:
            JWT token string
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        
        to_encode.update({"exp": expire, "type": "access"})
        
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def create_refresh_token(self, data: Dict[str, Any]) -> str:
        """
        Create JWT refresh token.
        
        Args:
            data: Data to encode in token
            
        Returns:
            JWT refresh token string
        """
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=self.refresh_token_expire_days)
        
        to_encode.update({"exp": expire, "type": "refresh", "jti": secrets.token_urlsafe(32)})
        
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        
        # Store refresh token
        jti = to_encode["jti"]
        self._active_sessions[jti] = {
            "user_id": data.get("user_id"),
            "username": data.get("username"),
            "created_at": datetime.utcnow(),
            "expires_at": expire
        }
        
        return encoded_jwt
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Verify and decode JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            Token payload if valid, None otherwise
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            
            # Check token type
            token_type = payload.get("type")
            if not token_type:
                return None
            
            # Check expiration
            exp = payload.get("exp")
            if exp and datetime.fromtimestamp(exp) < datetime.utcnow():
                return None
            
            # For refresh tokens, check if session is still active
            if token_type == "refresh":
                jti = payload.get("jti")
                if not jti or jti not in self._active_sessions:
                    return None
            
            return payload
            
        except JWTError as e:
            logger.warning(f"JWT verification failed: {e}")
            return None
    
    def revoke_refresh_token(self, token: str) -> bool:
        """
        Revoke a refresh token.
        
        Args:
            token: JWT refresh token
            
        Returns:
            True if revoked successfully
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            jti = payload.get("jti")
            
            if jti and jti in self._active_sessions:
                del self._active_sessions[jti]
                return True
            
        except JWTError:
            pass
        
        return False
    
    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        return self._users.get(username)
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        for user in self._users.values():
            if user["user_id"] == user_id:
                return user
        return None
    
    def create_user(self, username: str, email: str, password: str, is_admin: bool = False) -> Dict[str, Any]:
        """
        Create a new user.
        
        Args:
            username: Username
            email: Email address
            password: Plain text password
            is_admin: Whether user is admin
            
        Returns:
            Created user data
            
        Raises:
            ValueError: If username already exists
        """
        if username in self._users:
            raise ValueError("Username already exists")
        
        user_id = max([u["user_id"] for u in self._users.values()]) + 1 if self._users else 1
        
        permissions = ["read", "write"]
        if is_admin:
            permissions.append("admin")
        
        user = {
            "user_id": user_id,
            "username": username,
            "email": email,
            "hashed_password": self.get_password_hash(password),
            "is_active": True,
            "is_admin": is_admin,
            "permissions": permissions,
            "created_at": datetime.utcnow(),
            "last_login": None
        }
        
        self._users[username] = user
        return user
    
    def update_user(self, username: str, **updates) -> Optional[Dict[str, Any]]:
        """
        Update user data.
        
        Args:
            username: Username
            **updates: Fields to update
            
        Returns:
            Updated user data
        """
        user = self._users.get(username)
        if not user:
            return None
        
        # Hash password if provided
        if "password" in updates:
            updates["hashed_password"] = self.get_password_hash(updates.pop("password"))
        
        user.update(updates)
        return user
    
    def delete_user(self, username: str) -> bool:
        """
        Delete user.
        
        Args:
            username: Username
            
        Returns:
            True if deleted successfully
        """
        if username in self._users:
            del self._users[username]
            return True
        return False
    
    def list_users(self) -> list:
        """List all users (without passwords)."""
        users = []
        for user in self._users.values():
            user_copy = user.copy()
            user_copy.pop("hashed_password", None)
            users.append(user_copy)
        return users
    
    def cleanup_expired_sessions(self):
        """Clean up expired refresh token sessions."""
        now = datetime.utcnow()
        expired_sessions = [
            jti for jti, session in self._active_sessions.items()
            if session["expires_at"] < now
        ]
        
        for jti in expired_sessions:
            del self._active_sessions[jti]
        
        if expired_sessions:
            logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")


# Global auth manager instance
auth_manager = AuthManager()


async def get_current_user_from_token(credentials: HTTPAuthorizationCredentials = security) -> Dict[str, Any]:
    """
    Get current user from JWT token.
    
    Args:
        credentials: HTTP authorization credentials
        
    Returns:
        User data
        
    Raises:
        HTTPException: If token is invalid or user not found
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verify token
    payload = auth_manager.verify_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check token type
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user = auth_manager.get_user_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user


async def get_optional_user_from_token(credentials: Optional[HTTPAuthorizationCredentials] = security) -> Optional[Dict[str, Any]]:
    """
    Get current user from JWT token (optional).
    
    Args:
        credentials: HTTP authorization credentials
        
    Returns:
        User data or None
    """
    if not credentials:
        return None
    
    try:
        return await get_current_user_from_token(credentials)
    except HTTPException:
        return None


def require_permissions(*required_permissions: str):
    """
    Dependency factory for permission checking.
    
    Args:
        required_permissions: Required permissions
        
    Returns:
        Dependency function
    """
    async def check_permissions(user: Dict[str, Any] = Depends(get_current_user_from_token)):
        user_permissions = user.get("permissions", [])
        
        for permission in required_permissions:
            if permission not in user_permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Permission '{permission}' required"
                )
        
        return user
    
    return check_permissions


# Common permission dependencies
require_read = require_permissions("read")
require_write = require_permissions("write")
require_admin = require_permissions("admin")
