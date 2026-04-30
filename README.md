# FarsiEPUB

**Convert scanned Persian/Farsi PDFs and images into clean, RTL-correct EPUB e-books.**

[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg)](https://www.python.org/)
[![Django 5.1](https://img.shields.io/badge/Django-5.1-092E20.svg)](https://www.djangoproject.com/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-000000.svg)](https://nextjs.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg)](https://docs.docker.com/compose/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

---

## Features

- **Upload scanned PDFs, searchable PDFs, or images** (JPG, PNG, TIFF, WebP)
- **Automatic detection** -- searchable PDFs use fast text extraction; scanned pages use OCR
- **Persian/Farsi OCR** using Tesseract with the `fas` language model (engine abstraction supports adding PaddleOCR, Surya, and others)
- **Persian text normalization** -- Arabic-to-Persian character mapping, tatweel removal, ZWNJ cleanup, digit normalization
- **RTL-correct EPUB generation** with proper `dir="rtl"` attributes and Persian CSS typography
- **Quality modes** -- Fast (OCR only), Balanced (OCR + normalization), Best (OCR + layout + LLM cleanup)
- **Real-time job progress tracking** via REST API
- **Page-level results** with confidence scores
- **Presigned URL uploads** directly to object storage (MinIO/S3)
- **Celery-based async processing pipeline** with dedicated OCR and cleanup workers
- **JWT authentication** and user management

---

## Architecture

```text
Browser --> Next.js Frontend --> Django REST API --> PostgreSQL
                                       |
                                 MinIO (S3-compat)
                                       |
                                Celery Workers --> Redis
                                       |
                       OCR Pipeline (Tesseract / PyMuPDF)
                                       |
                                EPUB Output --> MinIO
```

The frontend handles user interaction and file uploads (directly to MinIO via presigned URLs). The Django backend manages authentication, job orchestration, and serves results. Celery workers pull tasks from Redis queues and run the OCR/export pipeline asynchronously.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, TanStack Query |
| Backend | Django 5.1, Django REST Framework, PostgreSQL 16 |
| Processing | PyMuPDF, Tesseract OCR (fas), OpenCV, EbookLib |
| Queue | Celery, Redis |
| Storage | MinIO (S3-compatible), boto3 |
| Infra | Docker Compose |

---

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Git

### Setup

1. **Clone the repository:**

   ```bash
   git clone https://github.com/navidzol/farsiEpubConverter.git
   cd farsiEpubConverter
   ```

2. **Create your environment file:**

   ```bash
   cp .env.example .env
   ```

3. **Start all services:**

   ```bash
   docker compose up --build
   ```

4. **Access the application:**

   | Service | URL |
   | --- | --- |
   | Frontend | [http://localhost:3000](http://localhost:3000) |
   | API | [http://localhost:8000](http://localhost:8000) |
   | MinIO Console | [http://localhost:9011](http://localhost:9011) |
   | Flower (Celery monitor) | [http://localhost:5555](http://localhost:5555) |

5. **Register an account, upload a PDF, and watch it process.**

> **Note on ports:** The Docker Compose configuration uses non-standard host ports for infrastructure services (PostgreSQL on 5436, Redis on 6381, MinIO API on 9010, MinIO Console on 9011) to avoid conflicts with services you may already have running locally.

---

## Project Structure

```text
farsiEpubConverter/
├── backend/
│   ├── config/               # Django settings, Celery config, URL routing
│   ├── apps/
│   │   ├── accounts/         # User model, JWT auth, registration
│   │   ├── files/            # File upload, presigned URLs, S3 storage
│   │   ├── jobs/             # Job CRUD, Celery tasks, pipeline orchestration
│   │   └── processing/       # OCR, normalization, EPUB export
│   │       ├── ocr/          # Engine abstraction + Tesseract implementation
│   │       ├── persian/      # Text normalization
│   │       └── export/       # EPUB generation
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/              # Next.js pages (login, register, upload, jobs, dashboard)
│   │   ├── components/       # Reusable UI components (Navbar, DropZone, StatusBadge, etc.)
│   │   ├── lib/              # API client, auth, upload utilities
│   │   └── types/            # TypeScript interfaces
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## API Endpoints

### Auth

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/api/auth/register/` | Register a new user |
| POST | `/api/auth/login/` | Obtain JWT token pair |
| GET | `/api/auth/me/` | Get current user profile |

### Files

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/api/files/presign-upload/` | Get a presigned URL for direct upload to S3/MinIO |
| POST | `/api/files/complete-upload/` | Confirm upload completion and register file |
| GET | `/api/files/` | List uploaded files |

### Jobs

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/api/jobs/` | Create a new conversion job |
| GET | `/api/jobs/` | List all jobs for the current user |
| GET | `/api/jobs/{id}/` | Get job details and status |
| POST | `/api/jobs/{id}/cancel/` | Cancel a running job |
| GET | `/api/jobs/{id}/pages/` | Get page-level OCR results with confidence scores |
| GET | `/api/jobs/{id}/download/` | Download the generated EPUB file |

All endpoints except registration and login require a valid JWT token in the `Authorization: Bearer <token>` header.

---

## Processing Pipeline

Each conversion job passes through the following stages:

1. **Intake** -- Validate the uploaded file, detect its type (PDF vs. image), and count the number of pages.

2. **Text Detection** -- For PDF files, check whether each page contains embedded text. Searchable PDF pages take a fast extraction path using PyMuPDF, skipping OCR entirely.

3. **OCR** -- Render each scanned page as a 300 DPI image and run Tesseract with the `fas` (Farsi/Persian) language model. Results include extracted text, confidence scores, and bounding box data.

4. **Normalization** -- Apply Persian text normalization rules: map Arabic characters to their Persian equivalents (e.g., "ك" to "ک", "ي" to "ی"), remove tatweels, clean up zero-width non-joiners, and normalize digits.

5. **EPUB Export** -- Generate an RTL-correct EPUB file with proper `dir="rtl"` and `lang="fa"` attributes, Persian-appropriate CSS typography, and structured chapter metadata.

---

## Adding a New OCR Engine

The OCR subsystem uses an engine abstraction that makes it straightforward to add new backends. Implement the `OCREngine` base class:

```python
from PIL import Image
from apps.processing.ocr.base import OCREngine, OCRPageResult


class MyCustomEngine(OCREngine):

    @property
    def name(self) -> str:
        return "my-custom-engine"

    def recognize_page(self, image: Image.Image) -> OCRPageResult:
        # Run your OCR logic here
        text = my_ocr_library.extract(image)
        confidence = my_ocr_library.get_confidence()

        return OCRPageResult(
            text=text,
            confidence=confidence,
            engine_name=self.name,
            bbox_data=[],  # Optional bounding box data
        )
```

The `OCREngine` base class is defined in `backend/apps/processing/ocr/base.py`. The `OCRPageResult` dataclass carries the extracted text, a confidence score (0.0--1.0), the engine name, and optional bounding box data for layout analysis.

---

## Environment Variables

These variables are defined in `.env.example`. Copy it to `.env` and adjust values as needed.

| Variable | Default | Description |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | `change-me-in-production` | Django secret key for cryptographic signing |
| `DJANGO_DEBUG` | `True` | Enable Django debug mode (disable in production) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated list of allowed hostnames |
| `POSTGRES_DB` | `farsi_epub` | PostgreSQL database name |
| `POSTGRES_USER` | `farsi_epub` | PostgreSQL username |
| `POSTGRES_PASSWORD` | `farsi_epub_dev` | PostgreSQL password |
| `POSTGRES_HOST` | `postgres` | PostgreSQL hostname (Docker service name) |
| `POSTGRES_PORT` | `5432` | PostgreSQL port inside Docker network |
| `REDIS_URL` | `redis://redis:6379/0` | Redis connection URL |
| `CELERY_BROKER_URL` | `redis://redis:6379/1` | Celery broker URL |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/2` | Celery result backend URL |
| `MINIO_ROOT_USER` | `minioadmin` | MinIO root username |
| `MINIO_ROOT_PASSWORD` | `minioadmin` | MinIO root password |
| `MINIO_BUCKET_NAME` | `farsi-epub` | Default MinIO bucket name |
| `S3_ACCESS_KEY` | `minioadmin` | S3-compatible access key |
| `S3_SECRET_KEY` | `minioadmin` | S3-compatible secret key |
| `S3_BUCKET_NAME` | `farsi-epub` | S3 bucket for file storage |
| `S3_ENDPOINT_URL` | `http://minio:9000` | S3 endpoint URL (internal Docker network) |
| `S3_PUBLIC_URL` | `http://localhost:9010` | Public URL for S3 (used by frontend for uploads) |
| `S3_USE_SSL` | `False` | Whether to use SSL for S3 connections |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api` | API base URL exposed to the frontend |
| `NEXT_PUBLIC_UPLOAD_URL` | `http://localhost:9010` | Upload URL exposed to the frontend |

---

## Developer Commands

```bash
# Start all services
docker compose up --build

# Start in detached mode
docker compose up --build -d

# View logs
docker compose logs -f backend
docker compose logs -f worker-ocr
docker compose logs -f worker-cleanup

# Run Django management commands
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py grant_access user@email.com

# Access Django admin
# http://localhost:8000/admin/

# Monitor Celery tasks
# http://localhost:5555 (Flower dashboard)

# Stop all services
docker compose down

# Stop and remove all data (volumes)
docker compose down -v
```

---

## Roadmap

### Phase 1 -- MVP (current)

- [x] Django + DRF backend with JWT authentication
- [x] Next.js frontend with upload, jobs list, and dashboard
- [x] Tesseract OCR with Farsi language support
- [x] Persian text normalization
- [x] RTL EPUB generation
- [x] Docker Compose local development environment

### Phase 2 -- Accuracy

- [ ] Benchmark PaddleOCR and Surya OCR engines
- [ ] OpenCV preprocessing (deskew, denoise, contrast enhancement)
- [ ] Layout reconstruction (headings, paragraphs, reading order)
- [ ] Text preview and correction before EPUB export
- [ ] LLM-based text cleanup for low-confidence pages
- [ ] Quality reports and metrics

### Phase 3 -- SaaS

- [ ] Credit system and usage tracking
- [ ] Stripe payment integration
- [ ] Rate limiting and abuse control
- [ ] Admin dashboard
- [ ] API keys for programmatic access

### Phase 4 -- Scale

- [ ] GPU worker support for PaddleOCR/Surya
- [ ] Horizontal worker scaling
- [ ] Cloud deployment (AWS/GCP)
- [ ] Mobile app (React Native)

---

## Contributing

Contributions are welcome. Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on how to get started, coding standards, and the pull request process.

---

## License

This project is licensed under the **GNU Affero General Public License v3.0** (AGPL-3.0).

You are free to use, modify, and distribute this software. However, if you run a modified version of this software as a network service, you must make your source code available to users of that service under the same license.

See the [LICENSE](LICENSE) file for the full license text.
