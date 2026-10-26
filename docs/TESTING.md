# Testing and deployment

## Automated coverage

- Backend: login, account state, RBAC, study ownership, database-derived dashboard counts, corrupt/blank/color/wrong-region image rejection, chest and pan-anatomy mask acceptance rules, fail-closed regional model routing, specialty rules, safe report wording, and preprocessing dimensions.
- AI: deterministic real-weight inference and heatmap alignment are opt-in with `RUN_MODEL_TEST=1`.
- Frontend: Playwright checks the login experience, safety language, and validation.

## Deployment checklist

1. Copy `.env.example` to `.env`; replace the database password and JWT secret.
2. Restrict CORS to the deployed HTTPS origin and set secure cookies.
3. Run `docker compose up --build`; wait for all health checks.
4. Create the initial admin with `python -m app.cli` inside the backend container.
5. Perform a first analysis to fetch/cache the verified weights.
6. Run `pytest`, Playwright, and the real-model test on the target hardware.
7. Configure encrypted backups, retention, TLS, monitoring, and incident procedures.
8. Complete local ethics/privacy review and clinical validation before involving any real clinical workflow.

## Manual acceptance flow

Log in as Student → upload a de-identified CR/DX → confirm analysis and overlay → download demo report → verify another student cannot access it. Log in as Doctor → edit and approve/reject → confirm new report/review version. Log in as Admin → manage users and inspect statistics/audit logs.

