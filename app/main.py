"""AikraCore Enterprise API"""
import asyncio
import json
import logging
import os
from typing import Optional, Dict, Any, List

import uvicorn
from fastapi import FastAPI, Request, HTTPException, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import settings
from app.core.orchestrator import AgentOrchestrator
from app.core.event_bus import event_bus
from app.core.llm_cache import llm_cache
from app.security.api_key import get_api_key
from app.security.rate_limit import rate_limit
from fastapi.responses import StreamingResponse

# ─── Logging ─────────────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(settings.log_file), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# ─── App ──────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Enterprise AI Agent Orchestration Runtime"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# ─── Init ─────────────────────────────────────────────────────────
orchestrator = AgentOrchestrator()

# Mount legacy HTML dashboard
dashboard_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dashboard")
if os.path.exists(dashboard_path):
    app.mount("/dashboard", StaticFiles(directory=dashboard_path, html=True), name="dashboard")

# ─── Schemas ──────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    user_id: str
    tenant_id: Optional[str] = None
    session_id: Optional[str] = None
    agent: Optional[str] = None  # force a specific agent
    metadata: Optional[Dict[str, Any]] = None

class ChatResponse(BaseModel):
    success: bool
    run_id: Optional[str] = None
    response: Optional[str] = None
    error: Optional[str] = None
    agent: Optional[str] = None
    tool_calls: Optional[list] = None
    sub_agents: Optional[list] = None
    metadata: Optional[dict] = None

class AgentCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    display_name: Optional[str] = None
    description: Optional[str] = ""
    system_prompt: str
    allowed_tools: List[str] = []
    sub_agents: List[str] = []
    temperature: float = Field(0.7, ge=0.0, le=2.0)
    memory_limit: int = Field(10, ge=1, le=100)
    channels: List[str] = ["web"]
    enabled: bool = True

