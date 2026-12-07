# 🚀 FranchiseOps AI

### Agentic AI Franchise Management System with Performance Monitoring Assistance

\<p align="center">   \<b>Infosys Springboard Virtual Internship 7.0 | Batch 4 | Franchise Track\</b> \</p>

\<p align="center">   \<img src="[https://img.shields.io/badge/Python-3.11-blue?logo=python](https://img.shields.io/badge/Python-3.11-blue?logo=python)" />   \<img src="[https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)" />   \<img src="[https://img.shields.io/badge/Docker-Deployment-2496ED?logo=docker](https://img.shields.io/badge/Docker-Deployment-2496ED?logo=docker)" />   \<img src="[https://img.shields.io/badge/LangGraph-Agentic%20AI-orange](https://img.shields.io/badge/LangGraph-Agentic%20AI-orange)" />   \<img src="[https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite)" />   \<img src="[https://img.shields.io/badge/AI-Copilot-purple](https://img.shields.io/badge/AI-Copilot-purple)" /> \</p>

\<p align="center">   \<b>Transforming Franchise Operations with Agentic AI, Intelligent Automation and Real-Time Business Insights.\</b> \</p>

---

## 📌 About the Project

**FranchiseOps AI** is an intelligent, multi-agent franchise management platform designed to automate, monitor and optimize restaurant franchise operations.

The platform integrates autonomous AI agents, real-time performance monitoring, operational simulations, Retrieval-Augmented Generation (RAG), and an intelligent AI Copilot to support data-driven decision-making across franchise networks.

It enables administrators, franchise owners and store managers to monitor business performance, identify operational issues, analyze trends, manage resources and obtain actionable insights through a unified interface.

As part of **Milestone 4**, the application was integrated into a Docker-based deployment workflow, introducing containerized execution, persistent database storage, AI model caching, GPU support, enhanced administrative security and improved Copilot capabilities.

### 🎯 Project Objectives

- Automate franchise operations using specialized AI agents.
- Monitor outlet performance and detect operational anomalies.
- Provide intelligent insights using live database information.
- Improve business question answering through RAG and taught knowledge.
- Enable operational simulations and what-if analysis.
- Implement secure authentication and role-based access control.
- Deliver a reproducible Docker deployment with persistent storage.

---

## ✨ Key Features

| Feature                      | Description                                           |
| ---------------------------- | ----------------------------------------------------- |
| 🤖 Multi-Agent Architecture  | Seven specialized agents for franchise operations     |
| 🧠 AI Copilot                | Intelligent business question answering               |
| 📊 Live Data Analytics       | SQL-powered insights, reports and visualizations      |
| 📚 RAG Knowledge Base        | Context-aware answers using organizational knowledge  |
| 🎓 Copilot Teaching          | 331 taught questions to improve domain knowledge      |
| 🔍 Intelligent Retrieval     | FAISS, BM25 and multilingual embeddings where enabled |
| 🔄 Operational Simulation    | What-if analysis and scenario simulation              |
| 🚨 Anomaly Detection         | Identifies unusual operational patterns               |
| 🔐 Role-Based Access Control | Secure access based on user roles                     |
| 🐳 Docker Deployment         | Containerized and repeatable application startup      |
| ⚡ GPU Integration            | NVIDIA CUDA support for compatible AI workloads       |
| 💾 Persistent Storage        | Database and model cache retained across restarts     |
| 🛡️ Admin Protection         | Prevents deletion or demotion of the final Admin      |

---

## 🏗️ System Architecture

FranchiseOps AI follows a modular architecture integrating the frontend, backend, agent orchestration, AI intelligence, retrieval systems and persistent storage.

### Architecture Overview

```text
                 USER / ADMIN
                       |
                       v
              FRONTEND INTERFACE
                HTML / CSS / JS
                       |
                       v
               FASTAPI BACKEND
                       |
          +------------+-------------+
          |            |             |
          v            v             v
     AUTHENTICATION  AI COPILOT   DASHBOARDS
       JWT + RBAC        |        ANALYTICS
                        |
             +----------+----------+
             |          |          |
             v          v          v
          SQL ENGINE   RAG       TAUGHT
          LIVE DATA  KNOWLEDGE   ANSWERS
                       BASE
             |          |          |
             +----------+----------+
                        |
                        v
                AI / LLM LAYER
                QWEN 2.5 INSTRUCT
                        |
                        v
                AGENT ORCHESTRATION
                    LANGGRAPH
                        |
       +--------+-------+-------+--------+
       |        |       |       |        |
       v        v       v       v        v
     Outlet  Inventory Staff Marketing Audit
       |        |       |       |        |
       +--------+-------+-------+--------+
                        |
              Feedback & Anomaly
                  Detection
                        |
                        v
               SQLITE DATABASE
                        |
                        v
                DOCKER STORAGE
```

