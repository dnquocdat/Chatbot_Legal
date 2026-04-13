"""
Singleton service registry — ensures each heavy service is instantiated only once.

Import accessor functions from this module instead of creating instances
directly in route modules.
"""

from app.services.document_processor import DocumentProcessor
from app.services.vector_store import VectorStoreManager
from app.services.llm_service import LLMService
from app.services.metadata_manager import MetadataManager
from app.services.raw_file_index import RawFileIndexManager

_vector_store: VectorStoreManager | None = None
_document_processor: DocumentProcessor | None = None
_llm_service: LLMService | None = None
_metadata_manager: MetadataManager | None = None
_raw_file_index: RawFileIndexManager | None = None


def get_vector_store() -> VectorStoreManager:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStoreManager()
    return _vector_store


def get_document_processor() -> DocumentProcessor:
    global _document_processor
    if _document_processor is None:
        _document_processor = DocumentProcessor()
    return _document_processor


def get_llm_service() -> LLMService:
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service


def get_metadata_manager() -> MetadataManager:
    global _metadata_manager
    if _metadata_manager is None:
        _metadata_manager = MetadataManager()
    return _metadata_manager


def get_raw_file_index() -> RawFileIndexManager:
    global _raw_file_index
    if _raw_file_index is None:
        _raw_file_index = RawFileIndexManager()
    return _raw_file_index
