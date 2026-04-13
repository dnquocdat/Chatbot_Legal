from backend.app.services.document_processor import DocumentProcessor
from backend.app.services.vector_store import VectorStoreManager

# 1) Process one source file.
dp = DocumentProcessor(
    raw_data_path="backend/data/raw",
    processed_data_path="backend/data/processed"
)
proc = dp.process_document(r"D:\Project\chatbot_legal\backend\data\raw\20250812_202157_điều 8.docx")

# 2) Map chunks to vector-store documents.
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

# 3) Ingest to Chroma with small batch size.
vsm = VectorStoreManager(
    vector_db_path="vector_db",
    collection_name="legal_documents",
    processed_data_path="backend/data/processed",
    batch_size=32,
)

ok = vsm.add_documents(documents)
print("add ok?", ok, vsm.get_collection_info())

# 4) Run a quick retrieval check.
print("search:", vsm.search_similar("mức phạt", top_k=3))
