import os
import sys
import json
import time
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import FastAPI, HTTPException, Header, Depends, UploadFile, File, Form, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Ensure parent directory is on sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from RAG.unified_pipeline import UnifiedRAGPipeline, RBACManager, GroundedGenerator
from RAG.incremental_ingestion import sync_incremental_ingestion

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("enterprise_rag_api")

# Initialize FastAPI application
app = FastAPI(
    title="DMS Solutions — Enterprise RBAC Knowledge API",
    description="Production REST & SSE Streaming Gateway for Enterprise Role-Based Internal Retrieval-Augmented Generation.",
    version="1.0.0"
)

# Enable CORS for internal frontend portals, Slack bots, and dashboards
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Singleton pipeline instance
_pipeline: Optional[UnifiedRAGPipeline] = None

def get_pipeline() -> UnifiedRAGPipeline:
    global _pipeline
    if _pipeline is None:
        logger.info("Initializing Unified RAG Pipeline instance...")
        _pipeline = UnifiedRAGPipeline()
    return _pipeline

# =============================================================================
# ENTERPRISE AUTHENTICATION & ROLE EXTRACTION (JWT / BEARER / HEADER)
# =============================================================================
def resolve_user_role(
    x_user_role: Optional[str] = Header(None, description="Direct role override for dev/testing"),
    authorization: Optional[str] = Header(None, description="Bearer JWT token from Okta/Azure AD/OIDC")
) -> str:
    """
    Extracts and validates user role entitlement from incoming Enterprise JWT token or role header.
    In production, this decodes and verifies OIDC/SAML claims (e.g. claims['department'] or claims['roles']).
    """
    # 1. Direct role override (Development & Internal Testing)
    if x_user_role:
        norm = RBACManager.normalize_role(x_user_role)
        if norm in RBACManager.ROLE_PERMISSIONS:
            return norm

    # 2. Bearer Token parsing (Mock / Enterprise OIDC JWT)
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split("Bearer ", 1)[1].strip()
        # Simulated JWT payload extraction:
        # e.g. token can be a base64/json string like '{"role":"engineering"}' or a test token name
        token_role_map = {
            "token_admin": "admin",
            "token_mgmt": "management",
            "token_eng": "engineering",
            "token_hr": "hr",
            "token_fin": "finance",
            "token_employee": "all_employees"
        }
        if token in token_role_map:
            return token_role_map[token]
        
        try:
            # Check if token is json-encoded claims
            payload = json.loads(token)
            role = payload.get("role") or payload.get("department")
            if role and RBACManager.normalize_role(role) in RBACManager.ROLE_PERMISSIONS:
                return RBACManager.normalize_role(role)
        except Exception:
            pass

    # Default fallback to least privileged tier
    return "all_employees"


# =============================================================================
# REQUEST & RESPONSE SCHEMAS
# =============================================================================
class QueryRequest(BaseModel):
    query: str = Field(..., description="User question to answer", example="What is the standard base salary range for Level 4 Lead Engineers?")
    role: Optional[str] = Field(None, description="Optional role override (defaults to authenticated role)", example="hr")
    chat_history: Optional[List[Dict[str, str]]] = Field(default=[], description="Previous multi-turn messages [{'role': 'user', 'content': '...'}, {'role': 'assistant', 'content': '...'}]")
    initial_k: Optional[int] = Field(default=5, description="Candidates per retriever (dense and sparse)")
    final_k: Optional[int] = Field(default=3, description="Final cross-encoder passages passed to LLM")

class CitationSchema(BaseModel):
    department: str
    filename: str
    rerank_score: float
    preview: str

class QueryResponse(BaseModel):
    answer: str
    standalone_query: str
    role_used: str
    authorized_tiers: List[str]
    citations: List[CitationSchema]
    timings: Dict[str, float]

class RoleInfoResponse(BaseModel):
    roles: Dict[str, List[str]]
    description: str

class UploadResponse(BaseModel):
    status: str
    filename: str
    department: str
    chunks_indexed: int
    message: str

