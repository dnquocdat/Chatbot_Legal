from backend.app.services.document_processor import DocumentProcessor
from backend.app.services.vector_store import VectorStoreManager

# 1) xử lý file
dp = DocumentProcessor(
    raw_data_path="backend/data/raw",
    processed_data_path="backend/data/processed"
)
proc = dp.process_document(r"D:\Project\chatbot_legal\backend\data\raw\20250812_202157_điều 8.docx")  # chỉ tên file vì đã set raw_data_path

# 2) map chunks -> documents (QUAN TRỌNG: text là string)
documents = [
    {
        "text": c["text"],
        "filename": proc["filename"],
        "chunk_id": c["chunk_id"],
        "start": c["start_char"],
        "end": c["end_char"],
        "source": proc["processed_file"],
    }
    for c in proc["chunks"]
]

# 3) ingest vào Chroma (chỉ 1 lần, batch nhỏ để nhẹ RAM)
vsm = VectorStoreManager(
    vector_db_path="vector_db",
    collection_name="legal_documents",
    processed_data_path="backend/data/processed",
    batch_size=32,
)

ok = vsm.add_documents(documents)
print("add ok?", ok, vsm.get_collection_info())

# 4) thử search
print("search:", vsm.search_similar("mức phạt", top_k=3))
