# PitchGuard AI

PitchGuard AI analyzes startup pitch decks and presents structured metrics, potential inconsistencies, and claim assessments with slide-level evidence. The MVP has a FastAPI backend and a Streamlit dashboard.

## Features

- PDF upload and page-by-page text extraction with PyMuPDF.
- Gemini structured extraction in batches, using the configurable `GEMINI_MODEL`.
- Revenue, user/customer, funding ask, and business claim extraction.
- Exact slide-level quotation validation.
- Deterministic revenue, user, funding, and growth inconsistency checks.
- Deterministic claim evidence assessment.
- JSON analysis download and report retrieval for the lifetime of the backend process.
- A responsive Streamlit interface with health status, report cards, findings, and evidence.

## Architecture and technology

- **Frontend:** Streamlit and Requests. It submits PDFs and renders backend responses; it does not perform analysis.
- **API:** FastAPI routes for health, extraction upload, complete analysis, and report retrieval.
- **PDF processing:** PyMuPDF extracts one-indexed page text. OCR is not included.
- **LLM:** Google GenAI Python SDK (`google-genai`) with Gemini. API credentials and model are configured through environment variables.
- **Validation:** Pydantic response models and deterministic Python services validate evidence and compare metrics.
- **Storage:** Completed reports are held in a thread-safe in-memory store in one API process.

```text
backend/
  api/routes/       Upload and analysis endpoints
  schemas/          PDF and analysis response models
  services/         PDF extraction, Gemini, analysis, findings, report store
  main.py           FastAPI application and health route
frontend/
  app.py            Streamlit application
  components/       Sidebar, dashboard, metrics, claims, findings
  utils/            API client, formatting, response validation
  styles/           Custom visual styling
tests/              Extractor, analysis, API, and frontend tests
sample_data/        Airbnb pitch deck used for local validation
outputs/            Genuine sample analysis JSON
.streamlit/         Streamlit configuration, including 20 MB upload limit
.env.example       Safe environment template; copy to the ignored .env file
```

## Environment setup

Use Python 3.11 or newer. From the repository root, create a virtual environment, activate it, and install the pinned dependency ranges:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a local environment file from the placeholder template:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set `GEMINI_API_KEY` to a key from your Google AI Studio project. The template contains a placeholder only. `.env` is listed in `.gitignore`; do not commit credentials.

```dotenv
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
BACKEND_URL=http://127.0.0.1:8000
```

The backend defaults to `gemini-3.8-flash` if `GEMINI_MODEL` is unset. The model can be changed without editing source code. `BACKEND_URL` is optional and defaults to `http://127.0.0.1:8000`.

## Run the application

Open two terminals at the repository root.

Terminal 1, backend:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload
```

Terminal 2, frontend:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run frontend/app.py
```

Open the dashboard at `http://localhost:8501`. FastAPI runs at `http://127.0.0.1:8000`; Swagger UI is at `http://127.0.0.1:8000/docs`.

To override the backend address for the frontend in PowerShell:

```powershell
$env:BACKEND_URL = "http://127.0.0.1:8000"
streamlit run frontend/app.py
```

## API endpoints

| Method and path | Purpose | Request | Main responses |
|---|---|---|---|
| `GET /health` | Reports application status, configured model, and local service availability. Does not call Gemini. | None | `200` |
| `POST /api/v1/upload` | Validates a PDF and returns extracted page text and warnings. | Multipart field `file` | `200`, `413` over 20 MB, `415` unsupported file, `422` unreadable/empty/encrypted PDF |
| `POST /api/v1/analyze` | Runs complete extraction and analysis, or accepts the existing extracted-page JSON form. | Multipart PDF field `file`, or JSON `{ "pages": [...], "extraction_warnings": [...] }` | `200`, `413`, `415`, `422`, `502` Gemini/validation failure, `503` missing Gemini config |
| `GET /api/v1/report/{analysis_id}` | Retrieves a completed report from the current API process. | Path `analysis_id` | `200`, `404` unknown ID |

Analysis reports include `analysis_id`, `filename`, `page_count`, revenue and user metrics, `funding_ask`, `claims`, `inconsistency_findings`, `claim_assessments`, `extraction_warnings`, and `analysis_summary`. In the summary, `claim_count` counts extracted `claims`; `claim_assessment_count` counts assessments; unsupported and unverifiable counts are computed from assessment statuses.

Example PDF request:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/analyze `
  -F "file=@sample_data/airbnb_pitch_deck.pdf;type=application/pdf"
```

## Testing

Install the test runner and runtime dependencies:

```powershell
python -m pip install -r requirements-dev.txt
```

Run the complete suite:

```powershell
python -m pytest -q
```

Run API integration tests separately:

```powershell
python -m pytest -q tests/test_api_integration.py
```

Compile backend and frontend modules:

```powershell
python -m compileall -q backend
python -m compileall -q frontend
```

Run API integration coverage, Streamlit AppTest navigation/report rendering, and full JSON download serialization separately:

```powershell
python -m pytest -q tests/test_api_integration.py
python -m pytest -q tests/test_frontend_app.py
python -m pytest -q tests/test_frontend.py -k json_download
```

Gemini calls are mocked in automated tests. The opt-in real connectivity check is skipped by default; set `RUN_GEMINI_INTEGRATION=1` only when you intend to send a real request and use API quota.

## Known limitations

- Scanned/image-only pages do not receive OCR and may have insufficient text.
- Reports are in memory: IDs are lost after backend restart and are not shared across worker processes.
- Claim assessment uses evidence present in the submitted deck; it is not independent fact-checking.
- Analysis is synchronous from the user perspective and does not expose per-batch progress.
- Authentication, multi-user access controls, and persistent report storage are outside this MVP.
