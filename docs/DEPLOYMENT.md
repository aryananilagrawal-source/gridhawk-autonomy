# Deployment Guide

## Option A: Local Development (Windows / macOS / Linux)

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Option B: Docker Compose (PostgreSQL + PostGIS + Redis + Backend + Frontend)

```bash
cp .env.example .env
docker compose up -d --build
```
- Frontend: `http://localhost:5173`
- Backend API & OpenAPI Docs: `http://localhost:8000/docs`
- PostgreSQL/PostGIS: `localhost:5432`
