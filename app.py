import os
import sys
import json
import time
import logging
import warnings
from datetime import datetime
import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage

# Suppress deprecation and library internal warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
logging.getLogger("google_genai").setLevel(logging.ERROR)

# Ensure project root is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from RAG.unified_pipeline import UnifiedRAGPipeline, RBACManager, GroundedGenerator
from RAG.incremental_ingestion import sync_incremental_ingestion

# Set up audit log directory
AUDIT_LOG_DIR = os.path.join(current_dir, "logs")
os.makedirs(AUDIT_LOG_DIR, exist_ok=True)
AUDIT_LOG_FILE = os.path.join(AUDIT_LOG_DIR, "audit_feedback.jsonl")

# =============================================================================
# STREAMLIT CONFIGURATION & CUSTOM STYLING
# =============================================================================
st.set_page_config(
    page_title="DMS Solutions - RBAC Knowledge Assistant",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-title {
        font-size: 2.1rem;
        font-weight: 700;
        color: #1E3A8A;
        margin-bottom: 0.2rem;
    }
    .sub-title {
        font-size: 0.95rem;
        color: #475569;
        margin-bottom: 1.2rem;
    }
    .role-badge {
        display: inline-block;
        padding: 0.35rem 0.75rem;
        border-radius: 9999px;
        font-size: 0.85rem;
        font-weight: 600;
        background-color: #DBEAFE;
        color: #1E40AF;
        border: 1px solid #93C5FD;
    }
    .sec-badge {
        display: inline-block;
        padding: 0.35rem 0.75rem;
        border-radius: 9999px;
        font-size: 0.85rem;
        font-weight: 600;
        background-color: #DCFCE7;
        color: #166534;
        border: 1px solid #86EFAC;
    }
    .metric-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 0.5rem;
        padding: 0.6rem;
        margin-top: 0.4rem;
        font-size: 0.82rem;
    }
