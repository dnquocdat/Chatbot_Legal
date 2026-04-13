import json
import os
from pathlib import Path
from datetime import datetime

class MetadataManager:
    """Manage document statistics without repeated filesystem scans."""

    def __init__(self, data_path: str = "data"):
        self.data_path = Path(data_path)
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.metadata_file = self.data_path / "metadata_stats.json"
        
        # Initialize metadata file if it does not exist.
        if not self.metadata_file.exists():
            self._save_metadata({
                "total_documents": 0,
                "total_chunks": 0,
                "last_updated": None
            })
            
    def _load_metadata(self) -> dict:
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {"total_documents": 0, "total_chunks": 0, "last_updated": None}
        return {"total_documents": 0, "total_chunks": 0, "last_updated": None}
        
    def _save_metadata(self, data: dict):
        with open(self.metadata_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def get_stats(self) -> dict:
        return self._load_metadata()

    def update_stats(self, delta_documents: int = 0, delta_chunks: int = 0):
        data = self._load_metadata()
        data["total_documents"] = max(0, data.get("total_documents", 0) + delta_documents)
        data["total_chunks"] = max(0, data.get("total_chunks", 0) + delta_chunks)
        data["last_updated"] = datetime.now().isoformat()
        self._save_metadata(data)

    def sync_from_directory(self, raw_dir: str, chunks_count: int):
        """Rebuild statistics from raw directory state."""
        raw_path = Path(raw_dir)
        total_documents = len(list(raw_path.glob("*.docx"))) if raw_path.exists() else 0
        
        last_updated = None
        if total_documents > 0:
            files = list(raw_path.glob("*.docx"))
            last_updated = datetime.fromtimestamp(max(f.stat().st_mtime for f in files)).isoformat()
            
        data = {
            "total_documents": total_documents,
            "total_chunks": chunks_count,
            "last_updated": last_updated
        }
        self._save_metadata(data)
