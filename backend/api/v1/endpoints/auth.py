"""
Authentication API endpoints for the IBKR Trading Platform.

This module provides endpoints for user authentication, registration,
and token management.
"""

from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
import logging

from app.auth import auth_manager, get_current_user_from_token, get_optional_user_from_token, security
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


# Request/Response models
class LoginRequest(BaseModel):
    """Login request model."""
    username: str
    password: str


class LoginResponse(BaseModel):
    """Login response model."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: dict


class RefreshTokenRequest(BaseModel):
    """Refresh token request model."""
    refresh_token: str


class RefreshTokenResponse(BaseModel):
    """Refresh token response model."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class RegisterRequest(BaseModel):
    """User registration request model."""
    username: str
    email: EmailStr
    password: str
    is_admin: Optional[bool] = False


class UserResponse(BaseModel):
    """User response model."""
    user_id: int
    username: str
    email: str
    is_active: bool
    is_admin: bool
    permissions: list
    created_at: str
    last_login: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    """Change password request model."""
    current_password: str
    new_password: str


class UpdateUserRequest(BaseModel):
    """Update user request model."""
    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None


@router.post("/login", response_model=LoginResponse, tags=["authentication"])
async def login(login_data: LoginRequest):
    """
    Authenticate user and return JWT tokens.
    
    Args:
        login_data: Login credentials
        
    Returns:
        LoginResponse: Access token, refresh token, and user data
        
    Raises:
        HTTPException: If authentication fails
    """
    # Authenticate user
    user = auth_manager.authenticate_user(login_data.username, login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create tokens
    token_data = {
        "user_id": user["user_id"],
        "username": user["username"],
        "permissions": user["permissions"]
    }
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth_manager.create_access_token(
        data=token_data,
        expires_delta=access_token_expires
    )
    
    refresh_token = auth_manager.create_refresh_token(data=token_data)
    
    # Prepare user data for response (without sensitive fields)
    user_data = user.copy()
    user_data.pop("hashed_password", None)
    user_data["created_at"] = user_data["created_at"].isoformat()
    if user_data.get("last_login"):
        user_data["last_login"] = user_data["last_login"].isoformat()
    
    logger.info(f"User {user['username']} logged in successfully")
    
    return LoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_data
    )


@router.post("/refresh", response_model=RefreshTokenResponse, tags=["authentication"])
async def refresh_token(refresh_data: RefreshTokenRequest):
    """
    Refresh access token using refresh token.
    
    Args:
        refresh_data: Refresh token data
        
    Returns:
        RefreshTokenResponse: New access token
        
    Raises:
        HTTPException: If refresh token is invalid
    """
    # Verify refresh token
    payload = auth_manager.verify_token(refresh_data.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user
    user_id = payload.get("user_id")
    user = auth_manager.get_user_by_id(user_id)
    if not user or not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create new access token
    token_data = {
        "user_id": user["user_id"],
        "username": user["username"],
        "permissions": user["permissions"]
    }
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth_manager.create_access_token(
        data=token_data,
        expires_delta=access_token_expires
    )
    
    logger.info(f"Access token refreshed for user {user['username']}")
    
    return RefreshTokenResponse(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.post("/logout", tags=["authentication"])
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    user: dict = Depends(get_current_user_from_token)
):
    """
    Logout user and revoke tokens.
    
    Args:
        credentials: HTTP authorization credentials
        user: Current user
        
    Returns:
        Success message
    """
    # For now, just log the logout (in production, add token to blacklist)
    logger.info(f"User {user['username']} logged out")
    
    return {"message": "Successfully logged out"}


@router.post("/register", response_model=UserResponse, tags=["user-management"])
async def register(
    register_data: RegisterRequest,
    current_user: dict = Depends(get_current_user_from_token)
):
    """
    Register a new user (admin only).
    
    Args:
        register_data: Registration data
        current_user: Current authenticated user
        
    Returns:
        UserResponse: Created user data
        
    Raises:
        HTTPException: If user creation fails or insufficient permissions
    """
    # Check admin permissions
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permissions required"
        )
    
    try:
        # Create user
        user = auth_manager.create_user(
            username=register_data.username,
            email=register_data.email,
            password=register_data.password,
            is_admin=register_data.is_admin
        )
        
        # Prepare response
        user_data = user.copy()
        user_data.pop("hashed_password", None)
        user_data["created_at"] = user_data["created_at"].isoformat()
        if user_data.get("last_login"):
            user_data["last_login"] = user_data["last_login"].isoformat()
        
        logger.info(f"New user {user['username']} registered by {current_user['username']}")
        
        return UserResponse(**user_data)
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/me", response_model=UserResponse, tags=["user-management"])
async def get_current_user(user: dict = Depends(get_current_user_from_token)):
    """
    Get current user information.
    
    Args:
        user: Current authenticated user
        
    Returns:
        UserResponse: Current user data
    """
    user_data = user.copy()
    user_data.pop("hashed_password", None)
    user_data["created_at"] = user_data["created_at"].isoformat()
    if user_data.get("last_login"):
        user_data["last_login"] = user_data["last_login"].isoformat()
    
    return UserResponse(**user_data)


