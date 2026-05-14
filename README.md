# LinguaVault: Multilingual Document and Webpage Chatbot

`Multilingual-Chatbot-Project`

[![Next.js](https://img.shields.io/badge/Next.js-Frontend-000000?logo=next.js&logoColor=fff)](frontend/app/page.tsx)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=fff)](backend/app/main.py)
[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=fff)](backend/requirements.txt)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-336791?logo=postgresql&logoColor=fff)](backend/app/db.py)
[![pgvector](https://img.shields.io/badge/pgvector-Vector%20Search-4B32C3)](backend/app/services/retrieval/vector_search.py)

This project builds a multilingual AI assistant for answering questions from uploaded documents and webpages. It combines document parsing, text cleaning, chunk-based retrieval, vector search, and grounded response generation through a clean chat interface.

The system is designed for non-technical users who want fast answers from PDFs, DOCX files, TXT files, CSV files, and webpages without manually searching through large documents. A user can upload a source, open the chatbot, ask a question in natural language, and receive a source-aware answer in the selected language.

## What This Project Includes

- A document and webpage ingestion pipeline
- A RAG-based question answering system using chunk retrieval
- Multilingual support for asking questions and receiving answers
- A Next.js frontend for local use and future deployment
- Backend APIs, source storage, and milestone-ready project structure

## Core Stack

[![Gemini](https://img.shields.io/badge/Gemini-Embeddings%20and%20Generation-4285F4?logo=google&logoColor=fff)](backend/app/services/retrieval/embeddings.py)
[![Groq](https://img.shields.io/badge/Groq-Fallback%20Generation-000000)](backend/app/services/llm/groq_client.py)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-ORM-D71F00)](backend/app/models.py)
[![Next.js App Router](https://img.shields.io/badge/App%20Router-UI%20Routes-000000?logo=next.js&logoColor=fff)](frontend/app/sources/page.tsx)

Main tools and dependencies used in this project include Next.js, FastAPI, PostgreSQL, pgvector, SQLAlchemy, Gemini embeddings, and Groq-backed fallback generation.

## Project Structure

```text
.
├── backend/         # FastAPI backend, retrieval pipeline, storage, and APIs
├── frontend/        # Next.js frontend application
├── test-docs/       # Sample files for testing the chatbot
└── README.md        # Main project documentation
```

## Quick Start

Run the project locally:

Clone the repository:

```bash
git clone <your-repo-link>
cd "Multilingual chatbot"
```

Create and activate a backend virtual environment:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
```

Install backend dependencies:

```bash
pip install -r requirements.txt
```

Create the backend environment file:

```bash
cp .env.example .env
```

Run the backend:

```bash
uvicorn app.main:app --reload --reload-dir app --port 8001
```

Open a new terminal and start the frontend:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open the frontend in your browser:

```text
http://localhost:3000
```

For backend API docs:

```text
http://127.0.0.1:8001/docs
```

For a more detailed backend guide, see [backend/README.md](backend/README.md).

Before running the full assistant, make sure these are available:

- PostgreSQL database configured in `backend/.env`
- `GEMINI_API_KEY` set for embeddings and primary generation
- optional `GROQ_API_KEY` for fallback generation

Example:

```bash
export GEMINI_API_KEY=your_api_key_here
export GROQ_API_KEY=your_api_key_here
```

## Architecture

The assistant follows a retrieval-augmented pipeline: uploaded documents or webpages are parsed, cleaned, chunked, embedded, stored in PostgreSQL + pgvector, and then searched at query time to generate a grounded answer in the selected language.

![Project Architecture](image.png)

```text
Upload source
-> parse raw content
-> clean text
-> split into chunks
-> generate embeddings
-> store in PostgreSQL + pgvector
-> retrieve relevant chunks
-> generate grounded answer
-> reply in selected language
```

## How the Chatbot Works

The chatbot is the core part of LinguaVault. It is designed to answer from uploaded sources instead of giving generic LLM responses.

### 1. Source Ingestion

When a user uploads a file or adds a webpage:

- PDFs, DOCX files, TXT files, CSV files, and webpages are parsed
- raw text is extracted
- noisy formatting such as broken spacing, repeated lines, and clutter is cleaned
- cleaned text is stored for later download and inspection

### 2. Chunking and Indexing

After cleaning:

- the text is split into overlapping chunks
- each chunk is converted into an embedding
- chunks and embeddings are stored in PostgreSQL + pgvector

This makes the source searchable by meaning, not only by exact keyword match.

### 3. Multilingual Query Handling

When a user asks a question:

- the system detects the question language when needed
- it resolves the answer language from the user selection or the query itself
- the same source can be queried in a different language from the original document

For example:

- document in English -> question in Hindi -> answer in Hindi
- document in English -> question in English -> answer in English

### 4. Source-Focused Retrieval

The chatbot does not search the entire workspace blindly when a user clicks `Ask` from a source.

Instead:

- the selected source is passed to the backend
- retrieval is restricted to that source
- relevant chunks are ranked before answer generation

For smaller sources such as resumes or short PDFs, the system can use a broader small-source retrieval mode so that important information spread across a few chunks is not missed.

### 5. Grounded Answer Generation

After retrieval:

- the most relevant chunks are sent into the answer pipeline
- the answer is generated only from the retrieved source context
- if the answer is not present, the chatbot says that the uploaded data does not contain that information

This reduces hallucination and keeps answers grounded in the selected source.

### 6. Clean User-Facing Responses

The chatbot is tuned to produce:

- short and readable answers
- bullet points when the answer has multiple items
- multilingual replies in the requested language
- cleaner answers for profile-style, education-style, milestone-style, and problem-summary questions

### 7. Main Backend Modules

- Retrieval pipeline: [backend/app/services/retrieval](backend/app/services/retrieval)
- LLM and answer generation: [backend/app/services/llm](backend/app/services/llm)
- Chat orchestration: [backend/app/services/orchestration](backend/app/services/orchestration)
- API routes: [backend/app/routes](backend/app/routes)

## App and Project Files

- Frontend app: [frontend/app/page.tsx](frontend/app/page.tsx)
- Backend entrypoint: [backend/app/main.py](backend/app/main.py)
- Backend API guide: [backend/README.md](backend/README.md)
- Test documents: [test-docs/README.md](test-docs/README.md)

## Main Features

- Upload support for `PDF`, `DOCX`, `TXT`, and `CSV`
- Webpage source ingestion
- Automatic text cleaning
- Selected-source chat
- Grounded answer generation
- Multilingual answer support
- Cleaned text download
- User authentication
- History page and saved workspace state
- Light and dark mode UI

## Environment Setup

Frontend environment:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8001
```

Backend environment:

```env
APP_NAME=LinguaVault API
APP_ENV=development
FRONTEND_ORIGIN=http://localhost:3000
DATABASE_URL=postgresql://localhost:5432/linguavault
STORAGE_BACKEND=local
GEMINI_API_KEY=
GROQ_API_KEY=
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
GEMINI_GENERATION_MODEL=gemini-2.5-flash
GROQ_MODEL=llama-3.3-70b-versatile
GENERATION_PRIMARY_PROVIDER=gemini
GENERATION_FALLBACK_PROVIDER=groq
RETRIEVAL_BACKEND=pgvector
JWT_SECRET_KEY=change-me
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080
DEMO_USER_EMAIL=demo@linguavault.local
DEMO_USER_PASSWORD=demo12345
```

## Testing

Sample documents for manual testing are available in [test-docs/README.md](test-docs/README.md).

These include:

- messy text samples
- structured CSV data
- OCR-like extracted text
- DOCX and HTML test inputs