class AgentUpdateRequest(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    allowed_tools: Optional[List[str]] = None
    sub_agents: Optional[List[str]] = None
    temperature: Optional[float] = None
    memory_limit: Optional[int] = None
    channels: Optional[List[str]] = None
    enabled: Optional[bool] = None

# ─── Core Routes ──────────────────────────────────────────────────
from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

@app.on_event("startup")
async def startup():
    logger.info(f"[START] {settings.app_name} v{settings.app_version} started")

@app.get("/")
async def root():
    return {"app": settings.app_name, "version": settings.app_version, "status": "running"}

@app.get("/health")
async def health():
    agents = orchestrator.agent_loader.list_agents()
    return {"status": "healthy", "agents": len(agents), "environment": settings.environment}

# ─── Auth ─────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/auth/token")
async def login(request: LoginRequest):
    """JWT Token exchange using Supabase Users table"""
    try:
        from app.security.jwt_auth import verify_password, create_access_token
        from supabase import create_client
        
        # Connect to Supabase
        if not settings.supabase_url or not settings.supabase_key:
            raise HTTPException(status_code=500, detail="Supabase not configured")
        
        supabase = create_client(settings.supabase_url, settings.supabase_key)
        
        # Query User
        response = supabase.table("users").select("*").eq("username", request.username).execute()
        if not response.data:
            raise HTTPException(status_code=401, detail="Incorrect username or password")
            
        user = response.data[0]
        if not verify_password(request.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Incorrect username or password")
        
        access_token = create_access_token(
            data={"sub": request.username, "tenant_id": user["tenant_id"], "role": user["role"]}
        )
        return {"access_token": access_token, "token_type": "bearer", "tenant_id": user["tenant_id"], "role": user["role"]}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# ─── Chat ─────────────────────────────────────────────────────────
@app.post("/chat", response_model=ChatResponse, dependencies=[Depends(get_api_key), Depends(rate_limit(settings.rate_limit_per_minute))])
async def chat(request: ChatRequest):
    """Main chat endpoint — routes to the best agent automatically"""
    result = await orchestrator.process(
        message=request.message,
        user_id=request.user_id,
        tenant_id=request.tenant_id,
        session_id=request.session_id,
        metadata=request.metadata
    )
    return ChatResponse(**{k: result.get(k) for k in ChatResponse.model_fields})


@app.post("/chat/stream", dependencies=[Depends(get_api_key)])
async def chat_stream(request: ChatRequest):
    """Streaming chat endpoint — returns SSE token-by-token stream"""
    from app.core.agent_loader import AgentLoader
    agent_name = await orchestrator.router.select_agent_llm(
        orchestrator.llm, request.message, orchestrator.agent_loader.list_agents()
    )
    agent_config = orchestrator.agent_loader.get_agent(agent_name) or {}
    history = orchestrator.memory.get_history(request.user_id, tenant_id=request.tenant_id)
    prompt = orchestrator._build_prompt(agent_config, request.message, history) if hasattr(orchestrator, '_build_prompt') else request.message

    async def sse_generator():
        yield f"data: {{\"agent\": \"{agent_name}\"}}\n\n"
        async for token in orchestrator.llm.stream(
            prompt=request.message,
            system_prompt=agent_config.get("system_prompt"),
            temperature=agent_config.get("temperature", 0.7)
        ):
            import json as _json
            yield f"data: {_json.dumps({'token': token})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")


# ─── Agent CRUD ───────────────────────────────────────────────────
@app.get("/admin/agents", dependencies=[Depends(get_api_key)])
async def list_agents():
    """List all agents (full configs)"""
    return orchestrator.agent_loader.list_agents_full()

@app.get("/admin/agents/{name}", dependencies=[Depends(get_api_key)])
async def get_agent(name: str):
    """Get a single agent config"""
    agent = orchestrator.agent_loader.get_agent(name)
    if not agent:
        raise HTTPException(404, f"Agent '{name}' not found")
    return agent

@app.post("/admin/agents", dependencies=[Depends(get_api_key)], status_code=201)
async def create_agent(req: AgentCreateRequest):
    """Create a new agent"""
    if orchestrator.agent_loader.get_agent(req.name):
        raise HTTPException(409, f"Agent '{req.name}' already exists")
    ok = orchestrator.agent_loader.save_agent(req.name, req.model_dump())
    if not ok:
        raise HTTPException(500, "Failed to save agent")
    await event_bus.emit("agent_created", {"name": req.name})
    return orchestrator.agent_loader.get_agent(req.name)

@app.put("/admin/agents/{name}", dependencies=[Depends(get_api_key)])
async def update_agent(name: str, req: AgentUpdateRequest):
    """Update an existing agent (partial update)"""
    existing = orchestrator.agent_loader.get_agent(name)
    if not existing:
        raise HTTPException(404, f"Agent '{name}' not found")
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    existing.update(updates)
    ok = orchestrator.agent_loader.save_agent(name, existing)
    if not ok:
        raise HTTPException(500, "Failed to update agent")
    await event_bus.emit("agent_updated", {"name": name})
    return existing

@app.delete("/admin/agents/{name}", dependencies=[Depends(get_api_key)])
async def delete_agent(name: str):
    """Delete an agent"""
    if not orchestrator.agent_loader.get_agent(name):
        raise HTTPException(404, f"Agent '{name}' not found")
    ok = orchestrator.agent_loader.delete_agent(name)
    if not ok:
        raise HTTPException(500, "Failed to delete agent")
    await event_bus.emit("agent_deleted", {"name": name})
    return {"deleted": name}

@app.post("/admin/agents/{name}/run", dependencies=[Depends(get_api_key)])
async def run_agent(name: str, request: ChatRequest):
    """Force-run a specific agent (bypass auto-routing)"""
    agent = orchestrator.agent_loader.get_agent(name)
    if not agent:
        raise HTTPException(404, f"Agent '{name}' not found")
    result = await orchestrator.process(
        message=request.message,
        user_id=request.user_id,
        tenant_id=request.tenant_id,
        session_id=request.session_id
    )
    return result

@app.post("/admin/agents/reload", dependencies=[Depends(get_api_key)])
async def reload_agents():
    """Hot-reload agent configs from disk"""
    orchestrator.agent_loader.reload()
    return {"reloaded": orchestrator.agent_loader.list_agents()}

# ─── Tools ────────────────────────────────────────────────────────
@app.get("/admin/tools", dependencies=[Depends(get_api_key)])
async def list_tools():
    """List all registered tools"""
    tools = []
    for name, tool in orchestrator.tools.items():
        tools.append({
            "name": name,
            "description": getattr(tool, "description", ""),
            "schema": getattr(tool, "schema", {})
        })
    return tools

# ─── Execution History ────────────────────────────────────────────
@app.get("/admin/executions", dependencies=[Depends(get_api_key)])
async def list_executions(limit: int = 50, tenant_id: Optional[str] = None):
    """List recent execution runs"""
    return orchestrator.execution_logger.list_recent(limit=limit, tenant_id=tenant_id)

@app.get("/admin/executions/{run_id}", dependencies=[Depends(get_api_key)])
async def get_execution(run_id: str):
    """Get a specific execution by run_id"""
    ex = orchestrator.execution_logger.get(run_id)
    if not ex:
        raise HTTPException(404, "Execution not found")
    return ex

# ─── History ──────────────────────────────────────────────────────
@app.get("/admin/history/{user_id}", dependencies=[Depends(get_api_key)])
async def get_user_history(user_id: str, tenant_id: Optional[str] = None, limit: int = 50):
    return orchestrator.memory.get_history(user_id, tenant_id=tenant_id, limit=limit)

# ─── Cache Stats ──────────────────────────────────────────────────
@app.get("/admin/cache", dependencies=[Depends(get_api_key)])
async def cache_stats():
    """LLM cache statistics"""
    return llm_cache.stats()

@app.delete("/admin/cache", dependencies=[Depends(get_api_key)])
async def cache_clear():
    """Clear the LLM response cache"""
    llm_cache.clear()
    return {"cleared": True}

# ─── WebSocket Events ─────────────────────────────────────────────
@app.websocket("/ws/events")
async def websocket_events(ws: WebSocket):
    """Real-time orchestrator event stream"""
    # Simple API key check from query param
    api_key = ws.query_params.get("key", "")
    if api_key not in (settings.api_keys if hasattr(settings, "api_keys") else []):
        await ws.close(code=1008)
        return

    await ws.accept()
    queue = event_bus.subscribe()
    logger.info(f"WebSocket client connected")

    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                await ws.send_text(json.dumps(event))
            except asyncio.TimeoutError:
                # Send keepalive ping
                await ws.send_text(json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    finally:
        event_bus.unsubscribe(queue)

# ─── Webhooks ─────────────────────────────────────────────────────
@app.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request):
    try:
        body = await request.json()
        user_id = body.get("from")
        message = body.get("message")
        if not user_id or not message:
            return {"status": "ignored"}
        result = await orchestrator.process(message=message, user_id=user_id, channel="whatsapp")
        if result.get("success") and result.get("response"):
            from app.tools.whatsapp_tool import WhatsAppTool
            await WhatsAppTool().execute(action="send_message", phone_number=user_id, message=result["response"])
        return {"status": "processed"}
    except Exception as e:
        logger.error(f"Webhook error: {e}")
        return {"status": "error"}

if __name__ == "__main__":
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.debug)