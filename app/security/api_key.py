"""API Key & JWT Authentication"""
import logging
from typing import Optional
from fastapi import Security, HTTPException, status
from fastapi.security.api_key import APIKeyHeader
from app.config import settings

logger = logging.getLogger(__name__)

# Use the header name from settings
api_key_header = APIKeyHeader(name=settings.api_key_header, auto_error=False)

async def get_api_key(api_key: str = Security(api_key_header)):
    """Validate API key or JWT token"""
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API Key missing"
        )
    
    api_key = api_key.strip()
    
    # 1. Check if key is in allowed static list
    if api_key in settings.api_keys:
        return {"type": "api_key", "value": api_key, "tenant_id": "default", "role": "admin"}
    
    # 2. Try JWT decode
    from jose import JWTError, jwt
    from app.security.jwt_auth import SECRET_KEY, ALGORITHM
    
    # Optionally strip Bearer if sent that way
    if api_key.lower().startswith("bearer "):
        api_key = api_key[7:].strip()
        
    try:
        payload = jwt.decode(api_key, SECRET_KEY, algorithms=[ALGORITHM])
        return {
            "type": "jwt",
            "username": payload.get("sub"),
            "tenant_id": payload.get("tenant_id", "default"),
            "role": payload.get("role", "operator")
        }
    except JWTError:
        logger.warning(f"Unauthorized API key / JWT attempt.")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials"
        )

