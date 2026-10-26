# API and database guide

All application routes use `/api/v1`. Interactive OpenAPI documentation is generated at `/docs`.

| Area | Methods |
|---|---|
| Authentication | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` |
| Studies | `POST /studies`, `GET /studies`, `GET /studies/{id}`, `POST /studies/{id}/images` |
| Analysis | `POST /studies/{id}/analyze`, `GET /analysis/{job_id}`, `GET /studies/{id}/predictions` |
| Protected media | `GET /studies/{id}/media/{original|heatmap|overlay}` |
| Reports | `GET /studies/{id}/report`, `GET /studies/{id}/report/pdf` |
| Review | `POST /studies/{id}/reviews`, `GET /studies/{id}/reviews` |
| Dashboard | `GET /dashboard/statistics` |
| Administration | `GET/POST /admin/users`, `PATCH /admin/users/{id}`, `GET /admin/audit-logs` |
| Model | `GET /model/info`, `GET /models/registry` |

HTTP 401 means no valid session, 403 means the role is insufficient, 404 hides inaccessible object existence, 409 indicates invalid workflow state, 422 rejects invalid content, and 503 means verified model weights are unavailable.

`POST /studies` accepts a required-enum `body_part` with a backward-compatible default of `chest`. The user-facing choices are chest, shoulder, elbow, and wrist. Regional uploads can be anatomy-validated and stored, but `POST /studies/{id}/analyze` returns HTTP 409 until the verified MURA checkpoint is configured. The registry reports that state through `analysis_available`.

The schema contains all required tables: `users`, `patients`, `imaging_studies`, `medical_images`, `analysis_jobs`, `ai_predictions`, `image_annotations`, `clinical_reports`, `clinical_reviews`, `specialty_rules`, and `audit_logs`. Migration `0002` adds the indexed `imaging_studies.body_part` routing field.

