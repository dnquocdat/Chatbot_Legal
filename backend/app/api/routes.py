import asyncio
import time
from collections import OrderedDict

from fastapi import APIRouter, HTTPException

from app.models import ChatRequest, ChatResponse, HealthResponse
from app.dependencies import get_vector_store, get_llm_service

router = APIRouter()

# ── Response cache (LRU, TTL-based) ──
_response_cache: OrderedDict = OrderedDict()
_CACHE_MAX_SIZE = 200
_CACHE_TTL_SECONDS = 600  # 10 minutes


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Chat endpoint — uses response cache and runs blocking I/O off the event loop."""
    try:
        vector_store = get_vector_store()
        llm_service = get_llm_service()

        # Check cache first.
        cache_key = f"{request.question}::{request.top_k}"
        cached = _response_cache.get(cache_key)
        if cached and (time.time() - cached["ts"]) < _CACHE_TTL_SECONDS:
            _response_cache.move_to_end(cache_key)
            return cached["data"]

        # Run blocking search + LLM calls in a thread so the event loop stays free.
        search_results = await asyncio.to_thread(
            vector_store.search_similar, request.question, request.top_k
        )

        llm_response = await asyncio.to_thread(
            llm_service.generate_answer, request.question, search_results
        )

        response = ChatResponse(
            answer=llm_response["answer"],
            sources=llm_response["sources"],
            confidence=llm_response["confidence"]
        )

        # Store in cache.
        _response_cache[cache_key] = {"data": response, "ts": time.time()}
        if len(_response_cache) > _CACHE_MAX_SIZE:
            _response_cache.popitem(last=False)

        return response

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý câu hỏi: {str(e)}")

@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    try:
        vector_store = get_vector_store()
        vector_info = vector_store.get_collection_info()
        has_error = bool(vector_info.get("error"))

        return HealthResponse(
            status="healthy",
            service="chatbot-legal-api",
            vector_db_status="healthy" if not has_error else "error"
        )

    except Exception as e:
        return HealthResponse(
            status="unhealthy",
            service="chatbot-legal-api",
            vector_db_status=f"error: {str(e)}"
        )
