import os, logging
from contextlib import asynccontextmanager
from typing import Optional
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()
from monday_client import MondayClient
from agent import BIAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

monday_client: Optional[MondayClient] = None
bi_agent:      Optional[BIAgent]      = None
sessions:      dict[str, list[dict]]  = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    global monday_client, bi_agent
    key    = os.getenv("MONDAY_API_KEY")
    d_id   = os.getenv("DEALS_BOARD_ID")
    wo_id  = os.getenv("WO_BOARD_ID")
    if key and d_id and wo_id:
        monday_client = MondayClient(key)
        bi_agent = BIAgent(monday_client, d_id, wo_id)
        logger.info(f"Agent ready | Deals:{d_id} WO:{wo_id}")
    else:
        logger.warning("Missing env vars — set MONDAY_API_KEY, DEALS_BOARD_ID, WO_BOARD_ID, OPENAI_API_KEY")
    yield

app = FastAPI(title="Skylark BI Agent", version="2.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class ChatRequest(BaseModel):
    query: str
    session_id: str = "default"

@app.get("/health")
async def health():
    monday_status = "not_configured"
    if monday_client:
        try:
            # Test Monday.com connection with increased timeout
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://api.monday.com/v2",
                    headers=monday_client.headers,
                    json={"query": "{ me { id } }"}
                )
                if resp.status_code == 200:
                    monday_status = "connected"
                else:
                    monday_status = f"error_{resp.status_code}"
        except Exception as e:
            monday_status = f"error: {str(e)[:50]}"
    
    return {
        "status": "ok",
        "monday_connected": monday_client is not None,
        "monday_status": monday_status,
        "deals_board_id": os.getenv("DEALS_BOARD_ID"),
        "wo_board_id": os.getenv("WO_BOARD_ID"),
    }

@app.post("/chat")
async def chat(req: ChatRequest):
    if not bi_agent:
        raise HTTPException(503, "Agent not configured. Set MONDAY_API_KEY, DEALS_BOARD_ID, WO_BOARD_ID, OPENAI_API_KEY.")
    history = sessions.get(req.session_id, [])
    try:
        result = await bi_agent.answer(req.query, history)
    except Exception as e:
        logger.error(f"Agent error: {e}", exc_info=True)
        raise HTTPException(500, str(e))
    history.append({"role": "user", "content": req.query})
    history.append({"role": "assistant", "content": result["answer"]})
    sessions[req.session_id] = history[-20:]
    
    # Return clean JSON format as per assignment requirements
    return {
        "query": req.query,
        "answer": result["answer"],
        "intent": result.get("intent", "unknown"),
        "data": result.get("kpi_data", {}),
        "metadata": {
            "spelling_corrected": result.get("spelling_corrected", False),
            "original_query": result.get("original_query", req.query),
            "data_quality": result.get("data_quality", {}),
            "trace": result.get("trace", [])
        }
    }

@app.delete("/chat/{session_id}")
async def clear(session_id: str):
    sessions.pop(session_id, None)
    return {"cleared": session_id}

@app.get("/boards")
async def boards():
    if not monday_client:
        raise HTTPException(503, "Not configured")
    return {"boards": await monday_client.get_boards()}

FRONTEND = os.path.join(os.path.dirname(__file__), '..', 'frontend')

@app.get("/")
async def root():
    """Root endpoint - returns API information in JSON format"""
    return {
        "service": "Skylark Monday.com BI Agent",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "health": "GET /health - Check system health",
            "chat": "POST /chat - Send a query (body: {query: string, session_id?: string})",
            "boards": "GET /boards - List Monday.com boards",
            "clear_session": "DELETE /chat/{session_id} - Clear chat history",
            "frontend_ui": "GET /ui - Access web interface"
        },
        "example_request": {
            "method": "POST",
            "url": "http://localhost:8000/chat",
            "body": {
                "query": "What is our win rate?",
                "session_id": "default"
            }
        },
        "example_curl": 'curl -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d "{\\"query\\":\\"What is our win rate?\\"}"',
        "configured": bi_agent is not None,
        "monday_boards": {
            "deals": os.getenv("DEALS_BOARD_ID"),
            "work_orders": os.getenv("WO_BOARD_ID")
        }
    }

@app.get("/ui")
async def ui():
    """Serve the frontend UI"""
    f = os.path.join(FRONTEND, 'index.html')
    return FileResponse(f) if os.path.exists(f) else {"msg": "Frontend not found."}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=True)
