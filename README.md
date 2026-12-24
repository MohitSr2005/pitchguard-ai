# PitchGuard AI

**AI-Powered Startup Pitch Deck Analyzer**

PitchGuard AI analyzes startup pitch decks and presents structured financial metrics, potential inconsistencies, and business claim assessments with slide-level evidence.

Built using **FastAPI, Streamlit, Python, PyMuPDF, and Google Gemini**, PitchGuard AI helps founders, investors, and analysts examine the information presented in startup pitch decks.

The application extracts key business metrics, identifies potential contradictions, evaluates unsupported claims, and generates structured, evidence-backed analysis reports.

---

## Key Features

- **PDF Extraction:** Upload startup pitch decks in PDF format and extract text page by page using PyMuPDF.
- **AI-Powered Analysis:** Gemini-based structured extraction with configurable models and batched document processing.
- **Financial Intelligence:** Extract revenue, user/customer metrics, funding asks, and business model information.
- **Evidence Validation:** Validate extracted information against exact quotations from the original slide text.
- **Inconsistency Detection:** Identify potential inconsistencies across financial metrics, user figures, funding information, and growth claims.
- **Claim Assessment:** Evaluate business claims based on the supporting evidence available within the submitted deck.
- **Slide-Level References:** Connect extracted metrics and assessed claims to their original slide numbers.
- **Interactive Dashboard:** Explore analysis results through a Streamlit interface.
- **JSON Reports:** Download complete structured analysis reports and retrieve completed reports using their analysis IDs.

---

## Application Screenshots

PitchGuard AI features a clean, modern dashboard designed to make startup pitch deck analysis intuitive and easy to understand.

### 1. Dashboard

The main dashboard provides an overview of PitchGuard AI's capabilities, including financial intelligence, claim verification, and consistency analysis.

![PitchGuard AI Dashboard](docs/screenshots/dashboard.webp.png)

### 2. PDF Upload and Analysis

Upload a startup pitch deck in PDF format and initiate AI-powered analysis. The application extracts document text and evaluates financial metrics and business claims.

![PitchGuard AI PDF Upload](docs/screenshots/pdf-upload.webp.png)

### 3. Financial Metrics and Risk Analysis

Review extracted financial metrics, reporting periods, source slide references, evidence quotations, and potential inconsistencies through the interactive analysis dashboard.

![PitchGuard AI Analysis Results](docs/screenshots/analysis-results.webp.png)

---

## Architecture

PitchGuard AI follows a modular architecture that separates the user interface, API layer, document processing, AI analysis, validation, and report management.

### System Architecture Diagram

```mermaid
flowchart TB
    U(["User"])

    subgraph FRONTEND["Frontend Layer"]
        S["Streamlit Dashboard"]
        UI["UI Components<br/>Metrics · Claims · Findings"]
        CLIENT["API Client<br/>Python Requests"]
        S --> UI
        S --> CLIENT
    end

    subgraph BACKEND["Backend Layer — FastAPI"]
        HEALTH["Health Endpoint"]
        UPLOAD["PDF Upload Endpoint"]
        ANALYZE["Analysis Endpoint"]
        REPORT["Report Retrieval Endpoint"]
        SCHEMA["Pydantic Schemas"]
    end

    subgraph PROCESSING["Document Processing Layer"]
        EXTRACT["PDF Extractor<br/>PyMuPDF"]
        BATCH["Batch Analysis Service"]
    end

    subgraph AI["AI Intelligence Layer"]
        GEMINI["Gemini Client<br/>Google GenAI SDK"]
        VALIDATE["Evidence Validation"]
        INCONSISTENCY["Inconsistency Detector"]
        CLAIM["Claim Assessor"]
    end

    subgraph STORAGE["Report Management"]
        STORE["In-Memory Report Store"]
        JSON["Validated JSON Report"]
    end

    U --> S
    CLIENT --> HEALTH
    CLIENT --> UPLOAD
    CLIENT --> ANALYZE
    CLIENT --> REPORT

    UPLOAD --> EXTRACT
    ANALYZE --> EXTRACT
    EXTRACT --> BATCH
    BATCH --> GEMINI
    GEMINI --> VALIDATE

    VALIDATE --> INCONSISTENCY
    VALIDATE --> CLAIM

    INCONSISTENCY --> SCHEMA
    CLAIM --> SCHEMA
    SCHEMA --> JSON
    JSON --> STORE
    STORE --> REPORT

    REPORT --> CLIENT
    CLIENT --> S
```

### Architecture Workflow