@router.put("/me/password", tags=["user-management"])
async def change_password(
    password_data: ChangePasswordRequest,
    user: dict = Depends(get_current_user_from_token)
):
    """
    Change user password.
    
    Args:
        password_data: Password change data
        user: Current authenticated user
        
    Returns:
        Success message
        
    Raises:
        HTTPException: If current password is incorrect
    """
    # Verify current password
    if not auth_manager.verify_password(password_data.current_password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    
    # Update password
    auth_manager.update_user(user["username"], password=password_data.new_password)
    
    logger.info(f"Password changed for user {user['username']}")
    
    return {"message": "Password changed successfully"}


@router.get("/users", response_model=list[UserResponse], tags=["user-management"])
async def list_users(current_user: dict = Depends(get_current_user_from_token)):
    """
    List all users (admin only).
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        List of users
        
    Raises:
        HTTPException: If insufficient permissions
    """
    # Check admin permissions
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permissions required"
        )
    
    users = auth_manager.list_users()
    
    # Format dates
    for user in users:
        user["created_at"] = user["created_at"].isoformat()
        if user.get("last_login"):
            user["last_login"] = user["last_login"].isoformat()
    
    return [UserResponse(**user) for user in users]


@router.get("/users/{username}", response_model=UserResponse, tags=["user-management"])
async def get_user(
    username: str,
    current_user: dict = Depends(get_current_user_from_token)
):
    """
    Get user by username (admin only or own user).
    
    Args:
        username: Username to get
        current_user: Current authenticated user
        
    Returns:
        UserResponse: User data
        
    Raises:
        HTTPException: If user not found or insufficient permissions
    """
    # Check permissions (admin or own user)
    if not current_user.get("is_admin") and current_user["username"] != username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied"
        )
    
    user = auth_manager.get_user_by_username(username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user_data = user.copy()
    user_data.pop("hashed_password", None)
    user_data["created_at"] = user_data["created_at"].isoformat()
    if user_data.get("last_login"):
        user_data["last_login"] = user_data["last_login"].isoformat()
    
    return UserResponse(**user_data)


@router.put("/users/{username}", response_model=UserResponse, tags=["user-management"])
async def update_user(
    username: str,
    update_data: UpdateUserRequest,
    current_user: dict = Depends(get_current_user_from_token)
):
    """
    Update user (admin only).
    
    Args:
        username: Username to update
        update_data: Update data
        current_user: Current authenticated user
        
    Returns:
        UserResponse: Updated user data
        
    Raises:
        HTTPException: If user not found or insufficient permissions
    """
    # Check admin permissions
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permissions required"
        )
    
    # Update user
    updates = update_data.dict(exclude_unset=True)
    user = auth_manager.update_user(username, **updates)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user_data = user.copy()
    user_data.pop("hashed_password", None)
    user_data["created_at"] = user_data["created_at"].isoformat()
    if user_data.get("last_login"):
        user_data["last_login"] = user_data["last_login"].isoformat()
    
    logger.info(f"User {username} updated by {current_user['username']}")
    
    return UserResponse(**user_data)


@router.delete("/users/{username}", tags=["user-management"])
async def delete_user(
    username: str,
    current_user: dict = Depends(get_current_user_from_token)
):
    """
    Delete user (admin only).
    
    Args:
        username: Username to delete
        current_user: Current authenticated user
        
    Returns:
        Success message
        
    Raises:
        HTTPException: If user not found or insufficient permissions
    """
    # Check admin permissions
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permissions required"
        )
    
    # Prevent self-deletion
    if username == current_user["username"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    if not auth_manager.delete_user(username):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    logger.info(f"User {username} deleted by {current_user['username']}")
    
    return {"message": f"User {username} deleted successfully"}


@router.get("/sessions", tags=["authentication"])
async def get_active_sessions(current_user: dict = Depends(get_current_user_from_token)):
    """
    Get active sessions for current user.
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        List of active sessions
    """
    # Filter sessions for current user
    user_sessions = []
    for jti, session in auth_manager._active_sessions.items():
        if session["user_id"] == current_user["user_id"]:
            session_data = session.copy()
            session_data["jti"] = jti
            session_data["created_at"] = session_data["created_at"].isoformat()
            session_data["expires_at"] = session_data["expires_at"].isoformat()
            user_sessions.append(session_data)
    
    return {"sessions": user_sessions}


@router.delete("/sessions/{jti}", tags=["authentication"])
async def revoke_session(
    jti: str,
    current_user: dict = Depends(get_current_user_from_token)
):
    """
    Revoke a specific session.
    
    Args:
        jti: Session ID (JWT ID)
        current_user: Current authenticated user
        
    Returns:
        Success message
        
    Raises:
        HTTPException: If session not found or not owned by user
    """
    session = auth_manager._active_sessions.get(jti)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Check ownership
    if session["user_id"] != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied"
        )
    
    # Revoke session
    del auth_manager._active_sessions[jti]
    
    logger.info(f"Session {jti} revoked by user {current_user['username']}")
    
    return {"message": "Session revoked successfully"}