### Core Components

- **Frontend:** Provides the interactive application interface.
- **FastAPI Backend:** Handles application APIs, authentication and business logic.
- **LangGraph:** Coordinates multi-agent workflows.
- **AI Copilot:** Routes questions to SQL, RAG, taught answers and agent findings.
- **RAG Engine:** Retrieves relevant information from the knowledge base.
- **SQLite:** Stores application and operational information.
- **Background Worker:** Executes agent cycles and simulation tasks.
- **Docker:** Packages the application and its runtime dependencies.

---

## 🤖 Seven Specialized AI Agents

The platform incorporates seven specialized agents to manage different aspects of franchise operations.

| Agent                         | Responsibility                                             |
| ----------------------------- | ---------------------------------------------------------- |
| 🏪 Outlet Management Agent    | Monitors outlet performance and operational health         |
| 📦 Inventory Management Agent | Tracks inventory levels and stock-related issues           |
| 👥 Staff Management Agent     | Analyzes workforce and staffing operations                 |
| 📢 Marketing Agent            | Supports marketing analysis and performance monitoring     |
| 🔍 Audit Agent                | Identifies audit-related issues and compliance concerns    |
| ⭐ Customer Feedback Agent     | Analyzes customer feedback and satisfaction                |
| 🚨 Anomaly Detection Agent    | Identifies unusual patterns and operational irregularities |

These agents work together to generate operational insights, identify potential problems and support informed business decisions.

---

## 🧠 AI Copilot – Intelligent Business Assistant

The AI Copilot is one of the central components of FranchiseOps AI.

It enables users to ask natural-language questions about franchise operations and receive answers using multiple information sources.

### Copilot Intelligence Pipeline

**1. SQL-Based Question Answering**

- Retrieves information from live SQLite records.
- Handles operational queries and business metrics.
- Supports filters, rankings and comparisons.
- Generates data-driven answers and charts where supported.

**2. RAG-Based Knowledge Retrieval**

- Retrieves information from policies, SOPs and domain documents.
- Uses FAISS and BM25 where enabled.
- Provides source-supported answers.

**3. Taught Answer Retrieval**

- Uses administrator-taught questions and answers.
- Matches questions using keywords and semantic similarity.
- Supports differently phrased questions.

**4. Agent-Based Insights**

- Uses operational findings from specialized agents.
- Helps explain outlet performance and flagged issues.

**5. LLM-Based Response Generation**

- Uses Qwen 2.5 Instruct in compatible GPU-enabled configurations.
- Generates natural-language answers using retrieved evidence.

**6. Unknown Answer Handling**

- Avoids unsupported answers.
- Returns an appropriate unknown response when information is unavailable.
- Routes unanswered questions to the teaching workflow.

---

## 📚 Milestone 4 – Major Achievements

### Task 1: Docker Deployment

The notebook-based startup workflow was replaced with a repeatable Docker deployment process.

Key implementations:

- Dockerfile and Docker Compose configuration.
- FastAPI application container.
- Background worker integration.
- NVIDIA GPU and CUDA support.
- Persistent SQLite database volume.
- Persistent Hugging Face model cache.
- Environment-based configuration.
- Container health monitoring.
- Administrator account protection.

### Task 2: Teaching 200+ Unanswered Questions

\<summary>331 questions taught | Target: 200+\</summary>

The AI Copilot was expanded with **331 previously unanswered domain-specific questions**, exceeding the target of 200 questions.

Implementation workflow:

1. Identify unanswered questions through the Copilot.
2. Add accurate answers and relevant keywords.
3. Import questions individually or through CSV.
4. Test the questions again using the Copilot.
5. Verify that answers are retrieved correctly, including rephrased questions.

The questions are maintained in `taught_questions.csv`.

### Task 3: AI Copilot Tuning

The Copilot was enhanced through improvements in:

- Intent-based question routing.
- SQL query mapping.
- Synonym recognition.
- Typo correction.
- Taught-answer matching.
- Follow-up question handling.
- Unknown-answer handling.
- Retrieval and response reliability.

### 📊 Copilot Evaluation Results

Documented evaluation results for the Docker OFF-mode configuration:

| Evaluation Metric         |     Result |
| ------------------------- | ---------: |
| Overall Answer Rate       |  **81.8%** |
| Answered Exactly (SQL)    |    **42%** |
| Unanswered Questions      |    **17%** |
| Weak-Match Answers        |      **0** |
| Average Exact Answer Time | **522 ms** |