class FeedbackRequest(BaseModel):
    message_id: str
    rating: str = Field(..., description="'thumbs_up' or 'thumbs_down'")
    query: str = ""
    answer: str = ""
    role: Optional[str] = None
    citations: Optional[List[Dict[str, Any]]] = []
    timings: Optional[Dict[str, Any]] = {}

AUDIT_LOG_DIR = "/tmp/dms_logs" if os.environ.get("VERCEL") else os.path.join(parent_dir, "logs")
os.makedirs(AUDIT_LOG_DIR, exist_ok=True)
AUDIT_LOG_FILE = os.path.join(AUDIT_LOG_DIR, "audit_feedback.jsonl")


# =============================================================================
# ENDPOINTS
# =============================================================================
@app.get("/", tags=["System"])
def root():
    return {
        "system": "DMS Solutions Enterprise RBAC Knowledge API",
        "version": "1.0.0",
        "status": "online",
        "docs_url": "/docs"
    }

@app.get("/api/v1/health", tags=["System"])
def health_check(pipeline: UnifiedRAGPipeline = Depends(get_pipeline)):
    corpus_size = len(pipeline.search_engine.cached_documents)
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "vector_corpus_documents": corpus_size,
        "available_roles": list(RBACManager.ROLE_PERMISSIONS.keys())
    }

@app.get("/api/v1/roles", response_model=RoleInfoResponse, tags=["Access Control"])
def get_roles():
    """Returns the matrix of role entitlements and accessible document tiers."""
    return {
        "roles": RBACManager.ROLE_PERMISSIONS,
        "description": "Enterprise Role-Based Access Control matrix defining accessible departmental document tiers per employee role."
    }

@app.post("/api/v1/query", response_model=QueryResponse, tags=["Retrieval & Generation"])
def execute_query(
    req: QueryRequest,
    auth_role: str = Depends(resolve_user_role),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline)
):
    """
    Executes role-filtered hybrid retrieval, cross-encoder reranking, and grounded LLM generation.
    Returns complete response with verified citations and latency stopwatch diagnostics.
    """
    effective_role = req.role if req.role and req.role in RBACManager.ROLE_PERMISSIONS else auth_role

    # Reconstruct history objects
    from langchain_core.messages import HumanMessage, AIMessage
    formatted_history = []
    for h in req.chat_history:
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
        verbose=False
    )

    allowed_tiers = RBACManager.get_allowed_categories(effective_role)

    return {
        "answer": result["answer"],
        "standalone_query": result["standalone_query"],
        "role_used": effective_role,
        "authorized_tiers": allowed_tiers,
        "citations": result["citations"],
        "timings": result["timings"]
    }

@app.post("/api/v1/chat", tags=["Streaming"])
def stream_chat(
    req: QueryRequest,
    auth_role: str = Depends(resolve_user_role),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline)
):
    """
    Server-Sent Events (SSE) streaming endpoint.
    Streams answer tokens in real-time as they are synthesized by the LLM.
    """
    effective_role = req.role if req.role and req.role in RBACManager.ROLE_PERMISSIONS else auth_role

    from langchain_core.messages import HumanMessage, AIMessage
    formatted_history = []
    for h in req.chat_history:
        if h.get("role") == "user":
            formatted_history.append(HumanMessage(content=h.get("content", "")))
        elif h.get("role") == "assistant":
            formatted_history.append(AIMessage(content=h.get("content", "")))

    stream_result = pipeline.stream_query(
        user_query=req.query,
        chat_history=formatted_history,
        role=effective_role,
        initial_k=req.initial_k or 5,
        final_k=req.final_k or 3,
        verbose=False
    )

    def event_generator():
        # First send standalone query and citation metadata
        initial_payload = {
            "event": "metadata",
            "standalone_query": stream_result["standalone_query"],
            "role": effective_role,
            "citations": stream_result["citations"]
        }
        yield f"data: {json.dumps(initial_payload)}\n\n"

        # Stream answer chunks
        for token in stream_result["stream"]:
            token_payload = {
                "event": "token",
                "token": token
            }
            yield f"data: {json.dumps(token_payload)}\n\n"

        # Final completion event with timings
        final_payload = {
            "event": "done",
            "timings": stream_result.get("timings", {})
        }
        yield f"data: {json.dumps(final_payload)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.post("/api/v1/upload", response_model=UploadResponse, tags=["Administration"])
