import os
import sys
import json
import uuid
import time
import sqlite3
import logging
import urllib.request
import xml.etree.ElementTree as ET
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import FastAPI, HTTPException, Header, Depends, UploadFile, File, Form, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Ensure backend directory is on sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
project_root = os.path.dirname(parent_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from RAG.unified_pipeline import UnifiedRAGPipeline, RBACManager
from api import db as database
from api.auth import create_access_token, decode_access_token

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("enterprise_rag_api")

# Initialize SQLite database and seed default accounts
database.init_db()

app = FastAPI(
    title="DMS Solutions — Enterprise RBAC Knowledge API",
    description="Authenticated FastAPI REST & SSE Streaming Gateway backed by SQLite and ChromaDB.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_pipeline: Optional[UnifiedRAGPipeline] = None

def get_pipeline() -> UnifiedRAGPipeline:
    global _pipeline
    if _pipeline is None:
        logger.info("Initializing Unified RAG Pipeline instance...")
        _pipeline = UnifiedRAGPipeline()
    return _pipeline


AUDIT_LOG_DIR = "/tmp/dms_logs" if os.environ.get("VERCEL") else os.path.join(parent_dir, "logs")
os.makedirs(AUDIT_LOG_DIR, exist_ok=True)
AUDIT_LOG_FILE = os.path.join(AUDIT_LOG_DIR, "audit_feedback.jsonl")


# =============================================================================
# AUTHENTICATION & AUTHORIZATION DEPENDENCIES
# =============================================================================
def get_optional_user(
    authorization: Optional[str] = Header(None, description="Bearer JWT token"),
) -> Optional[Dict[str, Any]]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split("Bearer ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload:
        return None
    return database.get_user_by_id(payload.get("sub", ""))


def get_current_user(
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    return user


def require_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if not RBACManager.is_admin(user["role"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Administrator privileges required.",
        )
    return user


def resolve_effective_role(user: Optional[Dict[str, Any]], requested_role: Optional[str] = None) -> str:
    """
    Strictly enforces authenticated user role from SQLite.
    Only authenticated 'admin' accounts may simulate another role view.
    """
    if user:
        if RBACManager.is_admin(user["role"]) and requested_role:
            norm = RBACManager.normalize_role(requested_role)
            if norm in RBACManager.ROLE_PERMISSIONS:
                return norm
        return RBACManager.normalize_role(user["role"])
    # Unauthenticated fallback is always least-privileged
    return "all_employees"


# =============================================================================
# SCHEMAS
# =============================================================================
class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=4)
    full_name: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=6)

class LoginRequest(BaseModel):
    email: str
    password: str

class SessionCreateRequest(BaseModel):
    title: Optional[str] = "New chat"

class SessionRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)

class RoleUpdateRequest(BaseModel):
    role: str

class QueryRequest(BaseModel):
    query: str
    session_id: Optional[str] = None
    role: Optional[str] = None
    chat_history: Optional[List[Dict[str, str]]] = Field(default=[])
    initial_k: Optional[int] = 5
    final_k: Optional[int] = 3

class FeedbackRequest(BaseModel):
    message_id: str
    rating: str = Field(..., description="'thumbs_up' or 'thumbs_down'")
    query: str = ""
    answer: str = ""
    role: Optional[str] = None
    citations: Optional[List[Dict[str, Any]]] = []
    timings: Optional[Dict[str, Any]] = {}


# =============================================================================
# SYSTEM & PUBLIC METADATA
# =============================================================================
@app.get("/", tags=["System"])
def root():
    return {
        "system": "DMS Solutions Enterprise RBAC Knowledge API",
        "version": "2.0.0",
        "status": "online",
        "auth": "jwt+sqlite",
        "docs_url": "/docs",
    }

@app.get("/api/v1/health", tags=["System"])
def health_check(pipeline: UnifiedRAGPipeline = Depends(get_pipeline)):
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "vector_corpus_documents": len(pipeline.search_engine.cached_documents),
        "available_roles": list(RBACManager.ROLE_PERMISSIONS.keys()),
    }

@app.get("/api/v1/roles", tags=["Access Control"])
def get_roles():
    return {
        "roles": RBACManager.ROLE_PERMISSIONS,
        "description": "Enterprise RBAC matrix defining accessible departmental document tiers per role.",
    }


# =============================================================================
# LIVE YOUTUBE DATA FEED (DMS AI EDU TECH)
# =============================================================================
YOUTUBE_CHANNEL_ID = os.environ.get("YOUTUBE_CHANNEL_ID", "UCBJZPHSyqkOIhB7LEJFxq2w")
YOUTUBE_CACHE_TTL = 300  # 5 minutes
_youtube_cache: Dict[str, Any] = {"ts": 0.0, "data": None}

DMS_EDU_WEBSITE = {
    "name": "DMS AI Edu Tech",
    "url": "https://dmsaiedu.tech",
    "description": "B.Tech academic guidance, AI education, coding tutorials, ATS-friendly resumes, and placement preparation.",
    "email": "contact@dmsaiedu.tech",
    "highlights": ["B.Tech & JNTUH Prep", "AI & Coding", "Placements & Resumes"],
}

@app.get("/api/v1/youtube/videos", tags=["YouTube & Media"])
def get_youtube_videos(refresh: bool = False, limit: int = 12):
    """Fetches live latest videos from the DMS AI Edu Tech YouTube channel Atom RSS feed."""
    now = time.time()
    if not refresh and _youtube_cache["data"] and (now - _youtube_cache["ts"]) < YOUTUBE_CACHE_TTL:
        cached = _youtube_cache["data"]
        return {**cached, "videos": cached["videos"][: max(1, min(limit, 15))], "cached": True}

    feed_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={YOUTUBE_CHANNEL_ID}"
    req = urllib.request.Request(feed_url, headers={"User-Agent": "DMS-Internal-Portal/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_bytes = resp.read()
    except Exception as e:
        if _youtube_cache["data"]:
            return {**_youtube_cache["data"], "cached": True, "warning": f"Using cached feed: {e}"}
        raise HTTPException(status_code=502, detail=f"Unable to fetch live YouTube feed: {e}")

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as e:
        raise HTTPException(status_code=502, detail=f"Malformed YouTube feed XML: {e}")

    channel_title_el = root.find("atom:title", ns)
    channel_title = channel_title_el.text.strip() if channel_title_el is not None and channel_title_el.text else "DMS AI Edu Tech"

    videos = []
    for entry in root.findall("atom:entry", ns):
        vid_el = entry.find("yt:videoId", ns)
        title_el = entry.find("atom:title", ns)
        pub_el = entry.find("atom:published", ns)
        desc_el = entry.find("media:group/media:description", ns)
        if vid_el is None or not vid_el.text:
            continue
        vid = vid_el.text.strip()
        desc = (desc_el.text or "").strip() if desc_el is not None else ""
        videos.append(
            {
                "id": vid,
                "title": (title_el.text or "").strip() if title_el is not None else "Untitled Video",
                "published": (pub_el.text or "").strip() if pub_el is not None else "",
                "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "url": f"https://www.youtube.com/watch?v={vid}",
                "embed_url": f"https://www.youtube.com/embed/{vid}",
                "description": desc[:220],
            }
        )

    payload = {
        "channel_id": YOUTUBE_CHANNEL_ID,
        "channel_title": channel_title,
        "channel_url": f"https://www.youtube.com/channel/{YOUTUBE_CHANNEL_ID}",
        "website": DMS_EDU_WEBSITE,
        "fetched_at": datetime.utcnow().isoformat(),
        "total_videos": len(videos),
        "videos": videos,
        "cached": False,
    }
    _youtube_cache["ts"] = now
    _youtube_cache["data"] = payload
    return {**payload, "videos": videos[: max(1, min(limit, 15))]}


# =============================================================================
# AUTHENTICATION ROUTES
# =============================================================================
@app.post("/api/v1/auth/register", tags=["Authentication"])
def register(req: RegisterRequest):
    if "@" not in req.email:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if database.get_user_by_email(req.email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    try:
        user = database.create_user(req.email, req.full_name, req.password, role="all_employees")
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user}

@app.post("/api/v1/auth/login", tags=["Authentication"])
def login(req: LoginRequest):
    user = database.authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user}

@app.get("/api/v1/auth/me", tags=["Authentication"])
def auth_me(user: Dict[str, Any] = Depends(get_current_user)):
    return {"user": user, "authorized_tiers": RBACManager.get_allowed_categories(user["role"])}


# =============================================================================
# CHAT SESSION PERSISTENCE ROUTES (SQLITE)
# =============================================================================
@app.get("/api/v1/sessions", tags=["Sessions"])
def list_user_sessions(user: Dict[str, Any] = Depends(get_current_user)):
    return {"sessions": database.list_sessions(user["id"])}

@app.post("/api/v1/sessions", tags=["Sessions"])
def create_user_session(req: SessionCreateRequest, user: Dict[str, Any] = Depends(get_current_user)):
    return {"session": database.create_session(user["id"], req.title or "New chat")}

@app.patch("/api/v1/sessions/{session_id}", tags=["Sessions"])
def rename_user_session(
    session_id: str,
    req: SessionRenameRequest,
    user: Dict[str, Any] = Depends(get_current_user),
):
    updated = database.rename_session(session_id, user["id"], req.title)
    if not updated:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session": updated}

@app.delete("/api/v1/sessions/{session_id}", tags=["Sessions"])
def delete_user_session(session_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    deleted = database.delete_session(session_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": "deleted", "session_id": session_id}

@app.get("/api/v1/sessions/{session_id}/messages", tags=["Sessions"])
def get_session_messages(session_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    sess = database.get_session(session_id, user["id"])
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session": sess, "messages": database.list_messages(session_id)}


# =============================================================================
# RETRIEVAL & STREAMING CHAT
# =============================================================================
@app.post("/api/v1/query", tags=["Retrieval & Generation"])
def execute_query(
    req: QueryRequest,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline),
):
    effective_role = resolve_effective_role(user, req.role)
    from langchain_core.messages import HumanMessage, AIMessage
    formatted_history = []
    for h in req.chat_history or []:
        if h.get("role") == "user":
            formatted_history.append(HumanMessage(content=h.get("content", "")))
        elif h.get("role") == "assistant":
            formatted_history.append(AIMessage(content=h.get("content", "")))

    result = pipeline.query(
        user_query=req.query,
        chat_history=formatted_history,
        role=effective_role,
        initial_k=req.initial_k or 5,
        final_k=req.final_k or 3,
        verbose=False,
    )
    return {
        "answer": result["answer"],
        "standalone_query": result["standalone_query"],
        "role_used": effective_role,
        "authorized_tiers": RBACManager.get_allowed_categories(effective_role),
        "citations": result["citations"],
        "timings": result["timings"],
    }

@app.post("/api/v1/chat", tags=["Streaming"])
def stream_chat(
    req: QueryRequest,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline),
):
    effective_role = resolve_effective_role(user, req.role)

    # Validate session ownership if persisting to SQLite
    persist_session = None
    if user and req.session_id:
        persist_session = database.get_session(req.session_id, user["id"])
        if not persist_session:
            raise HTTPException(status_code=404, detail="Chat session not found.")

    from langchain_core.messages import HumanMessage, AIMessage
    formatted_history = []
    source_history = req.chat_history or []
    if persist_session and not source_history:
        source_history = [
            {"role": m["role"], "content": m["content"]}
            for m in database.list_messages(persist_session["id"])
        ]
    for h in source_history:
        if h.get("role") == "user":
            formatted_history.append(HumanMessage(content=h.get("content", "")))
        elif h.get("role") == "assistant":
            formatted_history.append(AIMessage(content=h.get("content", "")))

    # Persist user message immediately
    user_msg_id = str(uuid.uuid4())
    asst_msg_id = str(uuid.uuid4())
    if persist_session:
        database.add_message(
            session_id=persist_session["id"],
            role="user",
            content=req.query,
            message_id=user_msg_id,
        )
        if persist_session["title"] == "New chat":
            new_title = req.query.strip()
            if len(new_title) > 42:
                new_title = new_title[:42].rstrip() + "..."
            database.rename_session(persist_session["id"], user["id"], new_title)

    stream_result = pipeline.stream_query(
        user_query=req.query,
        chat_history=formatted_history,
        role=effective_role,
        initial_k=req.initial_k or 5,
        final_k=req.final_k or 3,
        verbose=False,
    )

    def event_generator():
        initial_payload = {
            "event": "metadata",
            "user_message_id": user_msg_id,
            "assistant_message_id": asst_msg_id,
            "standalone_query": stream_result["standalone_query"],
            "role": effective_role,
            "citations": stream_result["citations"],
        }
        yield f"data: {json.dumps(initial_payload)}\n\n"

        full_answer_parts: List[str] = []
        for token in stream_result["stream"]:
            full_answer_parts.append(token)
            yield f"data: {json.dumps({'event': 'token', 'token': token})}\n\n"

        final_timings = stream_result.get("timings", {})
        if persist_session:
            database.add_message(
                session_id=persist_session["id"],
                role="assistant",
                content="".join(full_answer_parts),
                citations=stream_result["citations"],
                timings=final_timings,
                standalone_query=stream_result["standalone_query"],
                message_id=asst_msg_id,
            )

        yield f"data: {json.dumps({'event': 'done', 'timings': final_timings, 'assistant_message_id': asst_msg_id})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# =============================================================================
# FEEDBACK, DOCUMENTS & ADMIN MANAGEMENT
# =============================================================================
@app.post("/api/v1/feedback", tags=["Observability"])
def submit_feedback(
    req: FeedbackRequest,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    effective_role = resolve_effective_role(user, req.role)
    record = database.record_feedback_db(
        user_id=user["id"] if user else None,
        message_id=req.message_id,
        rating=req.rating,
        query=req.query,
        answer=req.answer,
        role=effective_role,
        citations=req.citations or [],
        timings=req.timings or {},
    )
    try:
        with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({**record, "query": req.query, "role": effective_role}) + "\n")
    except Exception:
        pass
    return {"status": "recorded", **record}

@app.get("/api/v1/documents", tags=["Documents"])
def list_documents(
    role: Optional[str] = None,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline),
):
    effective_role = resolve_effective_role(user, role)
    is_admin_view = RBACManager.is_admin(effective_role)
    allowed = set(RBACManager.get_allowed_categories(effective_role))
    doc_stats: Dict[str, Dict[str, Any]] = {}
    for doc in pipeline.search_engine.cached_documents:
        meta = doc.metadata or {}
        dept = str(meta.get("access_level", "public")).lower()
        if not is_admin_view and dept not in allowed:
            continue
        fname = meta.get("filename", "unknown")
        key = f"{dept}/{fname}"
        if key not in doc_stats:
            doc_stats[key] = {"department": dept, "filename": fname, "chunks": 0}
        doc_stats[key]["chunks"] += 1
    documents = sorted(doc_stats.values(), key=lambda x: (x["department"], x["filename"]))
    return {
        "role": effective_role,
        "authorized_tiers": list(allowed) if not is_admin_view else ["public", "engineering", "hr", "finance", "management"],
        "total_documents": len(documents),
        "documents": documents,
    }

@app.post("/api/v1/upload", tags=["Administration"])
async def upload_document(
    file: UploadFile = File(...),
    department: str = Form(...),
    admin: Dict[str, Any] = Depends(require_admin),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline),
):
    dept_clean = department.lower().strip()
    valid_depts = {"public", "engineering", "hr", "finance", "management"}
    if dept_clean not in valid_depts:
        raise HTTPException(status_code=400, detail=f"Invalid department tier '{department}'.")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in {".pdf", ".docx", ".txt"}:
        raise HTTPException(status_code=400, detail=f"Unsupported format '{ext}'. Use .pdf, .docx, or .txt.")

    target_dir = "/tmp/dms_data" if os.environ.get("VERCEL") else os.path.join(parent_dir, "data")
    dept_dir = os.path.join(target_dir, dept_clean)
    os.makedirs(dept_dir, exist_ok=True)
    file_path = os.path.join(dept_dir, file.filename)
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    chunks_added = 0
    if not os.environ.get("VERCEL"):
        try:
            from RAG.incremental_ingestion import sync_incremental_ingestion
            sync_result = sync_incremental_ingestion(
                docs_path=os.path.join(parent_dir, "data"),
                persist_directory=os.path.join(parent_dir, "chroma_db"),
            )
            chunks_added = sync_result.get("total_new_chunks", 0)
        except Exception as e:
            logger.warning(f"Incremental Chroma sync skipped ({e}); refreshing in-memory index.")

    pipeline.reload_corpus()
    return {
        "status": "success",
        "filename": file.filename,
        "department": dept_clean,
        "chunks_indexed": chunks_added,
        "message": f"Ingested {file.filename} into {dept_clean.upper()} ({chunks_added} chunks).",
    }

@app.get("/api/v1/admin/users", tags=["Administration"])
def admin_list_users(admin: Dict[str, Any] = Depends(require_admin)):
    return {"users": database.list_all_users()}

@app.patch("/api/v1/admin/users/{user_id}/role", tags=["Administration"])
def admin_update_user_role(
    user_id: str,
    req: RoleUpdateRequest,
    admin: Dict[str, Any] = Depends(require_admin),
):
    norm_role = RBACManager.normalize_role(req.role)
    if norm_role not in RBACManager.ROLE_PERMISSIONS:
        raise HTTPException(status_code=400, detail=f"Invalid role '{req.role}'.")
    updated = database.update_user_role(user_id, norm_role)
    if not updated:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"user": updated}

@app.get("/api/v1/admin/feedback", tags=["Administration"])
def admin_list_feedback(admin: Dict[str, Any] = Depends(require_admin)):
    return {"feedback": database.list_feedback_db(limit=100)}


# =============================================================================
# STATIC FRONTEND MOUNT (FOR SINGLE-PORT PRODUCTION SERVING)
# =============================================================================
FRONTEND_DIST = os.path.join(project_root, "frontend", "dist")
if os.path.isdir(FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="frontend_assets")

    @app.get("/app", include_in_schema=False)
    def serve_frontend():
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="127.0.0.1", port=8001, reload=True)
