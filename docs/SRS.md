# Software Requirements Specification

## Purpose and scope

Clinical Insights turns a de-identified chest CR/DX image into model scores, a model-influence visualization, a structured preliminary report, a specialty suggestion, and an auditable clinician review. It supports education and research only.

## Actors

- **Administrator:** manages users, views aggregate statistics, audit logs, and model metadata.
- **Doctor:** uploads studies, reviews original images and model output, edits the report, and approves or rejects it.
- **Student/Demo user:** uploads de-identified demonstrations and accesses only owned studies. Cannot approve reports.

## Functional requirements

| ID | Requirement | Implementation |
|---|---|---|
| FR-01 | Secure login/logout/current-user | HttpOnly JWT cookie, Argon2 hash |
| FR-02 | Validate and store chest radiographs | JPEG, PNG, frontal chest CR/DX DICOM; decode, color, dimensions, contrast, and pretrained anatomical segmentation gate |
| FR-03 | Run trained model or fail explicitly | TorchXRayVision pretrained weights; HTTP 503 on load failure |
| FR-04 | Show scores and explainability | 18 verified labels, thresholds, Grad-CAM/overlay |
| FR-05 | Generate preliminary report | Stored observations, specialty mapping, PDF |
| FR-06 | Clinician review | Doctor-only approval/rejection and version history |
| FR-07 | Persistent history and dashboard | PostgreSQL queries; no invented metrics |
| FR-08 | Administration and audit | User lifecycle and event log APIs |

## Non-functional requirements

- Responsive layout down to mobile widths; keyboard-accessible native controls.
- Server-side authorization on every protected object route.
- No silently accepted unsupported modality or non-chest input, fake prediction, or fabricated performance metric.
- Persistent relational storage and durable upload/model volumes in Docker Compose.
- Clear intended-use and uncertainty language in the UI and report.

## Out of scope / planned

- CT, MRI, ultrasound, lateral-view validation, treatment advice, automatic referral booking, PACS/RIS integration, and regulatory certification.
- Hospital-specific calibration and prospective clinical validation.
- Production password-reset email provider. Admin password reset is implemented as an authenticated password replacement; a tokenized email flow requires an external mail service.

