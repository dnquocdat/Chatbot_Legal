import re
from pathlib import Path
from typing import List, Dict

import chromadb
from llama_index.embeddings.huggingface import HuggingFaceEmbedding


def slugify(s: str) -> str:
    """Tạo ID an toàn cho mọi OS: thay khoảng trắng và ký tự đặc biệt bằng `_`."""
    s = s.strip()
    s = re.sub(r'\s+', '_', s)
    s = re.sub(r'[^a-zA-Z0-9_\-]+', '_', s)
    return s


class VectorStoreManager:
    """
    Quản lý bộ nhớ vector (ChromaDB) + tìm kiếm lexical/semantic.

    Tính năng:
      - add_documents: thêm các chunk vào collection (tự tính embedding trước khi upsert/add).
      - lexical_search_in_processed_files: tìm theo từ khoá/chuỗi con trong các *_processed.txt.
      - search_similar: ưu tiên lexical, sau đó semantic và gộp kết quả.
    """

    def __init__(
        self,
        vector_db_path: str = "vector_db",
        collection_name: str = "legal_documents",
        processed_data_path: str = "data/processed",
        batch_size: int = 64,
    ):
        """
        Khởi tạo client Chroma, collection và model embedding.

        Args:
            vector_db_path: Thư mục lưu trữ ChromaDB Persistent.
            collection_name: Tên collection.
            processed_data_path: Thư mục chứa các file *_processed.txt để tìm lexical.
            batch_size: Batch size khi tính embedding và upsert.
        """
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

    def add_documents(self, documents: List[Dict[str, object]], strict: bool = False) -> bool:
        """
        Thêm các chunk vào ChromaDB.

        Đầu vào:
            documents: Danh sách dict có các khoá:
              - text (str, bắt buộc, khác rỗng)
              - filename (str)
              - chunk_id (int)
              - start (int) | end (int) | source (str) — tuỳ chọn
        Tham số:
            strict: Nếu True, gặp text rỗng sẽ raise lỗi; nếu False, bỏ qua.

        Trả về:
            True nếu thêm xong (hoặc không có gì để thêm); False nếu lỗi.
        """
        import inspect

        def _accepts_embeddings(method) -> bool:
            """Kiểm tra method có tham số 'embeddings' (để quyết định có thể truyền embedding thủ công)."""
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
                        raise ValueError("Mỗi document['text'] phải là string khác rỗng.")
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
                    # Fallback: dùng add (yêu cầu phiên bản hỗ trợ embeddings)
                    if _accepts_embeddings(getattr(self.collection, "add")):
                        self.collection.add(ids=b_ids, metadatas=b_metas, documents=b_texts, embeddings=b_embs)
                    else:
                        # Nếu không hỗ trợ embeddings, yêu cầu nâng cấp hoặc cấu hình embedding_function cho collection
                        return False

            return True

        except Exception:
            return False

    def _remove_accents(self, s: str) -> str:
        """Bỏ dấu tiếng Việt và chuẩn hoá 'đ'->'d', trả về lowercase để khớp ổn định."""
        import unicodedata as _ud
        s = _ud.normalize('NFKD', s)
        s = ''.join([c for c in s if not _ud.combining(c)]).lower()
        return s.replace('đ', 'd')

    def lexical_search_in_processed_files(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Tìm kiếm theo từ khoá trong các file *_processed.txt.

        Chiến lược:
          - Tách lõi hành vi từ câu hỏi (bỏ phần '... bị phạt ...').
          - Ưu tiên khớp cụm lõi hành vi (không dấu, exact substring).
          - Fallback: khớp theo token.
          - Cửa sổ trích rộng để ôm được dòng 'Phạt tiền...' ở phía trên.
        """
        import re

        def tokenize(s: str):
            return re.findall(r"[0-9A-Za-zÀ-ỹ\.]+", s, flags=re.UNICODE)

        q_no_acc_full = self._remove_accents(query)
        q_core = re.sub(r'\s*(bi|se)?\s*phat.*$', '', q_no_acc_full).strip()

        STOP = {"la", "va", "o", "bi", "cho", "cac", "mot", "doi", "voi", "trong", "khi", "den", "tu", "bao", "nhieu"}
        q_tokens = [t for t in tokenize(q_core) if len(t) >= 3 and self._remove_accents(t) not in STOP]
        key_tokens = q_tokens[:8]

        results = []

        for processed_file in self.processed_data_path.glob("*_processed.txt"):
            try:
                text = processed_file.read_text(encoding='utf-8')
            except Exception:
                continue

            text_no_acc = self._remove_accents(text)

            idx = -1
            if len(q_core) >= 8:
                idx = text_no_acc.find(q_core)

            if idx >= 0:
                win_start = max(0, idx - 1200)
                win_end = min(len(text), idx + len(q_core) + 600)
                snippet = text[win_start:win_end].strip()
                results.append({
                    'text': snippet,
                    'metadata': {'filename': processed_file.stem.replace("_processed", ""),
                                 'source_file': str(processed_file)},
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
                    'metadata': {'filename': processed_file.stem.replace("_processed", ""),
                                 'source_file': str(processed_file)},
                    'score': None,
                    'method': 'lexical_keywords'
                })
                if len(results) >= top_k:
                    break

        return results

    def search_similar(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Tìm kiếm kết hợp:
          1) Lexical trong file đã xử lý.
          2) Nếu chưa đủ top_k, tìm semantic trong Chroma và gộp kết quả (tránh trùng).
          3) Re-rank nhẹ: ưu tiên snippet có cụm 'phạt tiền' xuất hiện.
        """
        results = self.lexical_search_in_processed_files(query, top_k=top_k)
        if len(results) >= top_k:
            results.sort(key=lambda r: ('phạt tiền' in (r.get('text', '').lower())), reverse=True)
            return results

        try:
            q_emb = self.embed_model.get_query_embedding(query)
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
                    r.get("metadata", {}).get("filename", "") + str(r.get("metadata", {}).get("chunk_id", ""))
                    for r in results
                )
                for r in out:
                    key = r.get("metadata", {}).get("filename", "") + str(r.get("metadata", {}).get("chunk_id", ""))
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
        """Trả thông tin collection (tên + số lượng documents), có thể dùng để kiểm tra nhanh."""
        try:
            return {"collection_name": self.collection_name, "document_count": self.collection.count()}
        except Exception as e:
            return {"error": str(e), "collection_name": self.collection_name, "document_count": 0}

    def clear_collection(self) -> bool:
        """Xoá và tạo lại collection rỗng (cẩn trọng khi dùng)."""
        try:
            self.chroma_client.delete_collection(name=self.collection_name)
            self.collection = self.chroma_client.create_collection(name=self.collection_name)
            return True
        except Exception:
            return False