1. **User Interaction:** The user uploads a startup pitch deck through the Streamlit dashboard.
2. **PDF Extraction:** FastAPI receives the PDF, and PyMuPDF extracts text page by page.
3. **Batch Processing:** The analysis service divides the extracted document into manageable batches.
4. **AI Analysis:** Google Gemini processes the batches and extracts structured financial metrics, business claims, and relevant information.
5. **Evidence Validation:** Extracted information is checked against the original PDF text to ensure that supporting quotations are grounded in the source document.
6. **Inconsistency Detection:** Deterministic Python logic identifies potential contradictions across extracted metrics.
7. **Claim Assessment:** Business claims are evaluated using evidence available within the submitted pitch deck.
8. **Report Generation:** Pydantic schemas validate the response structure, and the completed report is stored in memory.
9. **Results Presentation:** Streamlit displays the analysis and provides an option to download the complete JSON report.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Programming Language | Python |
| Frontend | Streamlit |
| Backend | FastAPI |
| AI Model | Google Gemini |
| AI Integration | Google GenAI Python SDK |
| PDF Processing | PyMuPDF |
| Data Validation | Pydantic |
| API Communication | REST APIs, Requests |
| Testing | Pytest, Streamlit AppTest |
| Configuration | Python-dotenv |
| Version Control | Git, GitHub |

---

## Project Structure

```text
pitchguard-ai/
│
├── backend/
│   ├── api/
│   │   └── routes/
│   │       ├── analysis.py
│   │       └── upload.py
│   │
│   ├── schemas/
│   │   └── upload.py
│   │
│   ├── services/
│   │   ├── analysis_service.py
│   │   ├── claim_assessor.py
│   │   ├── gemini_client.py
│   │   ├── inconsistency_detector.py
│   │   ├── pdf_extractor.py
│   │   └── report_store.py
│   │
│   └── main.py
│
├── frontend/
│   ├── components/
│   │   ├── claims.py
│   │   ├── dashboard.py
│   │   ├── findings.py
│   │   ├── metrics.py
│   │   └── sidebar.py
│   │
│   ├── styles/
│   │   └── custom.css
│   │
│   ├── utils/
│   │   ├── api.py
│   │   ├── formatting.py
│   │   └── validation.py
│   │
│   └── app.py
│
├── tests/
│   ├── test_analysis.py
│   ├── test_api_integration.py
│   ├── test_claim_assessor.py
│   ├── test_extractor.py
│   ├── test_frontend.py
│   ├── test_frontend_app.py
│   ├── test_gemini_connectivity.py
│   └── test_inconsistency_detector.py
│
├── docs/
│   └── screenshots/
│       ├── dashboard.webp.png
│       ├── pdf-upload.webp.png
│       └── analysis-results.webp.png
│
├── sample_data/
│   └── airbnb_pitch_deck.pdf
│
├── outputs/
│   └── sample_analysis.json
│
├── .streamlit/
│   └── config.toml
│
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.11 or newer.
- Google AI Studio API key.
- Git.
- Internet connectivity to access the Gemini API.

### 1. Clone the Repository

```bash
git clone https://github.com/MohitSr2005/pitchguard-ai.git
cd pitchguard-ai
```

### 2. Create a Virtual Environment

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

For development and testing:

```powershell
python -m pip install -r requirements-dev.txt
```

### 4. Configure Environment Variables

Create a `.env` file from the example template:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure your Gemini API key:

```dotenv
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
BACKEND_URL=http://127.0.0.1:8000
```

Get your API key from [Google AI Studio](https://aistudio.google.com/).

**Important:** Never commit your actual `.env` file or expose your API key. The `.env` file is excluded through `.gitignore`.

---

## Running the Application

PitchGuard AI uses two separate services: a FastAPI backend and a Streamlit frontend.

Open two terminals from the project root.

### Terminal 1: Start FastAPI Backend

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload
```

Backend:

`http://127.0.0.1:8000`

Swagger API documentation:

`http://127.0.0.1:8000/docs`

### Terminal 2: Start Streamlit Frontend

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run frontend/app.py
```

Frontend dashboard:

`http://localhost:8501`

The frontend communicates with the backend using the `BACKEND_URL` environment variable. Its default value is `http://127.0.0.1:8000`.

To override the backend address for the frontend in PowerShell:

```powershell
$env:BACKEND_URL = "http://127.0.0.1:8000"
streamlit run frontend/app.py
```

---

## API Documentation

The FastAPI backend exposes four primary endpoints.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Checks application and local service availability. |
| POST | `/api/v1/upload` | Validates and extracts text from an uploaded PDF. |
| POST | `/api/v1/analyze` | Performs complete pitch deck analysis. |
| GET | `/api/v1/report/{analysis_id}` | Retrieves a previously completed analysis report. |

### 1. Health Check

```http
GET /health
```

Returns application status, configured model information, and local service availability without making a Gemini request.

### 2. PDF Upload and Extraction

```http
POST /api/v1/upload
```

Accepts a PDF using multipart form data and returns extracted page-wise text and extraction warnings.

### 3. Complete Pitch Deck Analysis

```http
POST /api/v1/analyze
```

Accepts a PDF upload and performs the complete analysis pipeline.

Example using PowerShell:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/analyze `
  -F "file=@sample_data/airbnb_pitch_deck.pdf;type=application/pdf"
```

The response includes:

