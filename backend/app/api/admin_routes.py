from fastapi import APIRouter, HTTPException, UploadFile, File, BackgroundTasks

import logging
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime

from app.models import UploadResponse, HealthResponse
from app.dependencies import (
    get_document_processor,
    get_vector_store,
    get_llm_service,
    get_metadata_manager,
    get_raw_file_index,
)

router = APIRouter()
logger = logging.getLogger(__name__)


def process_upload_task(file_path: str, filename: str, job_id: int):
    """Run document processing and indexing in the background."""
    document_processor = get_document_processor()
    vector_store = get_vector_store()
    metadata_manager = get_metadata_manager()
    raw_file_index = get_raw_file_index()

    try:
        raw_file_index.mark_processing(filename)
        processed_doc = document_processor.process_document(file_path)

        vector_store.add_lexical_cache(processed_doc["processed_file"])

        documents_for_vector = []
        for i, chunk in enumerate(processed_doc["chunks"]):
            # Keep backward compatibility for chunk payload shape.
            chunk_text = chunk["text"] if isinstance(chunk, dict) else chunk
            documents_for_vector.append({
                "text": chunk_text,
                "filename": processed_doc["filename"],
                "chunk_id": i,
                "source": str(file_path),
                "upload_date": datetime.now().isoformat()
            })
        
        success = vector_store.add_documents(documents_for_vector)
        
        if success:
            metadata_manager.update_stats(delta_documents=1, delta_chunks=len(documents_for_vector))
            raw_file_index.mark_indexed(
                filename=filename,
                processed_path=processed_doc["processed_file"],
                chunks=processed_doc["chunks"],
            )
            raw_file_index.finish_job(job_id, "success")
        else:
            msg = f"Vector store add_documents failed for {filename}"
            raw_file_index.mark_error(filename, msg)
            raw_file_index.finish_job(job_id, "error", msg)
            
    except Exception as e:
        err = str(e)
        raw_file_index.mark_error(filename, err)
        raw_file_index.finish_job(job_id, "error", err)
        print(f"Error processing background task for {filename}: {err}")

