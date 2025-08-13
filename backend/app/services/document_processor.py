import re
from pathlib import Path
from typing import List, Dict
from docx import Document
from docx.opc.exceptions import PackageNotFoundError


class DocumentProcessor:
    """Xử lý tài liệu .docx: trích văn bản, làm sạch, chia khúc, và ghi ra file đã xử lý."""

    def __init__(self, raw_data_path: str = "data/raw", processed_data_path: str = "data/processed"):
        """
        Khởi tạo đường dẫn đầu vào/đầu ra.

        Args:
            raw_data_path: Thư mục chứa các file .docx gốc.
            processed_data_path: Thư mục ghi văn bản đã làm sạch và metadata chunk.
        """
        self.raw_data_path = Path(raw_data_path)
        self.processed_data_path = Path(processed_data_path)
        self.processed_data_path.mkdir(parents=True, exist_ok=True)

    # --- helpers ---
    def _resolve_path(self, file_path: str) -> Path:
        """
        Chuẩn hoá đường dẫn tệp dựa trên một số vị trí hợp lý:

          1) Nếu đã là absolute path thì dùng luôn.
          2) <CWD>/<relative path>.
          3) <raw_data_path>/<relative path>.
          4) <raw_data_path>/<filename>.
          5) <folder của file hiện tại>/<relative path>.

        Trả về: Path đã xác định (có thể không tồn tại, caller chịu trách nhiệm kiểm tra).
        """
        p = Path(file_path)
        if p.is_absolute():
            return p
        candidates = [
            Path.cwd() / p,
            self.raw_data_path / p,
            self.raw_data_path / p.name,
            Path(__file__).resolve().parent / p,
        ]
        for c in candidates:
            if c.exists():
                return c
        return Path.cwd() / p

    # --- IO ---
    def extract_text_from_docx(self, file_path: str) -> str:
        """
        Đọc file .docx và trả về chuỗi văn bản (ghép các đoạn bằng dấu xuống dòng).

        Raises:
            Exception: Nêu rõ nguyên nhân (không tìm thấy file, file hỏng/không hợp lệ, lỗi đọc khác).
        """
        try:
            fp = self._resolve_path(file_path)
            if not fp.exists():
                raise FileNotFoundError(f"Không tìm thấy file: {fp}")
            doc = Document(str(fp))
            full_text = []
            for paragraph in doc.paragraphs:
                text = paragraph.text.strip()
                if text:
                    full_text.append(text)
            return "\n".join(full_text)
        except FileNotFoundError as e:
            raise Exception(str(e))
        except PackageNotFoundError:
            raise Exception(f"File không phải .docx hợp lệ hoặc bị hỏng: {file_path}")
        except Exception as e:
            raise Exception(f"Lỗi khi đọc file {file_path}: {str(e)}")

    def clean_text(self, text: str) -> str:
        """
        Làm sạch nhẹ, an toàn:

        - Chuẩn hoá xuống dòng và tab.
        - Gỡ form-feed/vertical tab.
        - Co gọn khoảng trắng lặp.
        - Co gọn >=3 dòng trống về 2.
        - Với tệp cực lớn, chuyển sang làm sạch line-wise để tránh regex nặng.
        """
        text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\t', ' ')
        text = re.sub(r'[\f\v]+', ' ', text)
        if len(text) > 2_000_000:
            lines = text.split('\n')
            out, blank = [], False
            for ln in lines:
                ln = re.sub(r' {2,}', ' ', ln).strip()
                if ln:
                    out.append(ln); blank = False
                else:
                    if not blank:
                        out.append('')
                        blank = True
            return '\n'.join(out).strip()
        text = re.sub(r'[ ]{2,}', ' ', text)
        text = re.sub(r'\n\s*\n\s*\n+', '\n\n', text)
        return text.strip()

    def split_into_chunks(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[Dict]:
        """
        Chia văn bản thành các khúc, cố gắng dừng ở ranh giới câu (nhẹ) và hỗ trợ overlap.

        Chiến lược:
          - Cắt theo độ dài mục tiêu.
          - Lùi điểm cắt về dấu câu gần nhất trong cửa sổ back-off.
          - Áp dụng overlap giữa các khúc liên tiếp.

        Returns:
            Danh sách dict: {text, start_char, end_char, chunk_id}.
        """
        if chunk_size <= 0:
            chunk_size = 1000
        if overlap >= chunk_size or overlap < 0:
            overlap = 0

        n = len(text)
        chunks: List[Dict] = []
        i = 0
        cid = 0
        max_iters = (n // max(1, (chunk_size - overlap))) + 5
        iters = 0

        while i < n and iters < max_iters:
            iters += 1
            end = min(n, i + chunk_size)

            if end < n:
                window_start = max(i + chunk_size // 2, i)
                window_end = end
                segment = text[window_start:window_end]
                best = -1
                for sep in ['\n', '.', ';', '?', '!', '。', '；', '！', '？']:
                    pos = segment.rfind(sep)
                    if pos > best:
                        best = pos
                if best != -1:
                    end = window_start + best + 1
            if end <= i:
                end = min(n, i + chunk_size)

            chunk_text = text[i:end].strip()
            if chunk_text:
                chunks.append({
                    "text": chunk_text,
                    "start_char": i,
                    "end_char": end,
                    "chunk_id": cid
                })
                cid += 1

            if end >= n:
                break
            nxt = end - overlap
            if nxt <= i:
                nxt = i + max(1, chunk_size - overlap)
            i = min(n, nxt)

        return chunks

    def process_document(self, file_path: str) -> Dict[str, object]:
        """
        Xử lý đầy đủ cho một .docx: trích, làm sạch, chia khúc và ghi ra file đã xử lý.

        Trả về:
            Dict gồm: filename, raw_text, cleaned_text, chunks, processed_file.
        """
        raw_text = self.extract_text_from_docx(file_path)
        cleaned_text = self.clean_text(raw_text)
        chunks = self.split_into_chunks(cleaned_text)

        filename = Path(self._resolve_path(file_path)).stem
        processed_file = self.processed_data_path / f"{filename}_processed.txt"

        with open(processed_file, 'w', encoding='utf-8') as f:
            f.write(cleaned_text)

        # (Tuỳ chọn) ghi metadata các chunk để debug/quan sát ngoài
        try:
            import json
            chunks_meta_file = self.processed_data_path / f"{filename}_chunks.json"
            with open(chunks_meta_file, 'w', encoding='utf-8') as jf:
                json.dump([{
                    'chunk_id': c['chunk_id'],
                    'start': c['start_char'],
                    'end': c['end_char'],
                    'text_preview': c['text'][:200]
                } for c in chunks], jf, ensure_ascii=False, indent=2)
        except Exception:
            pass

        return {
            "filename": filename,
            "raw_text": raw_text,
            "cleaned_text": cleaned_text,
            "chunks": chunks,
            "processed_file": str(processed_file)
        }

    def process_all_documents(self) -> List[Dict[str, object]]:
        """
        Xử lý tất cả các file .docx trong thư mục raw.

        Lưu ý:
            Bỏ qua lỗi của từng file để không chặn các file khác.
        """
        results = []
        for file_path in self.raw_data_path.glob("*.docx"):
            try:
                result = self.process_document(str(file_path))
                results.append(result)
            except Exception:
                pass
        return results
