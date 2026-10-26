# AI Assistant Clinical Insights

An end-to-end academic clinical decision-support prototype for chest radiographs. It validates CR/DX uploads, runs a genuine pretrained DenseNet-121 through TorchXRayVision, produces Grad-CAM visualizations, creates a preliminary report and specialty suggestion, and preserves clinician review history.

> **AI-Generated Preliminary Report – Not a Confirmed Diagnosis.** This software is a final-year engineering prototype, not a medical device. It must not be used to diagnose, exclude, or treat disease.

## What is implemented

- Next.js App Router UI with Tailwind, accessible forms, TanStack Query, Recharts, and Lucide icons
- FastAPI REST API, SQLAlchemy, Alembic, PostgreSQL, JWT HttpOnly-cookie sessions, Argon2, and role-based access
- Administrator, Doctor, and Student/Demo roles; students can access only their own studies
- JPEG/PNG/DICOM validation (DICOM limited to frontal chest `CR`/`DX`), randomized protected storage, size/resolution/color/contrast checks
- Pretrained ChestX-Det PSPNet input gate requiring plausible bilateral lungs and central thoracic anatomy before any pathology inference
- Real `densenet121-res224-all` inference, its verified 18-label set and upstream operating thresholds
- Grad-CAM heatmap and overlay generated from DenseNet’s final dense block
- Versioned AI and doctor-edited reports, rule-based specialty suggestions, ReportLab PDF output, and audit logs
- Database-derived dashboard, search/filterable history, model information, and user management
- Pytest and Playwright tests plus reproducible patient split/evaluation utilities

## Quick start with Docker

Requirements: Docker with Compose, at least 4 GB free RAM, and internet access for the first model-weight download.

```bash
cp .env.example .env
# Edit .env: use strong POSTGRES_PASSWORD and JWT_SECRET values.
docker compose up --build
```

Create the first administrator in a second terminal. The command prompts for the password so it is not stored in shell history:

```bash
docker compose exec backend python -m app.cli create-user \
  --email admin@example.edu --name "Project Admin" --role admin
```

Open http://localhost:3000. API documentation is at http://localhost:8000/docs and health is at http://localhost:8000/health.

The first upload downloads the public ChestX-Det anatomy-validator weights, and the first analysis downloads the pathology-classifier weights into the persistent `model_cache` volume. If verified weights cannot load, the API returns HTTP 503; it never substitutes random or hardcoded results.

## Local development

Backend (Python 3.11 recommended): Terminal 1

```bashy
python3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
$env:DATABASE_URL = "sqlite:///./clinical_insights.db"
cd backend
alembic upgrade head
python -m app.cli create-user --email admin@example.com --name "Admin User" --role admin
uvicorn app.main:app --reload
```

`
Frontend: Terminal 2

```bash
cd frontend
npm install
npm run dev
```

## Tests

```bash
cd backend && pytest -q
cd frontend && npm run test:e2e
```

The real-weight determinism/heatmap test is intentionally opt-in because it downloads a large external artifact:

```bash
cd backend && RUN_MODEL_TEST=1 pytest tests/test_ml.py -q
```

No local accuracy claim is included. To create legitimate evaluation results, prepare a governed CSV of held-out scores with `patient_id,label,target,score,threshold`, then run:

```bash
python ml/evaluation/evaluate.py predictions.csv --out evaluation.json
```

## Security and privacy

- Use only synthetic or properly de-identified radiographs.
- Images have no public URL; media routes enforce ownership/RBAC.
- Secrets are environment supplied and `.env` is ignored.
- Production deployments must enable TLS, set `COOKIE_SECURE=true` (wire this into the environment), restrict `CORS_ORIGINS`, rotate secrets, encrypt volumes, and establish retention/backup policies.
- DICOM metadata is not persisted; accepted DICOM pixels are converted to PNG.

## Documentation

- [SRS and functional requirements](docs/SRS.md)
- [Architecture and diagrams](docs/ARCHITECTURE.md)
- [API and data model](docs/API.md)
- [AI model, datasets, evaluation, and limitations](docs/AI_MODEL.md)
- [Testing and deployment](docs/TESTING.md)

The supplied review deck informed the project purpose and workflow. Where it proposed multiple modalities, this implementation narrows scope to chest CR/DX because the selected model is not trained to process CT or MRI.