@router.post("/admin/upload", response_model=UploadResponse)
async def admin_upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """Upload a .docx file and process it in the background."""
    raw_file_index = get_raw_file_index()

    try:
        if not file.filename.endswith('.docx'):
            raise HTTPException(status_code=400, detail="Chỉ chấp nhận file .docx")

        raw_dir = Path("data/raw")
        raw_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{file.filename}"
        file_path = raw_dir / filename
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_file_index.ensure_file_record(filename, str(file_path))
        job_id = raw_file_index.start_job(filename)
        background_tasks.add_task(process_upload_task, str(file_path), filename, job_id)
        
        return UploadResponse(
            message=f"Đã upload thành công file {filename}, đang xử lý ngầm (indexing...)",
            filename=filename,
            status="success"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi upload file: {str(e)}")

@router.get("/admin/documents")
async def admin_get_documents():
    """Return the uploaded document list."""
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
    """Delete a document and clean indexed artifacts."""
    vector_store = get_vector_store()
    metadata_manager = get_metadata_manager()
    raw_file_index = get_raw_file_index()

    try:
        raw_dir = Path("data/raw")
        file_path = raw_dir / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File không tồn tại")

        record = raw_file_index.get_file_record(filename)
        file_stem = Path(filename).stem

        vector_store.delete_documents_by_filename(file_stem)
        vector_store.remove_lexical_cache_for_filename(file_stem)

        # Best-effort cleanup for derived artifacts.
        if record and record.get("processed_path"):
            try:
                processed_path = Path(str(record["processed_path"]))
                if processed_path.exists():
                    processed_path.unlink()

                if processed_path.name.endswith("_processed.txt"):
                    chunks_file = processed_path.with_name(
                        processed_path.name.replace("_processed.txt", "_chunks.json")
                    )
                    if chunks_file.exists():
                        chunks_file.unlink()
            except Exception as cleanup_err:
                logger.warning("Derived artifact cleanup failed for %s: %s", filename, cleanup_err)

        file_path.unlink()

        chunk_total = int(record.get("total_chunks", 0)) if record else 0
        metadata_manager.update_stats(delta_documents=-1, delta_chunks=-chunk_total)
        raw_file_index.delete_file(filename)
        
        return {"message": f"Đã xóa file {filename}"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xóa file: {str(e)}")


def _index_single_result(result: dict) -> dict:
    """Index a single processed document result — designed for thread-pool execution."""
    vector_store = get_vector_store()
    raw_file_index = get_raw_file_index()

    documents_for_vector = []
    for i, chunk in enumerate(result["chunks"]):
        chunk_text = chunk["text"] if isinstance(chunk, dict) else chunk
        documents_for_vector.append({
            "text": chunk_text,
            "filename": result["filename"],
            "chunk_id": i,
            "source": result["processed_file"]
        })

    success = vector_store.add_documents(documents_for_vector)
    if success:
        source_path = str(Path("data/raw") / f"{result['filename']}.docx")
        raw_file_index.ensure_file_record(result["filename"], source_path)
        raw_file_index.mark_indexed(
            filename=result["filename"],
            processed_path=result["processed_file"],
            chunks=result["chunks"],
        )
        return {"filename": result["filename"], "chunks": len(result["chunks"]), "ok": True}
    else:
        raw_file_index.mark_error(result["filename"], "Vector store add_documents failed")
        return {"filename": result["filename"], "chunks": 0, "ok": False}


def process_all_task():
    """Re-process and re-index every document, using a thread pool for indexing."""
    document_processor = get_document_processor()
    vector_store = get_vector_store()
    metadata_manager = get_metadata_manager()

    try:
        results = document_processor.process_all_documents()
        
        vector_store.lexical_cache.clear()
        for result in results:
            vector_store.add_lexical_cache(result["processed_file"])
        
        total_chunks = 0

        # Index documents in parallel (I/O-bound: embedding + ChromaDB writes).
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {executor.submit(_index_single_result, r): r for r in results}
            for future in as_completed(futures):
                try:
                    info = future.result()
                    if info["ok"]:
                        total_chunks += info["chunks"]
                except Exception as exc:
                    filename = futures[future].get("filename", "unknown")
                    logger.error("Indexing failed for %s: %s", filename, exc)

        metadata_manager.sync_from_directory("data/raw", total_chunks)
    except Exception as e:
        print(f"Error in process_all_task: {e}")

@router.post("/admin/process-all")
async def admin_process_all_documents(background_tasks: BackgroundTasks):
    """Re-process all documents in the background."""
    try:
        background_tasks.add_task(process_all_task)
        
        return {
            "message": "Bắt đầu xử lý lại toàn bộ documents dưới dạng Background Task. Vui lòng kiểm tra lại sau ít phút.",
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi bắt đầu xử lý documents: {str(e)}")

@router.get("/admin/stats")
async def admin_get_stats():
    """Return aggregated statistics."""
    vector_store = get_vector_store()
    metadata_manager = get_metadata_manager()
    raw_file_index = get_raw_file_index()

    try:
        stats = metadata_manager.get_stats()

        vector_info = vector_store.get_collection_info()
        vector_error = vector_info.get("error", None)
        index_health = raw_file_index.get_index_health()

        return {
            "totalDocuments": stats.get("total_documents", 0),
            "totalChunks": stats.get("total_chunks", 0),
            "lastUpdated": stats.get("last_updated", None),
            "vectorDbStatus": "healthy" if not vector_error else "error",
            "indexHealth": index_health,
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy thống kê: {str(e)}")


@router.get("/admin/index-health")
async def admin_get_index_health():
    """Return index health from the SQLite raw file index."""
    raw_file_index = get_raw_file_index()

    try:
        return raw_file_index.get_index_health()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy trạng thái index: {str(e)}")

@router.get("/admin/health", response_model=HealthResponse)
async def admin_health_check():
    """Health check endpoint for admin features."""
    vector_store = get_vector_store()

    try:
        vector_info = vector_store.get_collection_info()
        vector_error = vector_info.get("error", None)
        
        raw_dir = Path("data/raw")
        data_status = "healthy" if raw_dir.exists() else "not_found"
        
        return HealthResponse(
            status="healthy",
            service="chatbot-legal-admin-api",
            vector_db_status="healthy" if not vector_error else "error",
            data_status=data_status
        )
        
    except Exception as e:
        return HealthResponse(
            status="unhealthy",
            service="chatbot-legal-admin-api",
            error=str(e)
        )
