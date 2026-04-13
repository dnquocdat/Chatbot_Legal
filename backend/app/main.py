from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router
from app.api.admin_routes import router as admin_router
from dotenv import load_dotenv
import os

load_dotenv()
app = FastAPI(
    title="Chatbot Pháp Luật Giao Thông",
    description="API cho chatbot trả lời câu hỏi về luật giao thông đường bộ",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict origins explicitly in production.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

port = os.getenv("BACKEND_PORT")
host = os.getenv("BACKEND_HOST")

# Include API routes.
app.include_router(router, prefix="/api")
app.include_router(admin_router, prefix="/api")

@app.get("/")
async def root():
    return {"message": "Chatbot Pháp Luật Giao Thông API"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "chatbot-legal-api"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host, port) 