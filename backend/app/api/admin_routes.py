from fastapi import APIRouter, HTTPException, UploadFile, File

import shutil
from pathlib import Path
from datetime import datetime

from app.models import UploadResponse, HealthResponse
from app.services.document_processor import DocumentProcessor
from app.services.vector_store import VectorStoreManager
from app.services.llm_service import LLMService

router = APIRouter()

# Khởi tạo các services
document_processor = DocumentProcessor()
vector_store = VectorStoreManager()
llm_service = LLMService()


@router.post("/admin/upload", response_model=UploadResponse)
async def admin_upload_document(
    file: UploadFile = File(...)
):
    """API endpoint để admin upload file .docx"""
    try:
        # Kiểm tra file type
        if not file.filename.endswith('.docx'):
            raise HTTPException(status_code=400, detail="Chỉ chấp nhận file .docx")
        
        # Tạo thư mục raw nếu chưa có
        raw_dir = Path("data/raw")
        raw_dir.mkdir(parents=True, exist_ok=True)
        
        # Lưu file với timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{file.filename}"
        file_path = raw_dir / filename
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Xử lý document
        processed_doc = document_processor.process_document(str(file_path))
        
        # Thêm vào vector store
        documents_for_vector = []
        for i, chunk in enumerate(processed_doc["chunks"]):
            documents_for_vector.append({
                "text": chunk,
                "filename": processed_doc["filename"],
                "chunk_id": i,
                "source": str(file_path),
                "upload_date": datetime.now().isoformat()
            })
        
        success = vector_store.add_documents(documents_for_vector)
        
        if not success:
            raise HTTPException(status_code=500, detail="Lỗi khi thêm document vào vector store")
        
        return UploadResponse(
            message=f"Đã upload và xử lý thành công file {filename}",
            filename=filename,
            status="success"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi upload file: {str(e)}")

@router.get("/admin/documents")
async def admin_get_documents():
    """API endpoint để admin lấy danh sách documents"""
    try:
        raw_dir = Path("data/raw")
        documents = []
        
        if raw_dir.exists():
            for file_path in raw_dir.glob("*.docx"):
                stat = file_path.stat()
                documents.append({
                    "filename": file_path.name,
                    "size": stat.st_size,
                    "upload_date": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "path": str(file_path)
                })
        
        return {"documents": documents}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy danh sách documents: {str(e)}")

@router.delete("/admin/documents/{filename}")
async def admin_delete_document(
    filename: str
):
    """API endpoint để admin xóa document"""
    try:
        raw_dir = Path("data/raw")
        file_path = raw_dir / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File không tồn tại")
        
        # Xóa file
        file_path.unlink()
        
        # TODO: Xóa chunks tương ứng khỏi vector store
        # Đây là một tính năng phức tạp cần implement thêm
        
        return {"message": f"Đã xóa file {filename}"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xóa file: {str(e)}")

@router.post("/admin/process-all")
async def admin_process_all_documents():
    """API endpoint để admin xử lý tất cả documents"""
    try:
        results = document_processor.process_all_documents()
        
        total_chunks = 0
        for result in results:
            documents_for_vector = []
            for i, chunk in enumerate(result["chunks"]):
                documents_for_vector.append({
                    "text": chunk,
                    "filename": result["filename"],
                    "chunk_id": i,
                    "source": result["processed_file"]
                })
            
            success = vector_store.add_documents(documents_for_vector)
            if success:
                total_chunks += len(result["chunks"])
        
        return {
            "message": "Đã xử lý tất cả documents",
            "processed_files": len(results),
            "total_chunks": total_chunks
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý documents: {str(e)}")

@router.get("/admin/stats")
async def admin_get_stats():
    """API endpoint để admin lấy thống kê"""
    try:
        # Thống kê documents
        raw_dir = Path("data/raw")
        total_documents = len(list(raw_dir.glob("*.docx"))) if raw_dir.exists() else 0
        
        # Thống kê vector store
        vector_info = vector_store.get_collection_info()
        total_chunks = vector_info.get("count", 0)
        
        # Thời gian cập nhật cuối
        last_updated = None
        if raw_dir.exists():
            files = list(raw_dir.glob("*.docx"))
            if files:
                last_updated = datetime.fromtimestamp(max(f.stat().st_mtime for f in files)).isoformat()
        
        return {
            "totalDocuments": total_documents,
            "totalChunks": total_chunks,
            "lastUpdated": last_updated,
            "vectorDbStatus": "healthy" if vector_info.get("index_initialized", False) else "not_initialized"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy thống kê: {str(e)}")

@router.get("/admin/health", response_model=HealthResponse)
async def admin_health_check():
    """API endpoint để admin kiểm tra trạng thái hệ thống"""
    try:
        # Kiểm tra vector store
        vector_info = vector_store.get_collection_info()
        
        # Kiểm tra thư mục data
        raw_dir = Path("data/raw")
        data_status = "healthy" if raw_dir.exists() else "not_found"
        
        return HealthResponse(
            status="healthy",
            service="chatbot-legal-admin-api",
            vector_db_status="healthy" if vector_info.get("index_initialized", False) else "not_initialized",
            data_status=data_status
        )
        
    except Exception as e:
        return HealthResponse(
            status="unhealthy",
            service="chatbot-legal-admin-api",
            error=str(e)
        )
