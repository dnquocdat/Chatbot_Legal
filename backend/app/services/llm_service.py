import os
from typing import List, Dict, Optional

from dotenv import load_dotenv
from google import genai


load_dotenv()
_client = genai.Client()


class LLMService:
    """Build context, compose prompts, and call Gemini for grounded answers."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize Gemini credentials."""
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")

    def _format_context(self, search_results: List[Dict], question: str) -> str:
        """Build compact context snippets aligned with the user question."""
        import re as _re
        import unicodedata as _ud

        def normalize(s: str) -> str:
            s = _ud.normalize('NFKD', s)
            s = ''.join(c for c in s if not _ud.combining(c)).lower()
            return s.replace('đ', 'd')

        core = normalize(question)
        core = _re.sub(r'\s*(bi|se)?\s*phat.*$', '', core).strip()

        MAX = 600
        parts = []
        for i, res in enumerate(search_results, 1):
            raw = (res.get('text') or '').strip()
            meta = res.get('metadata', {}) or {}
            fname = meta.get('filename', meta.get('source_file', 'Unknown'))
            chunk = meta.get('chunk_id', 'NA')

            view = raw
            if len(view) > MAX:
                nview = normalize(view)
                idx = nview.find(core) if core else -1

                if idx != -1:
                    half = MAX // 2
                    start = max(0, idx - half)
                    end = min(len(view), start + MAX)

                    header_pat = _re.compile(r'Phạt tiền từ .*?đồng.*?(?:\n|:)', _re.IGNORECASE | _re.DOTALL)
                    maybe = header_pat.search(view, 0, end)
                    if maybe and maybe.start() < start:
                        start = max(0, maybe.start())
                        end = min(len(view), start + MAX)

                    view = view[start:end]
                else:
                    m = _re.search(r'Phạt tiền từ .*?đồng.*?(?:\n|:)', view, flags=_re.IGNORECASE | _re.DOTALL)
                    view = view[m.start():m.start() + MAX] if m else view[:MAX]

            parts.append(f"[{i}] ({fname}, chunk:{chunk}) \"{view}\"")
        return "\n".join(parts)

    def _create_prompt(self, question: str, context: str) -> str:
        """Create a Vietnamese legal QA prompt with source citation requirements."""
        return f"""Bạn là một trợ lý pháp lý chuyên về luật giao thông đường bộ Việt Nam.
SỬ DỤNG CHỈ các đoạn TRONG PHẦN 'THÔNG TIN' bên dưới để trả lời.

THÔNG TIN:
{context}

YÊU CẦU:
1) Nếu trong các đoạn trên có câu nêu trực tiếp mức phạt cho hành vi được hỏi, hãy TRÍCH NGUYÊN VĂN đoạn đó (không quá 50 từ) và KÈM nguồn theo định dạng: [Nguồn: <filename>, chunk:<id>].
2) Sau đó tóm tắt nội dung và nêu mức phạt bằng chữ rõ ràng (ví dụ: 'Phạt tiền từ 2.000.000 đồng đến 3.000.000 đồng').
3) Nếu không có thông tin đủ, nói rõ 'Không đủ thông tin trong tài liệu được cung cấp' và (nếu có) gợi ý tài liệu cần có.
4) Trả lời bằng tiếng Việt, ngắn gọn, có cấu trúc.

Câu hỏi: {question}
"""

    def _call_gemini_api(self, prompt: str) -> str:
        """Call Gemini and return plain text output."""
        try:
            response = _client.models.generate_content(model="gemini-2.0-flash", contents=prompt)
            return getattr(response, "text", str(response)).strip()
        except Exception as e:
            raise Exception(f"Lỗi khi gọi Gemini API: {str(e)}")

    def generate_answer(self, question: str, search_results: List[Dict]) -> Dict:
        """Generate an answer with confidence and source metadata."""
        try:
            context = self._format_context(search_results, question)
            prompt = self._create_prompt(question, context)
            answer = self._call_gemini_api(prompt)
            if not answer:
                raise Exception("Không nhận được câu trả lời từ LLM.")
            confidence = min(len(search_results) / 5.0, 1.0) if search_results else 0.0
            sources = list({res.get('metadata', {}).get('filename', 'Unknown') for res in search_results})
            return {"answer": answer, "confidence": confidence, "sources": sources}
        except Exception as e:
            return {
                "answer": f"Xin lỗi, tôi không thể trả lời câu hỏi này. Lỗi: {str(e)}",
                "confidence": 0.0,
                "sources": [],
                "error": str(e)
            }
