# Software Requirements Specification

## Purpose and scope

Clinical Insights validates and routes de-identified chest, shoulder, elbow, and wrist CR/DX images. Chest produces its existing multi-label signals. The selected upper-extremity regions produce a binary MURA abnormality signal when a locally validated checkpoint is configured. Both paths support model-influence visualization, a structured preliminary report, specialty suggestion, and auditable clinician review. It supports education and research only.

## Actors

- **Administrator:** manages users, views aggregate statistics, audit logs, and model metadata.
- **Doctor:** uploads studies, reviews original images and model output, edits the report, and approves or rejects it.
- **Student/Demo user:** uploads de-identified demonstrations and accesses only owned studies. Cannot approve reports.

## Functional requirements

| ID | Requirement | Implementation |
|---|---|---|
| FR-01 | Secure login/logout/current-user | HttpOnly JWT cookie, Argon2 hash |
| FR-02 | Validate and store declared-region radiographs | JPEG, PNG, CR/DX DICOM; decode, color, dimensions, contrast, metadata agreement, and regional anatomical segmentation gate |
| FR-02A | Route studies by body part | Persist the selected region and use a fail-closed capability registry; never run a study through an unrelated pathology model |
| FR-03 | Run trained model or fail explicitly | TorchXRayVision chest weights or validated local MURA checkpoint; HTTP 503 on load failure |
| FR-04 | Show scores and explainability | 18 verified labels, thresholds, Grad-CAM/overlay |
| FR-05 | Generate preliminary report | Stored observations, specialty mapping, PDF |
| FR-06 | Clinician review | Doctor-only approval/rejection and version history |
| FR-07 | Persistent history and dashboard | PostgreSQL queries; no invented metrics |
| FR-08 | Administration and audit | User lifecycle and event log APIs |

## Non-functional requirements

- Responsive layout down to mobile widths; keyboard-accessible native controls.
- Server-side authorization on every protected object route.
- No silently accepted unsupported modality or wrong-region input, fake prediction, or fabricated performance metric.
- Persistent relational storage and durable upload/model volumes in Docker Compose.
- Clear intended-use and uncertainty language in the UI and report.

## Out of scope / planned

- CT, MRI, ultrasound, mammography, dental radiography, treatment advice, automatic referral booking, PACS/RIS integration, and regulatory certification.
- Body parts outside chest, shoulder, elbow, and wrist remain outside the user-facing findings workflow.
- Hospital-specific calibration and prospective clinical validation.
- Production password-reset email provider. Admin password reset is implemented as an authenticated password replacement; a tokenized email flow requires an external mail service.

