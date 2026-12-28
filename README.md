# DocuNova – AI-Powered PDF, Image & Document Toolkit

A production-ready full-stack web application for PDF management, target-size compression, format conversion, editing, security, OCR, AI intelligence, and advanced image utilities.

## Architecture

- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS, Lucide React, React Router, Axios, PDF.js (`frontend/`)
- **Backend:** Python FastAPI, SQLAlchemy (PostgreSQL / SQLite local dev), Alembic, Pydantic v2, SlowAPI rate limiting (`backend/`)
- **Processing Engines:**
  - PyMuPDF (`pymupdf`), `pypdf`, `pikepdf`, `pdfplumber`, `python-docx`, `openpyxl`, `python-pptx`, `reportlab`, `Pillow`, `img2pdf`
  - Optional native binaries (pre-installed in `backend/Dockerfile`): **Ghostscript**, **qpdf**, **LibreOffice headless**, **Tesseract OCR**, **OCRmyPDF**
- **Background Queue:** Celery + Redis in production (`USE_CELERY=true`), reliable ThreadPoolExecutor fallback locally (`USE_CELERY=false`)
- **Storage:** Local temporary disk storage with automatic TTL cleanup, or S3-compatible object storage (`STORAGE_BACKEND=s3`)

## Quick Start (Local Development)

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API Docs (Swagger): http://localhost:8000/docs
- Health Check: http://localhost:8000/api/health

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
- Web App: http://localhost:5173 (proxies `/api` requests to `http://127.0.0.1:8000`)

## Full Production Stack (Docker Compose)

Runs PostgreSQL 16, Redis 7, FastAPI backend (with Ghostscript, qpdf, LibreOffice, Tesseract OCR, OCRmyPDF), Celery worker, Celery beat cleanup scheduler, and Nginx-served frontend:

```bash
cp .env.example .env
docker compose up --build -d
```
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000/docs

## Running Tests

### Backend (Pytest)
```bash
cd backend
.venv\Scripts\python -m pytest -v
```

### Frontend (Vitest + Build)
```bash
cd frontend
npm test
npm run build
```

## Deployment Guide

- **Frontend (Vercel):** Import `frontend/`, set root directory to `frontend`, add `VITE_API_URL=https://your-backend-host.com`, deploy. `vercel.json` handles SPA rewrites and security headers. Heavy PDF processing never runs on Vercel serverless functions.
- **Backend & Worker (Render / Railway / Fly.io):** Deploy `backend/Dockerfile` as two services:
  1. Web API: default `CMD` (`uvicorn app.main:app --host 0.0.0.0 --port 8000`)
  2. Background Worker: `celery -A app.celery_app.celery_app worker --loglevel=info --concurrency=4`
  Attach managed **PostgreSQL**, managed **Redis**, and optional **S3-compatible storage** using the variables documented in `.env.example`.

## Known Conversion & Processing Limitations

- **Target-Size Compression:** Extreme targets (e.g., 10 KB) may be physically unachievable for image-heavy or multi-page PDFs without corrupting readability. The iterative engine verifies output integrity and returns the smallest valid PDF with an explicit warning.
- **PDF to Word:** Layout-aware conversion preserves headings, paragraphs, tables, borders, and images. Complex multi-column layouts or decorative fonts may require minor manual adjustments in Word.
- **OCR & Legacy Office (`.doc`/`.xls`/`.ppt`):** Require Tesseract/OCRmyPDF and LibreOffice installed on the backend host (included in Docker). When missing on a local host, the API explicitly returns HTTP 501 with setup instructions rather than fabricating results.
- **Digital Signatures:** Built-in signer creates a **visual signature** (drawn, typed, or uploaded image). Legally verifiable X.509 PKI signing requires configuring `SIGNING_CERT_PATH` and `SIGNING_KEY_PATH`.
- **Unlock PDF:** Strictly requires the authorized password; unknown encryption is never bypassed.
- **PDF Translation:** Requires a backend `AI_API_KEY`. API keys are never exposed to frontend code.

