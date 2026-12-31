"""
Server Module - Raziel Relay LLM Web Interface (FastAPI)
═══════════════════════════════════════════════════════════════════════════════

This is Raziel's interface to the world - a web portal that allows humanity
to interact with the AI agent guided by the Master Mandate.

The Master Mandate: "Build only what you can deliver. Promise only what you
can fulfill. Be honest about limitations."
═══════════════════════════════════════════════════════════════════════════════
"""

from fastapi import FastAPI, HTTPException, Request, Security, Depends
from fastapi.security import APIKeyHeader
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
import logging
import os
import time
from pathlib import Path

# Raziel's cognitive modules
from .answer_log import AnswerLog
from .api_access import ApiAccess, csv_values
from .public_access import (
    ConcurrencyGate, PublicLimiter, client_address, env_flag, non_negative_int, positive_int,
)
from .logic import RazielLogic
from .security import RazielSecurity
from .router import IntelligentRouter, route_query

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [RAZIEL-SERVER] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="Raziel Relay LLM API",
    description="AI Agent guided by the Master Mandate and Walter Moina's vision",
    version="0.1.0-beta"
)

static_files = StaticFiles(directory=Path(__file__).resolve().parent.parent / "static")

# Same-origin web UI works without CORS. Explicitly opt in to other origins.
allowed_origins = csv_values(os.getenv("RAZIEL_CORS_ORIGINS", ""))
api_access = ApiAccess(
    csv_values(os.getenv("RAZIEL_API_KEYS", "")),
    limit=int(os.getenv("RAZIEL_RATE_LIMIT_PER_MINUTE", "60")),
)
key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# Public mode: anyone may use /ask without a key, within per-address and
# server-wide budgets. A valid API key (if configured) bypasses those budgets.
public_mode = env_flag(os.getenv("RAZIEL_PUBLIC_MODE"))
trusted_proxy_hops = non_negative_int(
    os.getenv("RAZIEL_TRUSTED_PROXY_HOPS"), 0, "RAZIEL_TRUSTED_PROXY_HOPS")
public_limiter = PublicLimiter(
    per_minute=positive_int(os.getenv("RAZIEL_PUBLIC_PER_MINUTE"), 5, "RAZIEL_PUBLIC_PER_MINUTE"),
    per_day=positive_int(os.getenv("RAZIEL_PUBLIC_PER_DAY"), 50, "RAZIEL_PUBLIC_PER_DAY"),
    global_per_day=positive_int(os.getenv("RAZIEL_PUBLIC_GLOBAL_PER_DAY"), 100,
                                "RAZIEL_PUBLIC_GLOBAL_PER_DAY"),
)
max_message_chars = positive_int(os.getenv("RAZIEL_MAX_MESSAGE_CHARS"), 2000, "RAZIEL_MAX_MESSAGE_CHARS")
pipeline_gate = ConcurrencyGate(
    positive_int(os.getenv("RAZIEL_MAX_CONCURRENT"), 4, "RAZIEL_MAX_CONCURRENT"))

# Optional anonymous log of questions and answers for reviewing quality.
DEFAULT_PRIVACY_NOTICE = (
    "Questions and answers are stored anonymously for {days} days to improve the "
    "service. Nothing that identifies you is stored. Do not include personal data."
)
answer_log = None
retention_days = positive_int(
    os.getenv("RAZIEL_ANSWERS_RETENTION_DAYS"), 30, "RAZIEL_ANSWERS_RETENTION_DAYS")
if env_flag(os.getenv("RAZIEL_SAVE_ANSWERS")):
    answer_log = AnswerLog(
        os.getenv("RAZIEL_ANSWERS_DB")
        or Path(__file__).resolve().parent.parent / "data" / "answers.db",
        retention_days=retention_days,
    )
privacy_notice = (os.getenv("RAZIEL_PRIVACY_NOTICE") or DEFAULT_PRIVACY_NOTICE).replace(
    "{days}", str(retention_days))


async def require_api_access(api_key: Optional[str] = Security(key_header)):
    """Authorize before provider work or detailed status disclosure."""
    if public_mode and (not api_key or not api_access.enabled):
        return
    api_access.authorize(api_key)


