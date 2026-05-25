# EvalAI — AI-Assisted On-Screen Evaluation System

A production-grade MVP for evaluating subjective exam answers using:
- **Sentence-BERT** semantic similarity (`all-MiniLM-L6-v2`)
- **spaCy** text preprocessing
- Criteria-based partial scoring with configurable thresholds
- Explainability engine with matched text highlighting
- Human-in-the-loop teacher review
- Immutable audit logging
- JWT authentication (admin + teacher roles)

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies (~1GB download — includes PyTorch + SBERT)
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Start the server
uvicorn main:app --reload --port 8000
```

The server starts at **http://localhost:8000**
- API docs: **http://localhost:8000/docs**
- Redoc: **http://localhost:8000/redoc**

**Demo accounts (auto-seeded):**
- Teacher: `teacher@evalai.com` / `Teacher@123`
- Admin: `admin@evalai.com` / `Admin@123`

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend at **http://localhost:3000**

---

## 📁 Project Structure

```
e:\AI_Paper\
├── backend\
│   ├── .env                    ← Environment config
│   ├── requirements.txt
│   ├── main.py                 ← FastAPI app entry point
│   └── app\
│       ├── core\               ← Config, DB, security
│       ├── models\             ← SQLAlchemy ORM models
│       ├── schemas\            ← Pydantic request/response schemas
│       ├── services\           ← All business logic (AI engine here)
│       ├── api\v1\routes\      ← FastAPI route handlers
│       └── db\init_db.py       ← Table creation + seed data
└── frontend\
    ├── app\                    ← Next.js App Router pages
    ├── components\             ← Reusable UI components
    ├── lib\                    ← API client, auth helpers
    └── types\                  ← TypeScript interfaces
```

---

## 🧠 AI Evaluation Pipeline

```
Student Answer Text
       ↓
spaCy preprocessing (lemmatize, remove stop words)
       ↓
Sentence-BERT encoding (all-MiniLM-L6-v2)
       ↓
For each Criteria concept:
  → compute cosine_similarity(answer_embedding, concept_embedding)
  → if similarity >= min_similarity threshold → award marks
  → find matching text span for highlighting
       ↓
Confidence = avg_similarity - penalty(missed_concepts)
       ↓
EvaluationResult + Explanation JSON
```

---

## 🔌 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/login` | Get JWT token |
| POST | `/api/v1/auth/register` | Register teacher |
| GET | `/api/v1/auth/me` | Current user |
| GET/POST | `/api/v1/exams` | List / create exams |
| GET | `/api/v1/questions/exam/{id}` | List questions |
| POST | `/api/v1/criteria/bulk` | Create multiple criteria |
| POST | `/api/v1/upload/single` | Upload PDF/TXT |
| POST | `/api/v1/upload/bulk` | Upload ZIP |
| POST | `/api/v1/upload/text` | Submit text answer |
| POST | `/api/v1/evaluate` | Run AI evaluation |
| GET | `/api/v1/evaluate/{id}` | Get evaluation result |
| POST | `/api/v1/review` | Teacher score override |
| GET | `/api/v1/review/logs/{id}` | Audit trail |

---

## ⚙️ Configuration (`.env`)

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | — | JWT signing key |
| `DATABASE_URL` | SQLite | Swap to `postgresql+asyncpg://...` for prod |
| `UPLOAD_DIR` | `./uploads` | Local storage path |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-BERT model |
| `SPACY_MODEL` | `en_core_web_sm` | spaCy model name |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | CORS origins |

---

## 🔮 Roadmap

- **Phase 2**: Full OCR pipeline (EasyOCR / Tesseract)
- **Phase 3**: Async processing (Celery + Redis)
- **Phase 4**: Multi-language support
- **Phase 5**: AI-generated criteria suggestions
- **Phase 6**: Adaptive learning from teacher corrections
