# Chatbot Pháp Luật Giao Thông

## Mô tả đồ án
Xây dựng một chatbot cho phép người dùng đặt câu hỏi về luật giao thông đường bộ và nhận câu trả lời chính xác dựa trên dữ liệu từ các file .docx chứa văn bản pháp luật.

## Công nghệ sử dụng
- **Backend**: FastAPI, LlamaIndex, ChromaDB
- **Frontend**: React, Tailwind CSS
- **LLM**: Gemini
- **Vector Database**: ChromaDB
- **Container**: Docker

## Cấu trúc thư mục
```
chatbot_legal/
├── backend/                 # Backend FastAPI
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py         # FastAPI application
│   │   ├── models.py       # Pydantic models
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── document_processor.py  # Xử lý file .docx
│   │   │   ├── vector_store.py        # ChromaDB operations
│   │   │   └── llm_service.py         # LLM integration
│   │   └── api/
│   │       ├── __init__.py
│   │       └── routes.py   # API endpoints
│   ├── data/
│   │   ├── raw/            # File .docx gốc
│   │   └── processed/      # Văn bản đã xử lý
│   ├── vector_db/          # ChromaDB storage
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/               # React frontend
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── components/
│   │   │   ├── AdminDashboard.jsx
│   │   │   ├── ChatInterface.jsx
│   │   │   └── Message.jsx
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.jsx
│   │   └── index.js
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
└── README.md
```

## Hướng dẫn cài đặt và chạy

### 1. Backend Setup
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm start
```

### 3. Docker Setup
```bash
docker-compose up --build
```

## Sử dụng

### Chat Interface
- Truy cập: `http://localhost:3000`
- Đặt câu hỏi về luật giao thông đường bộ

### Admin Dashboard
- Truy cập: `http://localhost:3000/admin`
- Upload và quản lý dữ liệu pháp luật
- Xem thống kê hệ thống

## API Endpoints

### User Endpoints
- `POST /api/chat` - Gửi câu hỏi và nhận câu trả lời
- `GET /api/health` - Kiểm tra trạng thái API

### Admin Endpoints (Yêu cầu authentication)
- `POST /api/admin/upload` - Upload file .docx để xử lý
- `GET /api/admin/documents` - Lấy danh sách documents
- `DELETE /api/admin/documents/{filename}` - Xóa document
- `POST /api/admin/process-all` - Xử lý tất cả documents
- `GET /api/admin/stats` - Lấy thống kê hệ thống
- `GET /api/admin/health` - Kiểm tra trạng thái admin

## Dữ liệu đầu vào
- Các văn bản pháp luật giao thông