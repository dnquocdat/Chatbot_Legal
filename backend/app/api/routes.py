from fastapi import APIRouter, HTTPException

from app.models import ChatRequest, ChatResponse, HealthResponse
from app.services.document_processor import DocumentProcessor
from app.services.vector_store import VectorStoreManager
from app.services.llm_service import LLMService

router = APIRouter()

# Khởi tạo các services
document_processor = DocumentProcessor()
vector_store = VectorStoreManager()
llm_service = LLMService()

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """API endpoint để chat với chatbot"""
    try:
        # Tìm kiếm documents tương tự
        search_results = vector_store.search_similar(request.question, top_k=5)
        
        # Tạo câu trả lời từ LLM
        llm_response = llm_service.generate_answer(request.question, search_results)
        
        return ChatResponse(
            answer=llm_response["answer"],
            sources=llm_response["sources"],
            confidence=llm_response["confidence"]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý câu hỏi: {str(e)}")

@router.get("/health", response_model=HealthResponse)
async def health_check():
    """API endpoint để kiểm tra trạng thái hệ thống"""
    try:
        # Kiểm tra vector store
        vector_info = vector_store.get_collection_info()
        
        return HealthResponse(
            status="healthy",
            service="chatbot-legal-api",
            vector_db_status="healthy" if vector_info.get("index_initialized", False) else "not_initialized"
        )
        
    except Exception as e:
        return HealthResponse(
            status="unhealthy",
            service="chatbot-legal-api",
            vector_db_status=f"error: {str(e)}"
        )
