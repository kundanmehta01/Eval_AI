# Architecture Diagram (Mermaid)

Below is a Mermaid diagram that visualizes the system architecture and data flow.

```mermaid
flowchart TD
  subgraph Frontend
    UI[Next.js UI]
  end

  subgraph Backend
    API[FastAPI API]
    DB[(SQLite / SQLAlchemy)]
    EvalService[Scoring Service]
    NLP[spaCy]
    Embed[SentenceTransformer]
    OCR[EasyOCR / PyMuPDF]
  end

  UI -->|REST / GraphQL| API
  API --> DB
  API --> EvalService
  EvalService --> NLP
  EvalService --> Embed
  API -->|file uploads| OCR
  OCR -->|text| API
  EvalService --> DB

  note right of EvalService: 1) clean_text 2) batch embed (answer + concepts) 3) cosine similarity 4) per-concept scoring 5) highlight spans
```