The documented evaluation identified two unanswered questions, which were directed to the teaching backlog.

---

## 🛠️ Technology Stack

| Category              | Technologies              |
| --------------------- | ------------------------- |
| Programming Languages | Python, JavaScript, SQL   |
| Frontend              | HTML5, CSS3, JavaScript   |
| Backend               | FastAPI, REST APIs        |
| Agent Orchestration   | LangGraph                 |
| AI / LLM              | Qwen 2.5 Instruct         |
| Translation Model     | Facebook NLLB-200         |
| Deep Learning         | PyTorch                   |
| Machine Learning      | Scikit-learn              |
| Retrieval             | FAISS, BM25               |
| Embeddings            | Sentence Transformers     |
| Reranking             | Cross-Encoder             |
| Database              | SQLite                    |
| Authentication        | JWT, RBAC                 |
| Containerization      | Docker, Docker Compose    |
| GPU Acceleration      | NVIDIA CUDA               |
| Model Management      | Hugging Face Transformers |
| Version Control       | Git, GitHub               |

---

## ⚙️ Hardware Modes & AI Deployment

The project documentation describes three hardware execution modes for adapting AI workloads to available resources.

| Mode | Target Hardware                                   | Capabilities                                  |
| ---- | ------------------------------------------------- | --------------------------------------------- |
| FULL | NVIDIA GPU with 12 GB+ VRAM                       | Full language model and translation workloads |
| LITE | NVIDIA GPU with 4–8 GB VRAM or CPU with 16 GB RAM | Smaller or quantized AI models                |
| OFF  | Limited hardware resources                        | SQL, BM25 retrieval and taught answers        |

### Automatic Hardware Selection

In the hardware-adaptive configuration:

- GPU with at least 12 GB VRAM → FULL
- GPU with 4–12 GB VRAM → LITE
- No GPU but at least 16 GB RAM → LITE
- Insufficient resources → OFF

The GPU module can reduce the selected mode when model loading exceeds available memory.

### GPU-Enabled Configuration

The CUDA-enabled deployment supports:

- NVIDIA GPU acceleration.
- PyTorch 2.5.1 with CUDA 12.4.
- Qwen 2.5 Instruct model selection.
- NLLB-200 translation.
- Multilingual embeddings.
- Cross-encoder reranking.
- Persistent Hugging Face model caching.

For GPUs with less than 8 GB VRAM, the documented automatic model selection tries Qwen 2.5 1.5B Instruct first and then the 0.5B model if required.

**Note:** The FULL/LITE/OFF configuration and the CUDA-only deployment configuration are different deployment profiles. Use the environment variables and Compose files matching the actual configuration included in the repository.

---

## 📁 Project Structure

```text
Milestone-4/
│
├── app/
│   ├── server.py
│   ├── worker.py
│   ├── config.py
│   ├── gpu.py
│   ├── authx.py
│   ├── live_engine.py
│   ├── rag.py
│   ├── privacy.py
│   ├── intent_router.py
│   ├── qa.py
│   ├── copilot_pro.py
│   ├── analyst.py
│   │
│   ├── static/
│   │   ├── index.html
│   │   ├── app.js
│   │   ├── style.css
│   │   └── vendor/
│   │
│   └── ... application modules
│
├── Dockerfile
├── docker-compose.yml
├── docker-entrypoint.sh
├── requirements.txt
├── .env.example
├── .dockerignore
├── .gitignore
├── taught_questions.csv
├── kb/
├── screenshots/
├── presentation/
└── README.md
```

Additional deployment and evaluation files may include:

- `docker-compose.gpu.yml`
- `requirements-ai.txt`
- `entrypoint.sh`
- `copilot_suite.py`
- `copilot_eval.py`
- `spot_check.py`
- `benchmark_modes.py`
- `selftest.py`

---

## 💻 Installation & Deployment

### Prerequisites

Before starting, install:

- Windows 10/11.
- Git for Windows.
- Docker Desktop.
- WSL 2.
- NVIDIA GPU driver for CUDA-enabled deployment.
- Internet connectivity.
- Sufficient free disk space for Docker images and AI models.

### Step 1: Verify Installation

Open Windows PowerShell:

```powershell
wsl --status
docker version
docker compose version
nvidia-smi
```

For GPU deployment, verify that NVIDIA GPU information is available.

### Step 2: Clone Repository

