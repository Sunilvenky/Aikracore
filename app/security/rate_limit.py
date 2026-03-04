"""Rate Limiting Middleware"""
import time
import logging
from collections import defaultdict
from fastapi import Request, HTTPException, status

logger = logging.getLogger(__name__)

# Simple in-memory storage for rate limits: {user_id: [timestamps]}
# In production, use Redis for persistence and scalability
rate_limit_store = defaultdict(list)

def rate_limit(requests_per_minute: int = 60):
    async def middleware(request: Request):
        # Identify user (could be by IP or user_id in body)
        # For this demo, we'll use IP as a fallback if body is not parsed yet
        client_ip = request.client.host
        
        # Current time
        now = time.time()
        
        # Clean up old timestamps (older than 1 minute)
        rate_limit_store[client_ip] = [t for t in rate_limit_store[client_ip] if now - t < 60]
        
        if len(rate_limit_store[client_ip]) >= requests_per_minute:
            logger.warning(f"Rate limit exceeded for {client_ip}")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later."
            )
        
        # Add current timestamp
        rate_limit_store[client_ip].append(now)
        
    return middleware