- Analysis ID and filename.
- Page count.
- Revenue metrics.
- User metrics.
- Funding ask.
- Extracted business claims.
- Inconsistency findings.
- Claim assessments.
- Extraction warnings.
- Analysis summary.

The endpoint also supports the existing extracted-page JSON request format.

### 4. Retrieve Analysis Report

```http
GET /api/v1/report/{analysis_id}
```

Retrieves a completed report using its analysis ID.

Reports remain available only while the backend process that created them is running.

---

## Analysis Capabilities

### Financial Metric Extraction

Identifies financial information presented in pitch decks, including:

- Revenue figures.
- Reporting periods.
- User and customer metrics.
- Funding requirements.
- Business model information.

Extracted values include slide-level source references and supporting quotations.

Ambiguous financial figures are explicitly marked rather than automatically treated as confirmed actual revenue.

### Inconsistency Detection

Uses deterministic Python logic to identify potential contradictions between extracted metrics.

The analysis considers:

- Financial metric comparisons.
- User and customer metric comparisons.
- Growth-related values.
- Reporting periods.
- Metric types and value classifications.

The detector distinguishes between different metric categories to avoid misleading comparisons.

### Claim Intelligence

Evaluates business statements and claims using the evidence available within the submitted pitch deck.

Possible assessment statuses include:

- **Unsupported:** The deck contains the claim but does not provide sufficient corroborating evidence.
- **Unverifiable:** The claim cannot be evaluated using the available measurements or evidence.
- **Supported:** Relevant supporting evidence is identified within the submitted deck.

Each assessment includes an explanation, severity level, and relevant slide references.

These assessments are deck-internal evidence evaluations, not independent external fact-checking.

### Evidence Validation

Extracted quotations are validated against the original extracted page text.

This helps maintain traceability between AI-generated analysis and the source document.

---

## Sample Validation

The application was tested using a genuine Airbnb startup pitch deck.

The analysis successfully identified:

| Metric | Result |
|---|---|
| Pages processed | 11 |
| Revenue identified | $200M |
| Revenue source | Slide 7 |
| Reporting period | 2008–2011 |
| Revenue classification | Ambiguous |
| User metrics | Not identified |
| Funding ask | Not identified |
| Extracted claims | 1 |
| Claim assessments | 5 |
| Unsupported claims | 3 |
| Unverifiable claims | 2 |
| Inconsistency findings | 0 |

One extracted business-model statement:

> We take a 10% commission on each transaction.

The system identified this statement on slide 7 and assessed it as unsupported because the deck did not provide separate corroborating evidence.

The genuine sample analysis is available in `outputs/sample_analysis.json`.

---

## Testing

The project uses Pytest and Streamlit AppTest for automated validation.

Run the complete test suite:

```powershell
python -m pytest -q
```

Run API integration tests:

```powershell
python -m pytest -q tests/test_api_integration.py
```

Run frontend tests:

```powershell
python -m pytest -q tests/test_frontend_app.py
```

Verify JSON download serialization:

```powershell
python -m pytest -q tests/test_frontend.py -k json_download
```

Compile backend and frontend modules:

```powershell
python -m compileall -q backend
python -m compileall -q frontend
```

### Latest Test Results

| Test category | Result |
|---|---|
| Complete pytest suite | 91 passed, 1 skipped |
| API integration tests | 10 passed |
| Streamlit AppTest | 2 passed |
| JSON download serialization | 1 passed |
| Backend compilation | Passed |
| Frontend compilation | Passed |

Gemini requests are mocked during automated tests. The optional real connectivity test is skipped by default.

To enable it intentionally:

```powershell
$env:RUN_GEMINI_INTEGRATION = "1"
python -m pytest -q tests/test_gemini_connectivity.py
```

This sends a real request and may consume API quota.

---

## Known Limitations

- **OCR:** Scanned and image-only PDF pages do not currently receive OCR processing.
- **In-Memory Storage:** Analysis reports are stored in process memory and are lost when the backend restarts.
- **Single-Process Storage:** Reports are not shared across multiple backend worker processes.
- **External Verification:** Claim assessments use evidence within the submitted deck and do not independently verify claims against external sources.
- **Authentication:** Authentication and multi-user access controls are not included in the current MVP.
- **Analysis Progress:** The current API performs synchronous analysis and does not expose real-time per-batch progress.

---

## Future Improvements

Potential future enhancements include:

- OCR support for scanned pitch decks.
- Persistent report storage using PostgreSQL.
- User authentication and secure multi-user workspaces.
- External evidence retrieval for independent claim verification.
- Asynchronous analysis with real-time progress tracking.
- Advanced financial forecasting and valuation analysis.
- Exportable PDF analysis reports.

---

## Author

**Mohit Srivastava**

GitHub: [@MohitSr2005](https://github.com/MohitSr2005)

Project Repository: [PitchGuard AI](https://github.com/MohitSr2005/pitchguard-ai)

---

*PitchGuard AI — Turning startup pitch decks into structured, evidence-backed intelligence.*