```powershell
cd "$env:USERPROFILE\Desktop"

git clone https://github.com/Dhanush-R-13/infosys-franchise-ai.git

cd ".\infosys-franchise-ai\Milestone-4"
```

### Step 3: Configure Environment

```powershell
Copy-Item .env.example .env

notepad .env
```

Update the administrator password and other required configuration values.

### Step 4: Validate Configuration

```powershell
docker compose config --quiet
```

### Step 5: Build and Start

```powershell
docker compose up --build -d
```

### Step 6: Check Container Status

```powershell
docker compose ps
```

### Step 7: Monitor Logs

```powershell
docker compose logs -f app
```

### Step 8: Open Application

Open your browser:

[**http://localhost:8000**](http://localhost:8000)

The interface may become available before all AI models finish downloading. Check Admin → GPU & models to monitor their status.

---

## 🔑 Demo Login Credentials

When `DEMO_MODE=1`, the application initializes the following demonstration accounts on a fresh database.

| Role            | Email                                                | Password   |
| --------------- | ---------------------------------------------------- | ---------- |
| Admin           | [admin@infosys.com](mailto\:admin@infosys.com)       | Admin\@123 |
| Franchise Owner | [owner@infosys.com](mailto\:owner@infosys.com)       | Demo\@1234 |
| Store Manager   | [manager@infosys.com](mailto\:manager@infosys.com)   | Demo\@1234 |
| Staff           | [staff@infosys.com](mailto\:staff@infosys.com)       | Demo\@1234 |
| Customer        | [customer@infosys.com](mailto\:customer@infosys.com) | Demo\@1234 |

**Security:** These credentials are for demonstration purposes only. Change administrator credentials before using real data. Disable demo account initialization when appropriate.

---

## 🔐 User Management & Security

FranchiseOps AI implements authentication and role-based authorization.

### Supported Roles

- Admin
- Franchise Owner
- Store Manager
- Staff
- Customer

### Admin → Users & Access

Administrators can:

- Create and manage accounts.
- Search users by username or email.
- Change account roles.
- Lock and unlock accounts.
- Assign outlet-level access.
- Delete eligible accounts.

### Final Administrator Protection

The backend implements server-side safeguards to ensure that the final remaining Admin cannot be demoted or deleted.

Another account must first be promoted to Admin before removing the existing final Admin.

---

## 💾 Database & Persistent Storage

Docker Compose uses named volumes to preserve application data.

| Volume                | Container Path        | Contents                            |
| --------------------- | --------------------- | ----------------------------------- |
| franchiseops_data     | `/data`               | SQLite database and runtime secrets |
| franchiseops_hf_cache | `/models/huggingface` | Downloaded models and cache         |

Persistent volumes allow the application to retain data after:

- Container restarts.
- Application rebuilds.
- Docker Compose shutdown.
- System reboots.

### Database Backup

Create a consistent SQLite backup:

```powershell
docker compose exec -T app python -c "import sqlite3,config; s=sqlite3.connect(config.DB_PATH); d=sqlite3.connect('/data/franchise_database.backup.db'); s.backup(d); d.close(); s.close(); print('Database backup created')"
```

Copy the backup to Windows:

```powershell
$container = (docker compose ps -q app).Trim()

docker cp "${container}:/data/franchise_database.backup.db" ".\franchise_database.backup.db"
```

**Important:** Never run `docker compose down -v` unless you intentionally want to delete persistent volumes.

---

## 🧪 Verification & Testing

### Application Health Check

```powershell
Invoke-RestMethod http://localhost:8000/api/health | ConvertTo-Json -Depth 8
```

### Verify CUDA Availability

```powershell
docker compose exec app python -c "import torch; print('CUDA available:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'No GPU detected')"
```

### Verify NVIDIA GPU Inside Container

```powershell
docker compose exec app nvidia-smi
```

### Application Testing Checklist

- [ ] Docker container starts successfully.
- [ ] Application interface loads.
- [ ] Admin authentication works.
- [ ] Role-based access restrictions work.
- [ ] Unauthorized access returns HTTP 403.
- [ ] Seven operational agents are available.
- [ ] Agent simulation works.
- [ ] AI Copilot retrieves live SQL information.
- [ ] Copilot generates charts where supported.
- [ ] RAG responses provide source references.
- [ ] Taught answers are retrieved correctly.
- [ ] Unknown questions are handled appropriately.
- [ ] Admin account safeguards work.
- [ ] Database persists after container restart.
- [ ] GPU and AI model status are correctly reported.

---

## 🖼️ Application Screenshots

Add your actual Milestone 4 screenshots inside the `screenshots/` directory.

### 1. Docker Deployment



### 2. System Health Check



### 3. GPU & Models



### 4. AI Copilot – Business Insights



### 5. RAG-Based Answers



### 6. Teach Copilot – 331 Questions



### 7. Copilot Evaluation



### 8. Agent Simulation



*Replace these example image paths with the actual filenames in your repository.*

---

## 🧰 Useful Docker Commands

| Task               | Command                                     |
| ------------------ | ------------------------------------------- |
| Start application  | `docker compose up -d`                      |
| Build application  | `docker compose up --build -d`              |
| Check services     | `docker compose ps`                         |
| View logs          | `docker compose logs -f app`                |
| Last 100 logs      | `docker compose logs --tail 100 app`        |
| Restart            | `docker compose restart app`                |
| Rebuild            | `docker compose up -d --build`              |
| Recreate container | `docker compose up -d --force-recreate app` |
| Container shell    | `docker compose exec app bash`              |
| Stop containers    | `docker compose down`                       |

---

## 🛠️ Troubleshooting

| Issue                              | Solution                                                            |
| ---------------------------------- | ------------------------------------------------------------------- |
| Docker command not recognized      | Install Docker Desktop and verify PATH                              |
| Docker daemon unavailable          | Start Docker Desktop and wait for Engine running                    |
| Compose file not found             | Navigate to the Milestone-4 directory                               |
| Port 8000 already in use           | Change `APP_PORT` in `.env`                                         |
| CUDA unavailable                   | Update NVIDIA drivers and verify WSL 2 GPU support                  |
| GPU not visible inside container   | Verify Docker GPU configuration                                     |
| Models stuck downloading           | Check internet connectivity and application logs                    |
| Container exits unexpectedly       | Inspect Docker logs                                                 |
| Incorrect Admin credentials        | Verify `.env` administrator settings                                |
| Copilot does not answer a question | Add the correct answer through Teach Copilot                        |
| Application runs slowly            | Use an appropriate hardware mode and close unnecessary applications |

---

## 📦 Repository Hygiene

Do not commit:

- `.env` files.
- Passwords or API tokens.
- SQLite database files or backups.
- Hugging Face model weights.
- Model cache directories.
- Python virtual environments.
- Temporary logs and generated files.

Before committing:

```powershell
git status
```

Ensure `.gitignore` and `.dockerignore` exclude sensitive and unnecessary files.

---

## 👥 Team Contributions

**Infosys Springboard Virtual Internship 7.0 – Batch 4**

| Team Member    | Role / Focus                                   | Contribution                                                                                                                             |
| -------------- | ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Aadi Akshay      | RAG Sources, Docker Deployment & Documentation | Organized RAG source coverage, Docker packaging, CUDA/GPU deployment, persistent storage, Admin safeguards and deployment documentation. |
| Pullaiahgari Lahari         | AI Copilot                                     | Worked on Copilot tuning and answer behaviour.                                                                                           |
| Shruti       | Agent Simulation & Integration                 | Improved agent simulations and integrated Milestone 2 work into the combined application.                                                |
| palak      | Copilot Teaching, Domain Q&A, UI Enhancement & Presentation                | Prepared and taught 200+ previously unanswered
Contributed to UI enhancements and presentation. questions to improve Copilot knowledge coverage.                                          |

### 🎓 Project Mentor

**Mohamed Sipli M**

Infosys Springboard Virtual Internship 7.0

---

## 🚀 Future Enhancements

Potential future improvements include:

- Advanced predictive analytics for franchise performance.
- More intelligent agent collaboration.
- Enhanced multilingual Copilot capabilities.
- Improved real-time anomaly detection.
- Expanded business intelligence dashboards.
- Automated report generation.
- Scalable deployment for larger franchise networks.

---

## 🏁 Project Outcome

FranchiseOps AI brings together **Agentic AI, multi-agent orchestration, Retrieval-Augmented Generation, intelligent business analytics and Docker-based deployment** into a unified franchise management platform.

Through Milestone 4, the project advances toward a more reliable and reproducible application with persistent storage, GPU-enabled AI workloads, improved Copilot answering capabilities, expanded domain knowledge and stronger administrative security.

The integration of seven specialized agents and an intelligent Copilot demonstrates how AI can support operational efficiency, business monitoring and data-driven decision-making in franchise management.

---

\<p align="center">
&#x20; \<b>Built with dedication as part of Infosys Springboard Virtual Internship 7.0 – Batch 4.\</b>
\</p>

\<p align="center">
&#x20; ⭐ If you find this project interesting, consider giving the repository a star!
\</p>
