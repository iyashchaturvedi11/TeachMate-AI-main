# Learning Brains AI Teacher

Learning Brains AI Teacher is an adaptive AI study companion that creates personalized lesson plans and guides learners through interactive study sessions. It supports learning from a topic or from uploaded PDF materials.

The project uses a React and TypeScript frontend with a FastAPI backend. OpenRouter-compatible language models generate lesson plans, explanations, follow-up questions, and visual content.

## Features

- Generate structured lesson plans for beginner, intermediate, and advanced learners
- Choose a learning duration, language, topic, objective, and teaching style
- Upload a PDF and create a lesson grounded in the document's content
- Start an interactive teaching session with AI-generated questions
- Adapt to learner answers with evaluation and personalized feedback
- Generate visual SVG explanations for teaching concepts
- Use optional D-ID talking-head avatars, with browser text-to-speech fallback
- Store learners, sessions, documents, and teaching state in SQLite

## Tech Stack

### Frontend

- React 18
- TypeScript
- Vite
- Tailwind CSS

### Backend

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic
- OpenAI-compatible API client
- PyMuPDF
- FastEmbed and NumPy

## Project Structure

```text
learning-brains-ai-teacher/
├── backend/
│   ├── app/
│   │   ├── routes/          # Health, lesson, document, and teaching APIs
│   │   ├── services/        # AI, PDF, retrieval, teaching, and avatar logic
│   │   ├── schemas/         # Pydantic request and response models
│   │   ├── models/         # SQLAlchemy database models
│   │   └── prompts/         # LLM prompt templates
│   ├── requirements.txt
│   └── teachmate.db
└── frontend/
    ├── src/
    │   ├── components/      # Upload, lesson plan, and teaching UI
    │   └── services/        # Frontend API client
    └── package.json
```

## Practical Requirements

- Python 3.10 or newer
- Node.js 18 or newer
- npm
- An OpenRouter API key

## Installation

From the project root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
cd ..\frontend
npm install
```

If PowerShell blocks virtual environment activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again.

## Environment Configuration

Copy the example environment files:

```powershell
copy .env.example .env
copy frontend\.env.example frontend\.env
```

Edit the root `.env` file:

```dotenv
LLM_API_KEY=your_openrouter_api_key_here
LLM_MODEL=openrouter/free
LLM_PROVIDER=openrouter
LLM_BASE_URL=https://openrouter.ai/api/v1

BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000
DATABASE_URL=sqlite:///./teachmate.db

ALLOWED_ORIGINS=http://localhost:5173

# Optional
DID_API_KEY=
DID_ENABLED=false
DID_MODE=talks
```

The frontend `VITE_API_BASE_URL` should point to the backend:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

`LLM_API_KEY` and `LLM_MODEL` are required for AI lesson generation.

## Running the Application

Open a terminal for the backend:

```powershell
cd backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open another terminal for the frontend:

```powershell
cd frontend
npm run dev
```

Then open:

- Frontend: http://localhost:5173
- Backend health check: http://localhost:8000/api/health
- Interactive API documentation: http://localhost:8000/docs

## How It Works

1. The learner provides a topic or uploads a PDF.
2. The backend creates or retrieves a learner profile and learning session.
3. The LLM generates a lesson plan according to the chosen level, style, language, and duration.
4. PDF content is extracted, chunked, embedded, and retrieved for document-grounded lessons.
5. The backend starts an interactive teaching session.
6. Learner answers are evaluated and the next section adapts to the learner's progress.

## API Overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Check backend availability |
| `POST` | `/api/lessons/plan` | Generate a topic-based lesson plan |
| `POST` | `/api/documents/upload` | Upload and process a PDF |
| `GET` | `/api/documents/{document_id}` | Retrieve document metadata |
| `GET` | `/api/documents/{document_id}/retrieve?query=...&top_k=5` | Search document content |
| `POST` | `/api/documents/{document_id}/lessons/plan` | Generate a document-grounded lesson plan |
| `POST` | `/api/teaching/sessions` | Start a teaching session |
| `GET` | `/api/teaching/sessions/{session_id}` | Get the current teaching state |
| `POST` | `/api/teaching/sessions/{session_id}/answer` | Submit an answer |
| `POST` | `/api/teaching/sessions/{session_id}/visual` | Generate a visual explanation |
| `POST` | `/api/teaching/sessions/{session_id}/avatar/talk` | Generate optional avatar speech |

## Optional Avatar Integration

D-ID avatar generation is optional. Set `DID_API_KEY` and enable `DID_ENABLED=true` to use it. If the key is missing, disabled, or has insufficient credits, the application continues normally and uses the browser text-to-speech fallback.

## Development

Build the frontend for production:

```powershell
cd frontend
npm run build
```

Preview the production frontend:

```powershell
npm run preview
```
