# Root README Integration Content (Milestone 4 Update)

Use the section below to update the repository root `README.md` alongside team review:

---

## Milestone 4 – Dockerized FranchiseOps AI & Copilot Hardening

FranchiseOps AI now ships in `Milestone-4/` as a non-root containerized FastAPI + background worker platform with hardware-aware AI execution modes (`auto`, `full`, `lite`, `off`), role-based access control, offline ECharts/Leaflet UI bundles, and validated static/RAG knowledge.

### Key Deliverables (`Milestone-4/`)
- **Docker Packaging:** `Dockerfile`, `docker-compose.yml`, `docker-compose.gpu.yml`, `entrypoint.sh`, `requirements.txt`, `.env.example`, `.dockerignore`
- **Hardware Mode Router (`app/gpu.py`):**
  - `FULL`: NVIDIA CUDA GPU (`>= 12 GB` VRAM) running `Qwen2.5` + `NLLB-200` + MiniLM embedder/reranker
  - `LITE`: Quantized GPU (`>= 4 GB` VRAM, 4-bit `bitsandbytes` / GGUF) or CPU (`>= 16 GB` RAM GGUF)
  - `OFF`: Safe zero-download mode (`SQL`, `233` taught Q&As, 8 agents, Digital Twin, BM25 RAG)
  - `AUTO`: Automatic hardware probe with graceful `FULL -> LITE -> OFF` fallback surfaced in `/api/health` and Admin System Check
- **Copilot & RBAC Benchmarks (`Milestone-4/tests/results/`):**
  - 20-Question Benchmark (Docker `AUTO -> OFF`): **`94.7%`** in-scope (`18/19`), **`95.0%`** overall (`19/20`), `B-16` Hindi **BLOCKED** (`AI_MODE=off` / no NLLB)
  - Security & RBAC: **`13/13 PASS`** | Regression: **`32/32 PASS`** | Functional Suite: **`40/41 PASS`** (`REG-06` verified isolated after burst throttle)
- **Dataset Export:** `Milestone-4/taught_questions.csv` (`233` unique questions = `60` M3 base + `173` validated Milestone-4 questions)

### Run with Docker
```bash
cd Milestone-4
cp .env.example .env
AI_MODE=auto IMPORT_VALIDATED_TAUGHT=1 docker compose up -d --build
# Open http://localhost:8000 (health check: http://localhost:8000/api/health)
```
