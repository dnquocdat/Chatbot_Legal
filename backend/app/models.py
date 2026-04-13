from pydantic import BaseModel, Field
from typing import List, Optional

class ChatRequest(BaseModel):
    question: str
    user_id: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)

class ChatResponse(BaseModel):
    answer: str
    sources: List[str] = []
    confidence: float

class UploadResponse(BaseModel):
    message: str
    filename: str
    status: str

class HealthResponse(BaseModel):
    status: str
    service: str
    vector_db_status: str 