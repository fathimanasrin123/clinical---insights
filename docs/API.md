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
| Model | `GET /model/info` |

HTTP 401 means no valid session, 403 means the role is insufficient, 404 hides inaccessible object existence, 409 indicates invalid workflow state, 422 rejects invalid content, and 503 means verified model weights are unavailable.

The schema contains all required tables: `users`, `patients`, `imaging_studies`, `medical_images`, `analysis_jobs`, `ai_predictions`, `image_annotations`, `clinical_reports`, `clinical_reviews`, `specialty_rules`, and `audit_logs`. The first migration creates the normalized schema and indexes.