</style>
""", unsafe_allow_html=True)

# =============================================================================
# PIPELINE INITIALIZATION (CACHED)
# =============================================================================
@st.cache_resource(show_spinner="Initializing Enterprise Hybrid RAG Pipeline & Cross-Encoder...")
def get_pipeline():
    return UnifiedRAGPipeline()

pipeline = get_pipeline()

# =============================================================================
# MULTI-SESSION & AUDIT FEEDBACK STATE
# =============================================================================
if "sessions" not in st.session_state:
    st.session_state.sessions = {
        "Thread 1": {
            "messages": [],
            "chat_history": [],
            "created_at": datetime.now().strftime("%H:%M:%S")
        }
    }

if "active_session_name" not in st.session_state:
    st.session_state.active_session_name = "Thread 1"

if "current_role" not in st.session_state:
    st.session_state.current_role = "all_employees"

if "feedback_recorded" not in st.session_state:
    st.session_state.feedback_recorded = {}

# Active session shortcut references
current_session = st.session_state.sessions[st.session_state.active_session_name]
messages = current_session["messages"]
chat_history = current_session["chat_history"]

# =============================================================================
# HELPER FUNCTIONS: EXPORT & AUDIT LOGGING
# =============================================================================
def export_chat_markdown(msgs: list, role: str) -> str:
    lines = [
        "# 🛡️ DMS Solutions Knowledge Assistant — Chat Transcript",
        f"**User Role:** `{role.upper()}`",
        f"**Exported At:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "\n---\n"
    ]
    for idx, m in enumerate(msgs, 1):
        role_label = "**User** 👤" if m["role"] == "user" else "**Assistant** 🛡️"
        lines.append(f"### Message {idx} ({role_label})")
        lines.append(f"{m['content']}\n")
        if m.get("citations"):
            lines.append("##### 📚 Verified Sources Consulted:")
            for c in m["citations"]:
                lines.append(f"- `[{c.get('department', '').upper()}]` {c.get('filename', '')} — Score: `{c.get('rerank_score', 0):.4f}`")
        if m.get("timings"):
            t = m["timings"]
            lines.append(f"\n*Latency: Total {t.get('total_ms', 0):.0f}ms (Retrieval: {t.get('retrieval_ms', 0):.0f}ms, Gen: {t.get('generation_ms', 0):.0f}ms)*\n")
        lines.append("\n---\n")
    return "\n".join(lines)

def export_chat_json(msgs: list, role: str) -> str:
    payload = {
        "export_metadata": {
            "system": "DMS Solutions Enterprise RBAC Knowledge Assistant",
            "exported_at": datetime.now().isoformat(),
            "role": role,
            "total_messages": len(msgs)
        },
        "messages": msgs
    }
    return json.dumps(payload, indent=2)

def record_feedback(msg_id: str, rating: str, query: str, answer: str, citations: list, timings: dict, role: str):
    entry = {
        "timestamp": datetime.now().isoformat(),
        "message_id": msg_id,
        "role": role,
        "rating": rating,
        "query": query,
        "answer": answer,
        "citations": citations,
        "timings": timings
    }
    try:
        with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        st.session_state.feedback_recorded[msg_id] = rating
    except Exception as e:
        st.error(f"Failed to record feedback: {e}")

# =============================================================================
# SIDEBAR: ROLE SELECTION, MULTI-SESSION, UPLOAD & EXPORTS
# =============================================================================
with st.sidebar:
    st.image("https://img.icons8.com/color/96/shield.png", width=64)
    st.title("Access Control")
    st.markdown("Select an employee role to simulate departmental permission boundaries:")

    role_options = {
        "all_employees": "👤 All Employees (Public / Handbook)",
        "engineering": "💻 Engineering (Arch, CI/CD, APIs)",
        "hr": "👥 Human Resources (Comp, PIP, Policy)",
        "finance": "📊 Finance (Budgets, Vendor, Travel)",
        "management": "👔 Management (Exec, M&A, Strategy)",
        "admin": "👑 Administrator (Unrestricted 100%)"
    }

    selected_role_key = st.selectbox(
        "Current Employee Role",
        options=list(role_options.keys()),
        format_func=lambda k: role_options[k],
        index=list(role_options.keys()).index(st.session_state.current_role)
    )

    if selected_role_key != st.session_state.current_role:
        st.session_state.current_role = selected_role_key
        st.toast(f"Switched role to: {selected_role_key.upper()}", icon="🔄")

    # Display Active Permissions
    allowed_tiers = RBACManager.get_allowed_categories(st.session_state.current_role)
    tier_display = "ALL CATEGORIES" if RBACManager.is_admin(st.session_state.current_role) else ", ".join(t.upper() for t in allowed_tiers)

    st.markdown(f"""
    **Active Role:** <span class="role-badge">{st.session_state.current_role.upper()}</span>  
    **Authorized Tiers:**  
    `{tier_display}`  
    <br>
    <span class="sec-badge">🔒 Strict RBAC Enforced</span>
    """, unsafe_allow_html=True)

    st.divider()

    # 1. Multi-Session Thread Management
    st.markdown("### 💬 Chat Sessions")
    session_names = list(st.session_state.sessions.keys())
    active_idx = session_names.index(st.session_state.active_session_name) if st.session_state.active_session_name in session_names else 0

    chosen_session = st.selectbox(
        "Active Thread",
        options=session_names,
        index=active_idx,
        label_visibility="collapsed"
    )

    if chosen_session != st.session_state.active_session_name:
        st.session_state.active_session_name = chosen_session
        st.rerun()

    c_sess1, c_sess2 = st.columns(2)
    with c_sess1:
        if st.button("➕ New Chat", use_container_width=True):
            new_thread_num = len(st.session_state.sessions) + 1
            new_thread_name = f"Thread {new_thread_num}"
            st.session_state.sessions[new_thread_name] = {
                "messages": [],
                "chat_history": [],
                "created_at": datetime.now().strftime("%H:%M:%S")
            }
            st.session_state.active_session_name = new_thread_name
            st.rerun()

    with c_sess2:
        if st.button("🗑️ Delete Chat", use_container_width=True, disabled=len(st.session_state.sessions) <= 1):
            del st.session_state.sessions[st.session_state.active_session_name]
            st.session_state.active_session_name = list(st.session_state.sessions.keys())[0]
            st.rerun()

    st.divider()

    # 2. Admin Document Hub (Only visible to Admin role)
    if RBACManager.is_admin(st.session_state.current_role):
        with st.expander("📤 Admin Document Hub", expanded=False):
            st.caption("Upload company documents directly into a departmental category. The system automatically computes chunk hashes and updates vector & keyword indices incrementally.")
            target_dept = st.selectbox(
                "Target Category Tier",
                options=["public", "engineering", "hr", "finance", "management"],
                key="admin_target_dept"
            )
            uploaded_file = st.file_uploader(
                "Upload Document",
                type=["pdf", "docx", "txt"],
                key="admin_file_upload"
            )
            if uploaded_file and st.button("🚀 Upload & Ingest into ChromaDB", use_container_width=True):
                with st.spinner(f"Ingesting '{uploaded_file.name}' into [{target_dept.upper()}] tier..."):
                    target_dir = os.path.join(current_dir, "data", target_dept)
                    os.makedirs(target_dir, exist_ok=True)
                    dest_path = os.path.join(target_dir, uploaded_file.name)
                    
                    with open(dest_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())

                    # Trigger incremental ingestion
                    sync_res = sync_incremental_ingestion(
                        docs_path=os.path.join(current_dir, "data"),
                        persist_directory=os.path.join(current_dir, "chroma_db")
                    )

                    # Reload in-memory pipeline corpus & BM25 indices
                    pipeline.reload_corpus()
                    
                    added_chunks = sync_res.get("total_new_chunks", 0)
                    st.success(f"Successfully indexed '{uploaded_file.name}' ({added_chunks} chunks added)!")
                    time.sleep(1.5)
                    st.rerun()

        st.divider()

    # 3. Chat Transcript Export Options
    st.markdown("### 📥 Export Conversation")
    c_exp1, c_exp2 = st.columns(2)
    has_msgs = len(messages) > 0

    with c_exp1:
        md_content = export_chat_markdown(messages, st.session_state.current_role)
        st.download_button(
            "Markdown (.md)",
            data=md_content,
            file_name=f"chat_transcript_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
            mime="text/markdown",
            use_container_width=True,
            disabled=not has_msgs
        )

    with c_exp2:
        json_content = export_chat_json(messages, st.session_state.current_role)
        st.download_button(
            "JSON (.json)",
            data=json_content,
            file_name=f"chat_transcript_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True,
            disabled=not has_msgs
        )

    st.divider()

    # 4. Retrieval Diagnostics Toggle
    show_diagnostics = st.toggle("Show Retrieval Diagnostics", value=True, help="Display latency metrics, candidate pool size, and rerank scores.")

    st.divider()

    # 5. Quick Sample Queries for Current Role
    st.markdown("### 💡 Sample Questions")
    sample_queries = {
        "all_employees": [
            "How many days of paid vacation do full-time employees receive?",
            "What are the official company holidays observed for 2026?",
            "What is the company's remote and hybrid work schedule?"
        ],
        "engineering": [
            "What is our backend microservice topology, Kafka retention, and database replication?",
            "What token auth and secret rotation policy is required for APIs?",
            "What are the base salary bands for Level 4 Staff Engineers? (Test RBAC Block)"
        ],
        "hr": [
            "What are the base salary bands and RSU grants for Level 4 Staff Engineers?",
            "What is the formal procedure for Performance Improvement Plans (PIP)?",
            "What is the total AWS cloud budget for Q3? (Test RBAC Block)"
        ],
        "finance": [
            "What is our annual AWS EDP spend commitment and enterprise discount rate?",
            "What are the approved Q3 budget allocations across departments?",
            "What are the Project Titan M&A acquisition terms? (Test RBAC Block)"
        ],
        "management": [
            "What are the negotiated cash and stock terms for Project Titan M&A?",
            "What were the key decisions in the 2026 Executive Board minutes?",
            "What is our target timeline for Series C financing and IPO readiness?"
        ],
        "admin": [
            "What are the negotiated cash and stock terms for Project Titan M&A?",
            "What are the salary bands and equity for Level 5 Principal Engineers?",
            "Provide an overview of AWS EDP vendor contracts and discount rates."
        ]
    }

    current_samples = sample_queries.get(st.session_state.current_role, sample_queries["all_employees"])
    for q in current_samples:
        if st.button(q, key=f"sample_{q}", use_container_width=True):
            st.session_state["queued_query"] = q
            st.rerun()

    st.divider()

    if st.button("🧹 Clear Active Chat", use_container_width=True, type="secondary"):
        current_session["messages"] = []
        current_session["chat_history"] = []
        st.rerun()

# =============================================================================
# MAIN INTERFACE: HEADER & CHAT
# =============================================================================
st.markdown('<div class="main-title">🛡️ DMS Solutions — Internal Knowledge Assistant</div>', unsafe_allow_html=True)
st.markdown(f'<div class="sub-title">Role-Based Access Control (RBAC) • Hybrid Dense-Sparse Retrieval • FlashRank Cross-Encoder • Active Thread: <b>{st.session_state.active_session_name}</b></div>', unsafe_allow_html=True)

# Welcome notification if chat is empty
if not messages:
    with st.chat_message("assistant", avatar="🛡️"):
        st.markdown(f"""
        Hello! I am your internal knowledge assistant. You are currently logged in as **`{st.session_state.current_role.upper()}`**.
        
        - **Your Authorized Information Categories:** `{tier_display}`
        - All retrieval queries are strictly filtered at the vector and keyword layers prior to generation to prevent cross-departmental data leakage.
        - You can ask questions, follow up conversationally, or choose a sample prompt from the sidebar.
        """)

# Render historical messages
for idx, msg in enumerate(messages):
    avatar = "👤" if msg["role"] == "user" else "🛡️"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        
        # Display citations if available
        if msg.get("citations") and GroundedGenerator.FALLBACK_REFUSAL not in msg["content"]:
            with st.expander("📚 Verified Source Documents & Confidence", expanded=False):
                for c_idx, c in enumerate(msg["citations"], 1):
                    score_val = c.get("rerank_score", 0.0)
                    st.markdown(
                        f"**{c_idx}. [{c['department'].upper()}] `{c['filename']}`** — Relevance Score: `{score_val:.4f}`"
                    )
                    if c.get("preview"):
                        st.caption(f'"{c["preview"]}..."')

        # Display diagnostics if available and enabled
        if show_diagnostics and msg.get("timings"):
            t = msg["timings"]
            with st.expander("⚡ Retrieval & Reranker Diagnostics", expanded=False):
                c1, c2, c3, c4, c5 = st.columns(5)
                c1.metric("Contextualize", f"{t.get('contextualization_ms', 0):.0f} ms")
                c2.metric("Hybrid Retrieval", f"{t.get('retrieval_ms', 0):.0f} ms")
                c3.metric("FlashRank Rerank", f"{t.get('reranking_ms', 0):.0f} ms")
                c4.metric("LLM Generation", f"{t.get('generation_ms', 0):.0f} ms")
                c5.metric("Total End-to-End", f"{t.get('total_ms', 0):.0f} ms")
                if msg.get("standalone_query"):
                    st.caption(f"**Standalone Query Reformulation:** *\"{msg['standalone_query']}\"*")

        # User Feedback Buttons for Assistant Responses
        if msg["role"] == "assistant" and "⚠️" not in msg["content"]:
            msg_id = msg.get("id", f"msg_{idx}")
            fb_col1, fb_col2, fb_col3 = st.columns([1, 1, 8])
            with fb_col1:
                if st.button("👍", key=f"thumb_up_{msg_id}", help="Accurate and helpful"):
                    user_q = messages[idx - 1]["content"] if idx > 0 else ""
                    record_feedback(msg_id, "thumbs_up", user_q, msg["content"], msg.get("citations", []), msg.get("timings", {}), st.session_state.current_role)
                    st.toast("Thank you! Feedback recorded as helpful.", icon="👍")
            with fb_col2:
                if st.button("👎", key=f"thumb_down_{msg_id}", help="Inaccurate or missing context"):
                    user_q = messages[idx - 1]["content"] if idx > 0 else ""
                    record_feedback(msg_id, "thumbs_down", user_q, msg["content"], msg.get("citations", []), msg.get("timings", {}), st.session_state.current_role)
                    st.toast("Feedback logged for review and RAG auditing.", icon="📝")
            with fb_col3:
                if msg_id in st.session_state.feedback_recorded:
                    val = st.session_state.feedback_recorded[msg_id]
                    st.caption(f"✓ Feedback logged ({'Helpful' if val == 'thumbs_up' else 'Needs Review'})")

# =============================================================================
# USER INPUT HANDLING & STREAMING
# =============================================================================
user_input = None

# Check if a query was queued from a sample button
if "queued_query" in st.session_state:
    user_input = st.session_state.pop("queued_query")
else:
    user_input = st.chat_input(f"Ask a question as {st.session_state.current_role.upper()}...")

if user_input:
    # 1. Render and record User Message
    messages.append({"role": "user", "content": user_input, "id": f"usr_{int(time.time()*1000)}"})
    with st.chat_message("user", avatar="👤"):
        st.markdown(user_input)

    # 2. Process query through Unified RAG Pipeline with real-time response streaming
    with st.chat_message("assistant", avatar="🛡️"):
        try:
            with st.spinner("Searching authorized knowledge base and reranking context..."):
                stream_result = pipeline.stream_query(
                    user_query=user_input,
                    chat_history=chat_history,
                    role=st.session_state.current_role,
                    verbose=False
                )

            # Stream the grounded response live token-by-token
            answer_text = st.write_stream(stream_result["stream"])

            # Filter citations for display
            valid_citations = []
            if stream_result.get("citations") and GroundedGenerator.FALLBACK_REFUSAL not in answer_text:
                valid_citations = [c for c in stream_result["citations"] if c.get("rerank_score", 0.0) > 0.01]
                if valid_citations:
                    with st.expander("📚 Verified Source Documents & Confidence", expanded=False):
                        for idx_c, c in enumerate(valid_citations, 1):
                            st.markdown(
                                f"**{idx_c}. [{c['department'].upper()}] `{c['filename']}`** — Relevance Score: `{c['rerank_score']:.4f}`"
                            )
                            if c.get("preview"):
                                st.caption(f'"{c["preview"]}..."')

            # Diagnostics metrics
            if show_diagnostics and stream_result.get("timings"):
                t = stream_result["timings"]
                with st.expander("⚡ Retrieval & Reranker Diagnostics", expanded=False):
                    c1, c2, c3, c4, c5 = st.columns(5)
                    c1.metric("Contextualize", f"{t.get('contextualization_ms', 0):.0f} ms")
                    c2.metric("Hybrid Retrieval", f"{t.get('retrieval_ms', 0):.0f} ms")
                    c3.metric("FlashRank Rerank", f"{t.get('reranking_ms', 0):.0f} ms")
                    c4.metric("LLM Generation", f"{t.get('generation_ms', 0):.0f} ms")
                    c5.metric("Total End-to-End", f"{t.get('total_ms', 0):.0f} ms")
                    if stream_result.get("standalone_query"):
                        st.caption(f"**Standalone Query Reformulation:** *\"{stream_result['standalone_query']}\"*")

            # 3. Update session state
            new_msg_id = f"asst_{int(time.time()*1000)}"
            messages.append({
                "id": new_msg_id,
                "role": "assistant",
                "content": answer_text,
                "citations": valid_citations,
                "timings": stream_result.get("timings"),
                "standalone_query": stream_result.get("standalone_query")
            })

            # Update conversational memory for multi-turn contextualization
            chat_history.append(HumanMessage(content=user_input))
            chat_history.append(AIMessage(content=answer_text))

        except Exception as e:
            err_msg = str(e)
            if "11001" in err_msg or "getaddrinfo" in err_msg or "ConnectError" in err_msg:
                st.error("⚠️ **Network / DNS Connection Error**\n\nUnable to reach `generativelanguage.googleapis.com` ([Errno 11001] getaddrinfo failed). Please verify your internet connection, proxy, or VPN, and try again.")
            else:
                st.error(f"⚠️ **Error generating response:** {e}")
            
            messages.append({
                "id": f"err_{int(time.time()*1000)}",
                "role": "assistant",
                "content": f"⚠️ An error occurred while communicating with the service: {e}",
                "citations": [],
                "timings": None,
                "standalone_query": ""
            })
