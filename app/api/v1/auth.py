from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.db.crud import UserCRUD
from app.core.security import (
    verify_password, 
    create_access_token, 
    create_refresh_token,
    verify_token_type,
    decode_token,
    oauth2_scheme
)
from app.schemas.auth import Token, RefreshRequest, LogoutResponse, LoginRequest
from app.schemas.user import UserResponse, UserCreate

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=Token, summary="Register new user", status_code=201)
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Register a new user account.
    
    - **username**: Unique username
    - **email**: User's email address
    - **password**: User's password (will be hashed)
    - **nombre_completo**: User's full name
    - **rol**: User role (admin, docente, estudiante)
    
    Returns access_token and refresh_token for authenticated sessions.
    """
    from app.core.security import get_password_hash
    
    # Check if username already exists
    existing_user = await UserCRUD.get_by_username(db, user_data.username)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    # Check if email already exists
    existing_email = await UserCRUD.get_by_email(db, user_data.email)
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    user_dict = user_data.model_dump()
    user_dict['password_hash'] = get_password_hash(user_dict.pop('password'))
    user_dict['is_active'] = True
    
    new_user = await UserCRUD.create(db, user_dict)
    
    # Generate tokens
    access_token = create_access_token(
        data={"sub": new_user.username, "user_id": new_user.id, "rol": new_user.rol}
    )
    refresh_token = create_refresh_token(
        data={"sub": new_user.username, "user_id": new_user.id}
    )
    
    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer"
    )


@router.post("/login", response_model=Token, summary="User login")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)
):
    """
    Authenticate user and return JWT tokens.
    
    - **username**: User's username
    - **password**: User's password
    
    Returns access_token and refresh_token for authenticated sessions.
    """
    user = await UserCRUD.get_by_username(db, form_data.username)
    
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is disabled"
        )
    
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id, "rol": user.rol}
    )
    refresh_token = create_refresh_token(
        data={"sub": user.username, "user_id": user.id}
    )
    
    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer"
    )


@router.post("/refresh", response_model=Token, summary="Refresh access token")
async def refresh_token(
    request: RefreshRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Refresh access token using refresh token.
    
    - **refresh_token**: Valid refresh token
    
    Returns new access_token and refresh_token.
    """
    payload = verify_token_type(request.refresh_token, "refresh")
    
    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    user = await UserCRUD.get_by_username(db, username)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or disabled"
        )
    
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id, "rol": user.rol}
    )
    new_refresh_token = create_refresh_token(
        data={"sub": user.username, "user_id": user.id}
    )
    
    return Token(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer"
    )


@router.post("/logout", response_model=LogoutResponse, summary="User logout")
async def logout(token: str = Depends(oauth2_scheme)):
    """
    Logout user (invalidate token on client side).
    
    Note: JWT tokens are stateless. Client should discard the token.
    """
    decode_token(token)
    return LogoutResponse(message="Successfully logged out")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
):
    """Dependency to get current authenticated user."""
    payload = verify_token_type(token, "access")
    username = payload.get("sub")
    
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    
    user = await UserCRUD.get_by_username(db, username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    return user


async def get_current_active_user(current_user = Depends(get_current_user)):
    """Dependency to get current active user."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    return current_user


# Versión opcional de oauth2_scheme que no lanza excepción si no hay token
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="api/v1/auth/login", auto_error=False)


async def get_current_user_optional(
    token: str = Depends(oauth2_scheme_optional),
    db: AsyncSession = Depends(get_db)
):
    """
    Dependency to get current user if authenticated, None otherwise.
    Used for endpoints that support both authenticated and unauthenticated access.
    """
    if not token:
        return None
    
    try:
        payload = verify_token_type(token, "access")
        username = payload.get("sub")
        
        if not username:
            return None
        
        user = await UserCRUD.get_by_username(db, username)
        return user
    except:
        return None


@router.get("/me", response_model=UserResponse, summary="Get current user profile")
async def get_me(current_user = Depends(get_current_active_user)):
    """
    Get current authenticated user profile.
    
    Returns the profile information of the currently authenticated user.
    """
    return current_user


def require_role(allowed_roles: list):
    """Dependency factory for role-based access control."""
    async def role_checker(current_user = Depends(get_current_active_user)):
        if current_user.rol not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operation not permitted for this role"
            )
        return current_user
    return role_checker


# ==================== ADMIN USER MANAGEMENT ====================

from typing import List
from app.schemas.user import UserUpdate

@router.get("/users", response_model=List[UserResponse], summary="Get all users (Admin only)")
async def get_all_users(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user),
    skip: int = 0,
    limit: int = 100
):
    """
    Get all users in the system. Only accessible by administrators.
    
    Returns a list of all registered users with their profile information.
    """
    if current_user.rol != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can access user list"
        )
    
    users = await UserCRUD.get_all(db, skip=skip, limit=limit)
    return users


@router.put("/users/{user_id}/role", response_model=UserResponse, summary="Update user role (Admin only)")
async def update_user_role(
    user_id: int,
    new_role: str,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Update a user's role. Only accessible by administrators.
    
    - **user_id**: ID of the user to update
    - **new_role**: New role (admin, docente, estudiante)
    """
    if current_user.rol != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can update user roles"
        )
    
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot change your own role"
        )
    
    valid_roles = ["admin", "docente", "estudiante"]
    if new_role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {', '.join(valid_roles)}"
        )
    
    user = await UserCRUD.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    updated_user = await UserCRUD.update(db, user_id, rol=new_role)
    await db.commit()
    
    return updated_user


@router.delete("/users/{user_id}", summary="Delete user (Admin only)")
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Delete a user from the system. Only accessible by administrators.
    
    - **user_id**: ID of the user to delete
    
    Cannot delete your own account.
    """
    if current_user.rol != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can delete users"
        )
    
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    user = await UserCRUD.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    deleted = await UserCRUD.delete(db, user_id)
    await db.commit()
    
    if deleted:
        return {"message": f"User {user.username} deleted successfully"}
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete user"
        )