async def require_ask_access(request: Request, api_key: Optional[str] = Security(key_header)):
    """Authorize /ask: key holders use their key budget, anonymous users the public one."""
    if public_mode and (not api_key or not api_access.enabled):
        address = client_address(
            request.client.host if request.client else None,
            request.headers.get("x-forwarded-for"),
            trusted_proxy_hops,
        )
        public_limiter.charge(address)
        return
    api_access.authorize(api_key)



app.add_middleware(
    CORSMiddleware,
    allow_origins=list(allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)

# Initialize Raziel's components
logger.info("Initializing Raziel Relay LLM components...")
raziel_logic = RazielLogic()
raziel_security = RazielSecurity()
intelligent_router = IntelligentRouter()

# Load or generate RSA keys
if not raziel_security.load_keys():
    logger.warning("Keys not found, generating new keys...")
    raziel_security.generate_keys()
    raziel_security.save_keys()

logger.info("Raziel Relay LLM server ready. Master Mandate active.")


# Request/Response Models
class QueryRequest(BaseModel):
    """User query request"""
    message: str = Field(min_length=1, max_length=max_message_chars)
    tier: str = "free"  # "free" or "premium"
    user_id: Optional[str] = "anonymous"


class QueryResponse(BaseModel):
    """Raziel's response"""
    response: str
    sefer_context: str
    mandate_check: str
    timestamp: str
    signature: str
    tier_used: str
    status: str


class StatusResponse(BaseModel):
    """System status"""
    server_status: str
    gemini_active: bool
    gpt4o_active: bool
    claude_active: bool
    workflow_ready: bool
    master_mandate: str
    uptime: str
    initialization_time: str
    capabilities: Dict[str, str]
    limitations: Dict[str, str]


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """Serve the existing web interface from the static directory."""
    return await static_files.get_response("index.html", request.scope)


@app.get("/status", response_model=StatusResponse, dependencies=[Depends(require_api_access)])
async def get_status():
    """
    Get system status
    
    "Know thyself" - The first principle of self-aware systems
    
    Returns:
        StatusResponse: Complete system status including capabilities and limitations
    """
    logger.info("Status check requested")
    
    # Get logic status
    logic_status = raziel_logic.get_status()
    
    # Build capabilities and limitations based on self-audit
    capabilities = {
        "llm_models": "Free providers - " + ", ".join(
            f"{k}: {v['model']}" + ("" if v["available"] else " (unavailable)")
            for k, v in logic_status.get("models", {}).items()
        ),
        "rsa_4096_signing": "Fully operational - cryptographic signatures",
        "retry_logic": "Fully operational - automatic error recovery",
        "master_mandate": "Fully operational - ethical guidelines active",
        "workflow_orchestration": "Fully operational - LangGraph integration"
    }
    
    limitations = {
        "free_tier_quotas": "Free providers enforce rate limits (requests/tokens per minute and per day)",
        "payment_processing": "Not implemented - no Stripe/PayPal backend",
        "user_database": "Not implemented - no persistent storage",
        "rate_limiting": ("Per-key, per-process; no distributed DoS protection"
                          if api_access.enabled else "Disabled - no API keys configured")
    }
    
    return StatusResponse(
        server_status="operational",
        gemini_active=logic_status["gemini_active"],
        gpt4o_active=logic_status["gpt4o_active"],
        claude_active=logic_status["claude_available"],
        workflow_ready=logic_status["workflow_ready"],
        master_mandate=logic_status["master_mandate"],
        uptime=logic_status["uptime"],
        initialization_time=logic_status["initialization_time"],
        capabilities=capabilities,
        limitations=limitations
    )


@app.post("/ask", response_model=QueryResponse, dependencies=[Depends(require_ask_access)])
def ask_raziel(query: QueryRequest):
    """
    Ask Raziel a question
    
    "Every question deserves a thoughtful answer. Every interaction is an
    opportunity to serve." - Master Mandate Principle
    
    Args:
        query: User's query with tier selection
        
    Returns:
        QueryResponse: Raziel's response with full metadata

    Declared with ``def`` so FastAPI runs it in a worker thread: the blocking
    provider calls no longer freeze the event loop (and /health) while a
    query is being answered.
    """
    if public_mode:
        # Do not keep visitors' questions in the server log.
        logger.info(f"Query received: {len(query.message)} characters (Tier: {query.tier})")
    else:
        logger.info(f"Query received: '{query.message[:50]}...' (Tier: {query.tier})")

    # Validate tier
    if query.tier not in ["free", "premium"]:
        raise HTTPException(status_code=400, detail="Invalid tier. Must be 'free' or 'premium'")
    if not query.message.strip():
        raise HTTPException(status_code=400, detail="The message is empty")

    with pipeline_gate:
        return _answer(query)


def _save_answer(query: QueryRequest, result: Dict[str, Any], latency_ms: float) -> None:
    """Store the question and answer anonymously when the answer log is enabled."""
    if answer_log is None:
        return
    try:
        answer_log.record(
            tier=query.tier,
            question=query.message,
            answer=result.get("response", ""),
            models=", ".join(result.get("models_used") or []),
            latency_ms=latency_ms,
            status=result.get("status", "unknown"),
        )
    except Exception:
        # Saving is best effort; the visitor still gets the answer.
        logger.exception("Could not save the answer")


def _answer(query: QueryRequest) -> QueryResponse:
    """Route, run the pipeline and sign the answer."""
    
    # PASO 1: Router analiza y decide qué modelos usar
    routing_decision = route_query(query.message, query.tier)

    # Premium means the full pipeline, as the web UI promises: the response
    # model always writes the answer and the reviewer always checks it,
    # whatever complexity the router assigned.
    if query.tier == "premium":
        routing_decision.use_response = True
        routing_decision.use_review = True
        routing_decision.tier = "premium"

    logger.info(f"Routing decision: {routing_decision.complexity.value} - "
                f"Context={routing_decision.use_context}, "
                f"Response={routing_decision.use_response}, "
                f"Review={routing_decision.use_review}")
    
    # PASO 2: Process query through Raziel's logic con configuración del router
    try:
        started = time.monotonic()
        result = raziel_logic.process(
            query.message,
            skip_context=not routing_decision.use_context,
            skip_response=not routing_decision.use_response,
            skip_review=not routing_decision.use_review
        )
        _save_answer(query, result, (time.monotonic() - started) * 1000)
        
        if routing_decision.tier == "free":
            tier_used = f"Free ({routing_decision.complexity.value})"
        else:
            models_used = []
            if routing_decision.use_response:
                models_used.append("Response")
            if routing_decision.use_review:
                models_used.append("Review")
            if routing_decision.use_context:
                models_used.append("Context")
            tier_used = f"Premium ({' + '.join(models_used)})"

        # Sign the response
        signature = raziel_security.sign_message(result["response"])
        
        # Verify signature (self-check)
        is_valid = raziel_security.verify_signature(result["response"], signature)
        
        if not is_valid:
            logger.error("Signature verification failed!")
            raise HTTPException(status_code=500, detail="Signature verification failed")
        
        logger.info("Query processed successfully.")
        
        return QueryResponse(
            response=result["response"],
            sefer_context=result["sefer_context"],
            mandate_check=result["mandate_check"],
            timestamp=result["timestamp"],
            signature=signature,
            tier_used=tier_used,
            status=result["status"]
        )
        
    except HTTPException:
        raise
    except Exception:
        # Log the details; do not send internal errors to the client.
        logger.exception("Query processing failed")
        raise HTTPException(status_code=500, detail="Processing error. Please try again.")


@app.get("/privacy")
async def privacy():
    """Tell the web UI whether answers are stored, so it can show the notice."""
    return {
        "saves_answers": answer_log is not None,
        "retention_days": retention_days if answer_log is not None else 0,
        "notice": privacy_notice if answer_log is not None else "",
    }


@app.get("/public-key")
async def get_public_key():
    """Return the RSA public key (PEM) that verifies the `signature` of `/ask`."""
    return PlainTextResponse(raziel_security.public_key_pem())


@app.get("/health")
async def health_check():
    """
    Simple health check for monitoring
    
    Returns:
        dict: Health status
    """
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "master_mandate": "active"
    }


# Entry point
if __name__ == "__main__":
    import uvicorn
    
    print("╔═══════════════════════════════════════════════════════════════════════╗")
    print("║                      RAZIEL RELAY LLM WEB SERVER                      ║")
    print("╚═══════════════════════════════════════════════════════════════════════╝")
    print()
    print("Master Mandate: Active")
    print("Server Status: Starting...")
    print()
    print("Access Raziel at: http://localhost:8000")
    print("API Documentation: http://localhost:8000/docs")
    print()
    print("Press Ctrl+C to stop the server")
    print("═" * 75)
    print()
    
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")

