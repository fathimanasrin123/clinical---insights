# Implementation progress

- [x] Requirements extracted from the supplied review PDF
- [x] Monorepo, environment template, and Docker Compose
- [x] SQLAlchemy schema and initial Alembic migration
- [x] JWT cookie authentication, Argon2 hashing, and role checks
- [x] Study/image upload, validation, ownership, and protected files
- [x] Pretrained chest-anatomy gate rejects blank, photograph, noise, and unsupported non-chest inputs before analysis
- [x] Multi-region body-part selection, persistence, DICOM agreement checks, and model capability registry
- [x] Pinned FleXray pan-anatomy validation for conventional non-chest radiographs
- [x] Fail-closed routing: non-chest studies cannot enter the chest pathology model
- [x] Limited shoulder/elbow/wrist MURA abnormality inference adapter, regional thresholds, Grad-CAM, reporting, and training pipeline
- [x] Real TorchXRayVision DenseNet121 inference with explicit failure mode
- [x] Grad-CAM heatmap and overlay generation
- [x] Structured report, specialty rules, review history, and PDF export
- [x] Database-derived dashboard and admin/audit APIs
- [x] Responsive Next.js interface for all requested screens
- [x] Backend, AI, and Playwright test suites
- [x] Architecture, SRS, API, model, testing, and deployment documentation
- [x] Verified model weights downloaded and real deterministic inference/Grad-CAM test passed locally
- [ ] Site-specific clinical validation (required before any real clinical use)
- [ ] Train, externally evaluate, checksum, and deploy the governed MURA shoulder/elbow/wrist checkpoint

