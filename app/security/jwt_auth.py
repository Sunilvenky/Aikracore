"""JWT Authentication & Multi-Tenancy Module"""
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict
from fastapi import Request, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)

# Security config
SECRET_KEY = settings.openrouter_api_key or "fallback_secret_for_dev_only"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Mock user database - in a real app this would be in PostgreSQL/Supabase
MOCK_USERS = {
    "admin": {
        "password_hash": pwd_context.hash("admin123"),
        "tenant_id": "tenant_1",
        "role": "admin"
    },
    "operator": {
        "password_hash": pwd_context.hash("operator123"),
        "tenant_id": "tenant_2",
        "role": "operator"
    }
}

class Token(BaseModel):
    access_token: str
    token_type: str
    tenant_id: str
    role: str

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Security(security)):
    """Dependency to validate JWT and return user context"""
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        tenant_id: str = payload.get("tenant_id")
        role: str = payload.get("role")
        if username is None or tenant_id is None:
            raise credentials_exception
        
        return {
            "username": username,
            "tenant_id": tenant_id,
            "role": role
        }
    except JWTError:
        raise credentials_exception

async def require_admin(current_user: dict = Depends(get_current_user)):
    """Dependency for admin-only routes"""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return current_user
