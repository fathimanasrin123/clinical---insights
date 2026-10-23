# System architecture

```mermaid
flowchart LR
  U[Admin / Doctor / Student] --> N[Next.js web app]
  N -->|HTTPS JSON + multipart| F[FastAPI]
  F --> A[JWT + RBAC]
  F --> P[(PostgreSQL)]
  F --> S[(Protected image volume)]
  F --> M[TorchXRayVision DenseNet121]
  M --> G[Grad-CAM]
  F --> R[ReportLab PDF]
```

## Analysis sequence

```mermaid
sequenceDiagram
  actor User
  participant UI as Next.js
  participant API as FastAPI
  participant DB as PostgreSQL
  participant ML as DenseNet121
  User->>UI: Select de-identified CR/DX
  UI->>API: Create study and upload image
  API->>API: Decode, validate, normalize storage
  API->>DB: Persist study and image metadata
  UI->>API: Start analysis
  API->>ML: Preprocess and infer
  ML-->>API: 18 scores + feature gradients
  API->>API: Apply upstream thresholds; create Grad-CAM
  API->>DB: Store outputs, report, and audit event
  API-->>UI: Completed job
  UI-->>User: Preliminary output + disclaimer
```

## Data flow

```mermaid
flowchart TD
  I[Chest radiograph] --> V[Validation]
  V -->|accepted| X[224x224 grayscale normalization]
  V -->|rejected| E[Explicit validation error]
  X --> D[DenseNet inference]
  D --> O[Raw sigmoid scores]
  O --> T[Per-label thresholds]
  D --> C[Grad-CAM]
  T --> Q[Structured preliminary report]
  T --> S[Rule-based specialty suggestion]
  Q --> H[Doctor review/version]
```

## Entity relationship overview

```mermaid
erDiagram
  USERS ||--o{ IMAGING_STUDIES : owns
  PATIENTS ||--o{ IMAGING_STUDIES : referenced_by
  IMAGING_STUDIES ||--o{ MEDICAL_IMAGES : contains
  IMAGING_STUDIES ||--o{ ANALYSIS_JOBS : runs
  IMAGING_STUDIES ||--o{ AI_PREDICTIONS : produces
  IMAGING_STUDIES ||--o{ IMAGE_ANNOTATIONS : explains
  IMAGING_STUDIES ||--o{ CLINICAL_REPORTS : versions
  IMAGING_STUDIES ||--o{ CLINICAL_REVIEWS : reviewed_by
  USERS ||--o{ CLINICAL_REVIEWS : performs
  USERS ||--o{ AUDIT_LOGS : acts
```

