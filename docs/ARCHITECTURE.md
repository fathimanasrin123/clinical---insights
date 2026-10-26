# System architecture

```mermaid
flowchart LR
  U[Admin / Doctor / Student] --> N[Next.js web app]
  N -->|HTTPS JSON + multipart| F[FastAPI]
  F --> A[JWT + RBAC]
  F --> P[(PostgreSQL)]
  F --> S[(Protected image volume)]
  F --> V[Region anatomy validators]
  V --> K[Model capability registry]
  K --> C[TorchXRayVision DenseNet121 - chest]
  K --> M[Local MURA DenseNet169 - shoulder elbow wrist]
  C --> G[Grad-CAM]
  M --> G
  F --> R[ReportLab PDF]
```

## Analysis sequence

```mermaid
sequenceDiagram
  actor User
  participant UI as Next.js
  participant API as FastAPI
  participant DB as PostgreSQL
  participant ML as Regional model adapter
  User->>UI: Select body part and de-identified CR/DX
  UI->>API: Create study and upload image
  API->>API: Decode, validate selected anatomy, normalize storage
  API->>DB: Persist study and image metadata
  API->>API: Check regional model registry
  UI->>API: Start analysis when available
  API->>ML: Preprocess and infer
  ML-->>API: Chest labels or binary abnormality score + gradients
  API->>API: Apply model-specific thresholds; create Grad-CAM
  API->>DB: Store outputs, report, and audit event
  API-->>UI: Completed job
  UI-->>User: Preliminary output + disclaimer
```

## Data flow

```mermaid
flowchart TD
  I[Selected-region radiograph] --> V[Quality + DICOM validation]
  V --> A{Anatomy router}
  A -->|chest| B[ChestX-Det]
  A -->|other CR/DX| F[FleXray]
  B --> K{Capability registry}
  F --> K
  K -->|chest| X[224x224 chest preprocessing]
  K -->|shoulder elbow wrist + checkpoint| Y[320x320 MURA preprocessing]
  K -->|weights unavailable| N[Validated study; no diagnostic output]
  V -->|rejected| E[Explicit validation error]
  X --> D[DenseNet inference]
  Y --> D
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

