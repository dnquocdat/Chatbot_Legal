import functools
import inspect
import re
import time
import unicodedata as _ud
from pathlib import Path
from typing import List, Dict, Tuple

import chromadb
from llama_index.embeddings.huggingface import HuggingFaceEmbedding


def slugify(s: str) -> str:
    """Create an OS-safe identifier by replacing spaces and special chars."""
    s = s.strip()
    s = re.sub(r'\s+', '_', s)
    s = re.sub(r'[^a-zA-Z0-9_\-]+', '_', s)
    return s


class VectorStoreManager:
    """Manage ChromaDB storage and lexical/semantic retrieval."""

    def __init__(
        self,
        vector_db_path: str = "vector_db",
        collection_name: str = "legal_documents",
        processed_data_path: str = "data/processed",
        batch_size: int = 64,
    ):
        """Initialize Chroma client, collection, and embedding model."""
        self.vector_db_path = Path(vector_db_path)
        self.vector_db_path.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.processed_data_path = Path(processed_data_path)
        self.processed_data_path.mkdir(parents=True, exist_ok=True)
        self.batch_size = max(8, batch_size)

        self.chroma_client = chromadb.PersistentClient(path=str(self.vector_db_path))
        try:
            self.collection = self.chroma_client.get_collection(name=self.collection_name)
        except Exception:
            self.collection = self.chroma_client.create_collection(name=self.collection_name)

        self.embed_model = HuggingFaceEmbedding(model_name="sentence-transformers/all-MiniLM-L6-v2")
        
        self.lexical_cache = {}
        self.lexical_cache_mtimes: Dict[str, float] = {}
        self.query_embedding_cache: Dict[str, Tuple[float, List[float]]] = {}
        self.query_embedding_cache_ttl_seconds = 300
        self.query_embedding_cache_max_size = 512
        self._last_cache_refresh: float = 0.0
        self._cache_refresh_interval: float = 30.0
        self._load_lexical_cache()

    def _load_lexical_cache(self):
        """Load lexical data into memory to avoid repeated disk reads."""
        self.lexical_cache.clear()
        self.lexical_cache_mtimes.clear()
        if not self.processed_data_path.exists():
            return
        
        for processed_file in self.processed_data_path.glob("*_processed.txt"):
            try:
                text = processed_file.read_text(encoding='utf-8')
                key = str(processed_file)
                self.lexical_cache[str(processed_file)] = {
                    'text': text,
                    'text_no_acc': self._remove_accents(text),
                    'filename': processed_file.stem.replace("_processed", ""),
                    'filepath': str(processed_file)
                }
                self.lexical_cache_mtimes[key] = processed_file.stat().st_mtime
            except Exception:
                pass

    def add_lexical_cache(self, processed_file_path: str):
        """Update one processed file in lexical cache."""
        p = Path(processed_file_path)
        if p.exists():
            try:
                text = p.read_text(encoding='utf-8')
                key = str(p)
                self.lexical_cache[key] = {
                    'text': text,
                    'text_no_acc': self._remove_accents(text),
                    'filename': p.stem.replace("_processed", ""),
                    'filepath': str(p)
                }
                self.lexical_cache_mtimes[key] = p.stat().st_mtime
            except Exception:
                pass

    def _refresh_lexical_cache_if_needed(self) -> None:
        """Refresh cache entries if processed files changed on disk (throttled)."""
        now = time.time()
        if now - self._last_cache_refresh < self._cache_refresh_interval:
            return
        self._last_cache_refresh = now

        if not self.processed_data_path.exists():
            return

        existing = {str(p): p for p in self.processed_data_path.glob("*_processed.txt")}

        removed = [k for k in self.lexical_cache.keys() if k not in existing]
        for key in removed:
            self.lexical_cache.pop(key, None)
            self.lexical_cache_mtimes.pop(key, None)

        for key, path_obj in existing.items():
            try:
                new_mtime = path_obj.stat().st_mtime
            except Exception:
                continue

            old_mtime = self.lexical_cache_mtimes.get(key)
            if old_mtime is None or old_mtime != new_mtime:
                self.add_lexical_cache(key)

    def _get_query_embedding(self, query: str) -> List[float]:
        """Return cached query embedding when available."""
        now = time.time()
        cached = self.query_embedding_cache.get(query)
        if cached and now - cached[0] <= self.query_embedding_cache_ttl_seconds:
            return cached[1]

        q_emb = self.embed_model.get_query_embedding(query)
        self.query_embedding_cache[query] = (now, q_emb)

        if len(self.query_embedding_cache) > self.query_embedding_cache_max_size:
            oldest_key = min(self.query_embedding_cache.items(), key=lambda item: item[1][0])[0]
            self.query_embedding_cache.pop(oldest_key, None)

        return q_emb

    def add_documents(self, documents: List[Dict[str, object]], strict: bool = False) -> bool:
        """
        Add chunked documents to ChromaDB.

        Input:
            documents: A list of dictionaries with keys:
              - text (required non-empty string)
              - filename (str)
              - chunk_id (int)
              - start (int) | end (int) | source (str) (optional)
        Args:
            strict: Raise on empty text when True; skip invalid rows when False.

        Returns:
            True on success (or no-op), otherwise False.
        """


        def _accepts_embeddings(method) -> bool:
            """Check whether a collection method accepts explicit embeddings."""
            try:
                sig = inspect.signature(method)
                return "embeddings" in sig.parameters
            except Exception:
                return True

        try:
            ids: List[str] = []
            metadatas: List[Dict] = []
            texts: List[str] = []

            for d in documents:
                txt = d.get("text", "")
                if not isinstance(txt, str) or not txt.strip():
                    if strict:
                        raise ValueError("Each document['text'] must be a non-empty string.")
                    else:
                        continue

                fname = slugify(d.get('filename', 'unknown'))
                cid = int(d.get('chunk_id', 0))
                doc_id = f"{fname}__chunk_{cid}"

                ids.append(doc_id)
                metadatas.append({
                    "filename": d.get('filename', 'unknown'),
                    "chunk_id": cid,
                    "start": d.get('start'),
                    "end": d.get('end'),
                    "source": d.get('source', ''),
                })
                texts.append(txt)

            if not texts:
                return True

            has_upsert = hasattr(self.collection, "upsert")

            for i in range(0, len(texts), self.batch_size):
                b_ids = ids[i:i + self.batch_size]
                b_metas = metadatas[i:i + self.batch_size]
                b_texts = texts[i:i + self.batch_size]

                b_embs = self.embed_model.get_text_embedding_batch(b_texts)

                if has_upsert and _accepts_embeddings(getattr(self.collection, "upsert")):
                    self.collection.upsert(ids=b_ids, metadatas=b_metas, documents=b_texts, embeddings=b_embs)
                else:
                    # Fallback to add() for versions that do not support upsert with embeddings.
                    if _accepts_embeddings(getattr(self.collection, "add")):
                        self.collection.add(ids=b_ids, metadatas=b_metas, documents=b_texts, embeddings=b_embs)
                    else:
                        # If embeddings are not supported, the collection must be upgraded or configured.
                        return False

            return True

        except Exception:
            return False

    def _remove_accents(self, s: str) -> str:
        """Remove accents and normalize text for stable matching."""
        s = _ud.normalize('NFKD', s)
        s = ''.join([c for c in s if not _ud.combining(c)]).lower()
        return s.replace('đ', 'd')

    def lexical_search_in_processed_files(self, query: str, top_k: int = 5) -> List[Dict]:
        """Run keyword matching against processed text cache."""

        def tokenize(s: str):
            return re.findall(r"[0-9A-Za-zÀ-ỹ\.]+", s, flags=re.UNICODE)

        q_no_acc_full = self._remove_accents(query)
        q_core = re.sub(r'\s*(bi|se)?\s*phat.*$', '', q_no_acc_full).strip()

        STOP = {"la", "va", "o", "bi", "cho", "cac", "mot", "doi", "voi", "trong", "khi", "den", "tu", "bao", "nhieu"}
        q_tokens = [t for t in tokenize(q_core) if len(t) >= 3 and self._remove_accents(t) not in STOP]
        key_tokens = q_tokens[:8]

        results = []

        for cache_key, cache_data in self.lexical_cache.items():
            text = cache_data['text']
            text_no_acc = cache_data['text_no_acc']

            idx = -1
            if len(q_core) >= 8:
                idx = text_no_acc.find(q_core)

            if idx >= 0:
                win_start = max(0, idx - 1200)
                win_end = min(len(text), idx + len(q_core) + 600)
                snippet = text[win_start:win_end].strip()
                results.append({
                    'text': snippet,
                    'metadata': {'filename': cache_data['filename'], 'source_file': cache_data['filepath']},
                    'score': None,
                    'method': 'lexical_core'
                })
                if len(results) >= top_k:
                    break
                continue

            hit_positions = []
            for t in key_tokens:
                pos = text_no_acc.find(self._remove_accents(t))
                if pos >= 0:
                    hit_positions.append(pos)

            if hit_positions:
                lo, hi = min(hit_positions), max(hit_positions)
                win_start = max(0, lo - 1000)
                win_end = min(len(text), hi + 600)
                snippet = text[win_start:win_end].strip()
                results.append({
                    'text': snippet,
                    'metadata': {'filename': cache_data['filename'], 'source_file': cache_data['filepath']},
                    'score': None,
                    'method': 'lexical_keywords'
                })
                if len(results) >= top_k:
                    break

        return results

    def search_similar(self, query: str, top_k: int = 5) -> List[Dict]:
        """Run lexical-first retrieval and enrich with semantic search."""
        self._refresh_lexical_cache_if_needed()
        results = self.lexical_search_in_processed_files(query, top_k=top_k)
        if len(results) >= top_k:
            results.sort(key=lambda r: ('phạt tiền' in (r.get('text', '').lower())), reverse=True)
            return results

        try:
            q_emb = self._get_query_embedding(query)
            qres = self.collection.query(
                query_embeddings=[q_emb],
                n_results=top_k,
                include=["documents", "metadatas", "distances"]
            )

            docs = (qres.get("documents") or [[]])[0] or []
            metas = (qres.get("metadatas") or [[]])[0] or []
            dists = (qres.get("distances") or [[]])[0] or []
            raw_ids = qres.get("ids") or []
            if raw_ids and isinstance(raw_ids[0], list):
                ids_list = raw_ids[0]
            else:
                ids_list = raw_ids if isinstance(raw_ids, list) else []

            out = []
            for i, doc in enumerate(docs):
                out.append({
                    "text": doc,
                    "metadata": metas[i] if i < len(metas) else {},
                    "score": dists[i] if i < len(dists) else None,
                    "method": "semantic",
                    "id": ids_list[i] if i < len(ids_list) else None
                })

            if results:
                seen = set(
                    r.get("id")
                    or (
                        r.get("metadata", {}).get("filename", "")
                        + "::"
                        + str(r.get("metadata", {}).get("chunk_id", ""))
                    )
                    for r in results
                )
                for r in out:
                    key = r.get("id") or (
                        r.get("metadata", {}).get("filename", "")
                        + "::"
                        + str(r.get("metadata", {}).get("chunk_id", ""))
                    )
                    if key not in seen:
                        results.append(r); seen.add(key)
                results = results[:top_k]
            else:
                results = out

            results.sort(key=lambda r: ('phạt tiền' in (r.get('text', '').lower())), reverse=True)
            return results

        except Exception:
            return results

    def get_collection_info(self) -> Dict:
        """Return collection name and document count."""
        try:
            return {"collection_name": self.collection_name, "document_count": self.collection.count()}
        except Exception as e:
            return {"error": str(e), "collection_name": self.collection_name, "document_count": 0}

    def clear_collection(self) -> bool:
        """Delete and recreate an empty collection."""
        try:
            self.chroma_client.delete_collection(name=self.collection_name)
            self.collection = self.chroma_client.create_collection(name=self.collection_name)
            return True
        except Exception:
            return False

    def delete_documents_by_filename(self, filename: str) -> int:
        """Delete all documents matching filename metadata and return removed count."""
        def _flatten_ids(value):
            out = []

            def _walk(v):
                if v is None:
                    return
                if isinstance(v, str):
                    if v:
                        out.append(v)
                    return
                if isinstance(v, (list, tuple, set)):
                    for item in v:
                        _walk(item)

            _walk(value)
            return out

        try:
            rows = self.collection.get(where={"filename": filename}, include=[])
            ids = rows.get("ids") if isinstance(rows, dict) else None
            flat_ids = _flatten_ids(ids)
            if flat_ids:
                self.collection.delete(ids=flat_ids)
                return len(flat_ids)

            # Fallback for versions that support where-delete but return no IDs.
            self.collection.delete(where={"filename": filename})
            return 0
        except Exception:
            return 0

    def remove_lexical_cache_for_filename(self, filename: str) -> int:
        """Remove lexical cache entries tied to filename and return count."""
        try:
            keys_to_remove = [
                key
                for key, cache_data in self.lexical_cache.items()
                if isinstance(cache_data, dict) and cache_data.get("filename") == filename
            ]
            for key in keys_to_remove:
                self.lexical_cache.pop(key, None)
                self.lexical_cache_mtimes.pop(key, None)
            return len(keys_to_remove)
        except Exception:
            return 0
