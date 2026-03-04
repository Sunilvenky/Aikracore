import os

main_code = """
from fastapi import FastAPI, Body
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging
from app.config import settings
from app.core.orchestrator import AgentOrchestrator

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AikraCore Runtime", version="1.0.0")

# Initialize Orchestrator once on startup
orchestrator = AgentOrchestrator()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"status": "AikraCore is online"}

@app.post("/chat")
async def chat(
    user_id: str = Body(..., embed=True),
    message: str = Body(..., embed=True),
    channel: str = Body("whatsapp", embed=True)
):
    \"\"\"The main entry point for user messages\"\"\"
    logger.info(f"Message from {user_id}: {message}")
    response = await orchestrator.process(message, user_id, channel)
    return response

if __name__ == "__main__":
    # We use app.main:app to allow for hot-reloading
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
"""

with open('app/main.py', 'w') as f:
    f.write(main_code.strip())

print("Successfully updated app/main.py!")