async def upload_document(
    file: UploadFile = File(..., description="Document file (.pdf, .docx, .txt)"),
    department: str = Form(..., description="Target department tier (public, engineering, hr, finance, management)"),
    auth_role: str = Depends(resolve_user_role),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline)
):
    """
    Admin-only endpoint for uploading documents into a departmental tier and re-indexing incrementally.
    """
    if not RBACManager.is_admin(auth_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Only users with 'admin' privileges are authorized to upload and ingest enterprise documents."
        )

    dept_clean = department.lower().strip()
    valid_depts = {"public", "engineering", "hr", "finance", "management"}
    if dept_clean not in valid_depts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid department tier '{department}'. Must be one of: {list(valid_depts)}"
        )

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in {".pdf", ".docx", ".txt"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Must be .pdf, .docx, or .txt"
        )

    target_dir = os.path.join(parent_dir, "data", dept_clean)
    os.makedirs(target_dir, exist_ok=True)
    file_path = os.path.join(target_dir, file.filename)

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    # Execute incremental sync
    sync_result = sync_incremental_ingestion(
        docs_path=os.path.join(parent_dir, "data"),
        persist_directory=os.path.join(parent_dir, "chroma_db")
    )

    # Reload pipeline in-memory BM25 index & vector corpus
    pipeline.reload_corpus()

    chunks_added = sync_result.get("total_new_chunks", 0)

    return {
        "status": "success",
        "filename": file.filename,
        "department": dept_clean,
        "chunks_indexed": chunks_added,
        "message": f"Successfully ingested {file.filename} into [{dept_clean.upper()}] tier with {chunks_added} chunks added."
    }

@app.post("/api/v1/feedback", tags=["Observability"])
def submit_feedback(
    req: FeedbackRequest,
    auth_role: str = Depends(resolve_user_role)
):
    """Records thumbs-up / thumbs-down user feedback to the audit trail."""
    effective_role = req.role if req.role and req.role in RBACManager.ROLE_PERMISSIONS else auth_role
    entry = {
        "timestamp": datetime.now().isoformat(),
        "message_id": req.message_id,
        "role": effective_role,
        "rating": req.rating,
        "query": req.query,
        "answer": req.answer,
        "citations": req.citations or [],
        "timings": req.timings or {}
    }
    try:
        with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to record feedback: {e}")
    return {"status": "recorded", "message_id": req.message_id, "rating": req.rating}

@app.get("/api/v1/documents", tags=["Administration"])
def list_documents(
    auth_role: str = Depends(resolve_user_role),
    pipeline: UnifiedRAGPipeline = Depends(get_pipeline)
):
    """Lists indexed documents accessible to the caller's RBAC role."""
    is_admin = RBACManager.is_admin(auth_role)
    allowed = set(RBACManager.get_allowed_categories(auth_role))
    doc_stats: Dict[str, Dict[str, Any]] = {}
    for doc in pipeline.search_engine.cached_documents:
        meta = doc.metadata or {}
        dept = str(meta.get("access_level", "public")).lower()
        if not is_admin and dept not in allowed:
            continue
        fname = meta.get("filename", "unknown")
        key = f"{dept}/{fname}"
        if key not in doc_stats:
            doc_stats[key] = {"department": dept, "filename": fname, "chunks": 0}
        doc_stats[key]["chunks"] += 1
    documents = sorted(doc_stats.values(), key=lambda x: (x["department"], x["filename"]))
    return {
        "role": auth_role,
        "authorized_tiers": list(allowed) if not is_admin else ["public", "engineering", "hr", "finance", "management"],
        "total_documents": len(documents),
        "documents": documents
    }

# Optional static mount for built React frontend (located at <root>/frontend/dist)
project_root = os.path.dirname(parent_dir)
FRONTEND_DIST = os.path.join(project_root, "frontend", "dist")
if os.path.isdir(FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="frontend_assets")

    @app.get("/app", include_in_schema=False)
    def serve_frontend():
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8001, reload=True)

