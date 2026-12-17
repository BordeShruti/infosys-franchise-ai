# FranchiseOps AI
### Agentic AI Platform for Intelligent Franchise Operations

**Infosys Springboard Internship 7.0 · Batch 4**

FranchiseOps AI is a web-based franchise operations and decision-support platform that combines operational analytics, specialised AI agents, an evidence-driven AI Copilot, approval workflows, and scenario simulation. It is designed to help franchise teams monitor outlet performance, identify operational risks, investigate issues, and make informed decisions through a single dashboard.

> **Project scope:** This repository contains a working demonstration built with seeded and simulated operational records, together with data-import and feed capabilities. Unless external POS, HR, inventory, or other business systems have been connected and validated, dashboard values should be treated as demonstration data rather than verified production figures.

---

## Table of Contents

- [Project at a Glance](#project-at-a-glance)
- [Why FranchiseOps AI](#why-franchiseops-ai)
- [Platform Capabilities](#platform-capabilities)
- [Multi-Agent Intelligence](#multi-agent-intelligence)
- [AI Copilot](#ai-copilot)
- [Digital Twin and Scenario Lab](#digital-twin-and-scenario-lab)
- [Application Architecture](#application-architecture)
- [Technology Stack](#technology-stack)
- [Repository Layout](#repository-layout)
- [Getting Started with Google Colab](#getting-started-with-google-colab)
- [Running the Application with Docker](#running-the-application-with-docker)
- [Hardware and Model Availability](#hardware-and-model-availability)
- [User Roles and Demo Access](#user-roles-and-demo-access)
- [Knowledge Base and Copilot Training Data](#knowledge-base-and-copilot-training-data)
- [Screenshots and Demonstration Evidence](#screenshots-and-demonstration-evidence)
- [Python Packages](#python-packages)
- [Project Deliverables](#project-deliverables)
- [Team and Mentor](#team-and-mentor)
- [Development Challenges](#development-challenges)
- [Known Constraints and Planned Improvements](#known-constraints-and-planned-improvements)
- [License](#license)

---

## Project at a Glance

FranchiseOps AI brings several parts of franchise administration into one workspace. Instead of reviewing outlet, inventory, staffing, marketing, audit, and customer-feedback information separately, users can view related indicators together and investigate issues with support from AI-driven analysis.

The platform is built around five connected capabilities:

1. **Operational visibility:** A dashboard for outlet-level and network-level information.
2. **Agent-based analysis:** Eight specialist agents examine different operational areas.
3. **Controlled decision workflows:** Recommendations can pass through policy checks and human approvals.
4. **Evidence-aware assistance:** The Copilot can answer using structured database information, agent findings, retrieved documents, or reviewed answers.
5. **Scenario exploration:** Digital Twin simulators let users test hypothetical changes against a private scenario copy.

The application also provides role-based access, audit records, data-feed handling, reporting, and administrative tools.

## Why FranchiseOps AI

### The operational challenge

A franchise network may rely on different systems and teams to manage sales, stock, workforce, campaigns, customer feedback, and compliance. When these areas are reviewed independently, it can be harder to understand how one issue affects another.

Common challenges include:

- Finding outlets whose performance is beginning to decline.
- Detecting stock shortages and workforce gaps before they disrupt operations.
- Understanding whether customer complaints are isolated or recurring.
- Connecting audit observations with operational performance.
- Deciding which recommendations can be handled automatically and which need approval.
- Locating the procedure or policy relevant to a particular decision.
- Maintaining a traceable record of actions, approvals, and follow-up.

### Our approach

FranchiseOps AI addresses these challenges through a connected workflow:

1. **Bring information together** from application records, demonstration datasets, supported CSV/JSON imports, and configured feeds.
2. **Run focused analysis** through eight specialist agents coordinated by an Intelligence Engine.
3. **Highlight operational priorities** using health indicators, risk classifications, and suggested actions.
4. **Apply governance** through user permissions, approval stages, policy checks, and audit history.
5. **Make information easier to access** with a Copilot that selects an appropriate evidence source for each question.
6. **Test possible changes safely** using scenario simulators that operate on a private copy rather than modifying the live operational database.

---

## Platform Capabilities

| Module | Description |
|---|---|
| **Command Center** | Presents network KPIs, outlet health, alerts, open actions, trends, and a geographic outlet view. |
| **Outlet Management** | Provides outlet profiles, performance categories, health details, and outlet-level trends. |
| **Inventory** | Displays stock coverage, demand indicators, stockout exposure, reorder suggestions, and purchase-order workflows. |
| **Workforce** | Covers attendance, overtime, staffing concerns, and model-estimated attrition risk. |
| **Marketing** | Supports campaign performance review, customer segmentation, conversion analysis, and ROI insights. |
| **Audit and Compliance** | Organises inspection information, audit results, findings, and corrective actions. |
| **Customer Feedback** | Examines ratings, complaint patterns, sentiment, and service-recovery opportunities. |
| **Outlet Map** | Shows outlet locations alongside health indicators and operational tickets. |
| **Data Feed Center** | Provides supported data-ingestion routes, validation, and feed-status information. |
| **Approvals and Actions** | Tracks recommendations, approval queues, assigned owners, policy checks, escalation, and action history. |
| **AI Copilot** | Answers operational questions using SQL, agent findings, knowledge retrieval, and administrator-reviewed answers. |
| **Knowledge Base** | Makes sample procedures and imported knowledge passages available for retrieval. |
| **Digital Twin** | Offers six scenario tools for inventory, workforce, outlet P&L, marketing, customer sentiment, and audit readiness. |
| **Administration** | Includes runtime diagnostics, account and role management, Copilot teaching, insights, system checks, and data governance. |
| **Reports and Notifications** | Supports operational reporting and notification workflows. External email or messaging channels need their respective integrations and credentials. |

Additional account capabilities include registration, profile management, account locking, outlet-scoped permissions, and a backend safeguard that protects the final remaining Admin account from deletion or demotion.

---

## Multi-Agent Intelligence

The Franchise configuration contains **eight specialised agents**. The planner chooses relevant agents for a user request or scheduled analysis cycle. Their findings are brought together by the Intelligence Engine, which can request additional analysis when a result indicates a higher level of risk.

| Agent | Area of responsibility | Approach used |
|---|---|---|
| **Outlet Agent** | Reviews outlet performance and assigns performance groupings. | K-Means segmentation and operational indicators. Contributes 30% to the configured outlet health score. |
| **Inventory Agent** | Checks stock coverage, demand exposure, and replenishment requirements. | Demand and coverage calculations, lead-time checks, and reorder rules. Contributes 20% to the health score. |
| **Staff Agent** | Examines attendance, overtime, staffing conditions, and attrition risk. | Logistic Regression attrition model with attendance and staffing rules. Contributes 20% to the health score. |
| **Marketing Agent** | Evaluates campaign outcomes and customer groups. | Campaign ROI calculations and K-Means customer segmentation. Contributes 15% to the health score. |
| **Audit Agent** | Reviews inspection outcomes and identifies compliance issues. | Audit thresholds, risk classification, and corrective-action rules. Contributes 15% to the health score. |
| **Feedback Agent** | Identifies sentiment signals and repeated customer concerns. | VADER sentiment analysis and complaint-category analysis. |
| **Anomaly Agent** | Detects unusual patterns in the available operational data. | Isolation Forest and rule-based threshold checks. |
| **Digest Agent** | Combines findings into a management-oriented summary. | Aggregation of agent outputs and summary generation. |

### Agent coordination

The planner does not need to run every agent for every request. It can select a relevant group and expand the analysis when the first results suggest that another operational area should be examined.

Examples of configured re-planning paths include:

- An inventory concern can lead to additional Marketing analysis.
- A serious audit finding can trigger Staff and Feedback analysis.
- An outlet-performance concern can lead to further Inventory and Staff checks.

### Outlet health calculation

The configured health score combines five operational dimensions:

```text
Outlet Health Score =
    (0.30 × Outlet Score)
  + (0.20 × Inventory Score)
  + (0.20 × Staff Score)
  + (0.15 × Marketing Score)
  + (0.15 × Audit Score)
```

Feedback, Anomaly, and Digest provide additional observations, alerts, and summaries. They are not separate weighted inputs in this formula.

### Recommendation and approval lifecycle

Agent findings may result in proposed actions or operational tickets. The policy layer checks whether an action is eligible for automatic handling or must be reviewed by an authorised person. Depending on the configured rule, the workflow can include approval stages, four-eyes checks, ownership, service-level targets, escalation, and audit logging.

A recommendation or ticket represents a proposed or tracked action. It should only be described as an externally completed action when the relevant execution handler has actually completed successfully.

---

## AI Copilot

The AI Copilot is designed to choose an answer route based on the kind of question being asked. It can use structured operational records, agent analysis, knowledge documents, or administrator-taught responses.

### 1. Structured data questions

- Uses application database records through read-only and whitelisted query logic.
- Supports appropriate counts, rankings, comparisons, outlet values, and other structured questions.
- Can display query results as tables and create charts when the returned data is suitable.
- Grounds numerical responses in database results rather than relying on generated estimates.

### 2. Agent-supported questions

- Uses relevant agent findings for questions involving explanation, operational priorities, or recommendations.
- Can refer to recent decision and agent-cycle information.
- May trigger a new analysis cycle when the runtime logic requires refreshed findings.
- Can expose an agent trace to show which specialist analyses contributed to an answer.

### 3. Knowledge retrieval and source references

The retrieval pipeline can search the built-in knowledge pack and documents added through the application.

Its retrieval process includes:

- BM25 keyword-based matching.
- Dense semantic search using text embeddings.
- Hybrid result combination through Reciprocal Rank Fusion (RRF).
- Cross-encoder reranking when the required models are available.
- Source-aware passages supplied as supporting evidence to the response.

The application includes eight sample Franchise SOP/policy documents in `Milestone-4/app/kb_pack.py`. These are illustrative project materials; they should not be treated as an organisation's approved policy set or as official legal and regulatory guidance.

### 4. Administrator-reviewed answers

Questions that receive no answer, or an answer that needs improvement, can be added to the Copilot teaching backlog.

An administrator can use **Admin → Teach Copilot** to add a reviewed response and related keywords. These entries are stored separately from the uploaded RAG knowledge documents and can be matched against later questions or reworded queries.

Taught answers should be checked before publication. Their presence does not make them an independent source of legal or regulatory authority.

### 5. Copilot insights

The **Admin → Copilot Insights** section provides information about logged questions, answer routes, unanswered queries, and user feedback. It also displays an **Answered exactly (SQL)** percentage.

That percentage is based on the `exact` and `exact+llm` route counts divided by the total logged questions. It is a route statistic, not a complete measure of answer quality or factual accuracy.

---

## Digital Twin and Scenario Lab

The Digital Twin provides six what-if tools for exploring possible operational changes. A scenario is evaluated using a private simulated snapshot, with the intention of keeping the live operational database unchanged.

| Simulator | Example inputs | Outputs and related analysis |
|---|---|---|
| **Inventory** | Demand variation, supplier delays, demand volatility, and outlet selection. | Evaluates 100 simulated 30-day futures per SKU and examines fill rate, lost sales, safety buffer, and replenishment. Re-runs Inventory. |
| **Workforce** | Staff absence, overtime capacity, and temporary-worker coverage. | Estimates staffing gaps and the effect of overtime or temporary coverage. Re-runs Staff. |
| **Outlet P&L** | Demand changes, selling-price adjustments, and cost inflation. | Compares projected profit and margin outcomes and identifies loss-making outlets. Re-runs Outlet and Anomaly. |
| **Marketing Budget** | Budget changes and diminishing-return assumptions. | Compares conversion and ROI outcomes and examines channel-level allocation. Re-runs Marketing. |
| **Reviews and Rating** | Negative-review share and additional review volume. | Estimates possible rating/CSAT movement, revenue exposure, and service-recovery needs. Re-runs Feedback. |
| **Audit Readiness** | Pass-mark changes, additional violations, fine assumptions, and remediation time. | Estimates audit-failure exposure, possible fines, and remediation workload. Re-runs Audit. |

**Simulator coverage:** The application has eight agents and six dedicated Franchise simulator tabs. Digest and Anomaly do not have separate simulator tabs in the current `SIMDEF` configuration. Anomaly analysis is also re-run by the Outlet P&L simulator.

---

## Application Architecture

The application is organised into a web/API layer, background processing, AI services, agent orchestration, governance workflows, scenario tools, and persistent storage.

### High-level request flow

1. A user signs in and receives access according to backend role and capability checks.
2. The dashboard requests permitted operational information through the FastAPI application.
3. The background worker handles scheduled or triggered processing and agent cycles.
4. The planner selects specialist agents and the Intelligence Engine consolidates their findings.
5. The policy layer determines whether a recommendation can proceed automatically or needs approval.
6. The Copilot routes questions to the appropriate evidence path and prepares a response.
7. Relevant actions, approvals, and account activity are recorded for traceability.

### Architecture diagram

```mermaid
flowchart TD
    U[Users and Role-Based Access] --> WEB[Web Dashboard]
    WEB --> API[FastAPI Application]
    API --> AUTH[Authentication and RBAC]
    API --> DB[(SQLite Database)]
    API --> COP[AI Copilot]
    API --> SIM[Digital Twin Simulators]
    API --> FEED[Data Feed Center]

    WORKER[Background Worker] --> PLAN[LangGraph Planner]
    API --> PLAN
    PLAN --> AGENTS[Eight Specialist Agents]
    AGENTS --> ENGINE[Intelligence Engine]
    ENGINE --> POLICY[Policy and Action Governance]
    POLICY --> APPROVAL[Approval Workflow]
    APPROVAL --> AUDIT[Audit History]
    ENGINE --> DB

    COP --> ROUTER[Question Routing]
    ROUTER --> SQL[Read-Only SQL]
    ROUTER --> RAG[Hybrid Knowledge Retrieval]
    ROUTER --> FINDINGS[Agent Findings]
    ROUTER --> TAUGHT[Administrator-Taught Answers]
    SQL --> RESPONSE[Evidence-Based Response]
    RAG --> RESPONSE
    FINDINGS --> RESPONSE
    TAUGHT --> RESPONSE

    FEED --> VALIDATE[Validation and Ingestion]
    VALIDATE --> DB
    SIM --> SNAPSHOT[Private Scenario Snapshot]
    SNAPSHOT --> RESULTS[Scenario Results]

    MODEL[Qwen, NLLB, Embeddings and Reranker] -.-> COP
    DB --> API
```

### AI and model services

The model manager in `app/gpu.py` checks CUDA availability and available GPU memory before attempting to load supported models. The application uses the Qwen 2.5 Instruct family for response generation when the required GPU resources are available. NLLB-200 supports configured translation paths, while sentence-transformer embeddings and a cross-encoder support retrieval and reranking.

Model availability depends on the host hardware, memory pressure, model downloads, and successful initialisation. A running web interface does not necessarily mean every model is ready.

---

## Technology Stack

| Layer | Tools and technologies | Usage |
|---|---|---|
| Runtime | Python, Google Colab | Development and notebook execution. |
| Backend | FastAPI, Uvicorn | Web server, application endpoints, and API responses. |
| Frontend | HTML, CSS, JavaScript | Dashboard pages, forms, tables, charts, and interactions. |
| Database | SQLite | User, outlet, operational, agent, approval, audit, and Copilot records. |
| Agent workflow | LangGraph, Python modules | Agent selection, execution, and re-planning. |
| Machine learning | scikit-learn, NumPy, pandas, SciPy | Clustering, classification, anomaly detection, and numerical analysis. |
| Sentiment analysis | VADER | Customer-feedback sentiment signals. |
| Language model | Qwen 2.5 Instruct family | Evidence-grounded Copilot response generation when available. |
| Translation | NLLB-200 distilled 600M | Supported multilingual input/output translation. |
| Retrieval | BM25, Sentence Transformers, RRF | Keyword, semantic, and hybrid knowledge retrieval. |
| Reranking | Cross-Encoder | Relevance-based ranking of retrieved passages. |
| Reporting | ReportLab, Matplotlib, pdfplumber | PDF generation, charts, and PDF text extraction. |
| Model ecosystem | Hugging Face Transformers and Hub | Model/tokenizer loading and downloads. |
| Deployment | Docker, Docker Compose | Container build, service configuration, and deployment. |
| Persistence | Docker named volumes, Google Drive in Colab | Storage for application data and model/knowledge resources. |

---

The database and Hugging Face cache are stored in Docker named volumes rather than committed to the Git repository. The teaching CSV is an importable dataset; its presence in the repository does not mean its rows have already been loaded into a particular SQLite database.

---

## Getting Started with Google Colab

Use the final application notebook included in the project submission. If it has not yet been added to the GitHub repository, place the cleaned notebook under `Milestone-4/notebooks/` and update the link below.

**Application notebook:** `ADD_THE_FINAL_COLAB_NOTEBOOK_LINK_HERE`

### Launch procedure

1. Open the final notebook in Google Colab.
2. Select **Runtime → Change runtime type**.
3. Choose a GPU runtime. T4 or better is recommended for the LLM execution path.
4. Run the notebook cells and wait for the dependency/setup steps to finish.
5. Authorise Google Drive access if prompted. The notebook configuration uses `PERSIST=True` and `USE_DRIVE=True` for the configured persistence and knowledge-base paths.
6. Add optional credentials through Colab Secrets instead of placing them directly in notebook cells.
7. Wait for the FastAPI server to start and for the model manager to initialise its services.
8. Open the application using the proxy URL printed by the notebook.

### Optional Colab secrets

| Secret | Purpose |
|---|---|
| `HF_TOKEN` | Optional Hugging Face authentication or model access. |
| `EMAIL_ID` | Sender account for configured email notifications. |
| `EMAIL_PASSWORD` | Gmail App Password used for SMTP. Do not use a normal account password in notebook source. |
| `NGROK_AUTHTOKEN` | Optional tunnel fallback if the Colab proxy is unavailable. |
| `SLACK_WEBHOOK_URL` | Optional Slack notifications. |
| `TEAMS_WEBHOOK_URL` | Optional Microsoft Teams notifications. |
| `TWILIO_SID`, `TWILIO_TOKEN`, `TWILIO_FROM` | Optional Twilio SMS configuration. |
| `JWT_SECRET_KEY` | Optional explicit JWT signing secret. |

Never print secret values or commit them to the repository.

### Persistence and knowledge data

The notebook launch configuration mounts Google Drive and uses the configured persistent database directory. It can load Drive-built knowledge chunks from the configured `FranchiseOps_AI/synthetic_kb` location.

If a new retrieval corpus is created, use the application's knowledge-base import/reload workflow and confirm the imported chunk count in the Admin interface.

### First launch notes

The dashboard may become accessible before all AI models have completed downloading and loading. Check **Admin → GPU & models** for model states such as `pending`, `downloading`, `loading`, `warming`, `ready`, or `failed`. Keep the runtime active during initial setup because a Colab reset can interrupt downloads and model initialisation.

---

## Running the Application with Docker

Docker provides a repeatable local deployment path. The commands in this section are intended for Windows PowerShell with Docker Desktop and its WSL 2 backend.

Run the Compose commands from the `Milestone-4/` directory, where `docker-compose.yml` is located.

### Prerequisites

- Git for Windows.
- Docker Desktop with WSL 2 integration enabled.
- WSL 2 installed and updated.
- An NVIDIA Windows driver and working Docker GPU access for GPU execution.
- Internet connectivity and enough free disk space for packages and model downloads.

Check the installed tools:

```powershell
wsl --status
docker version
docker compose version
nvidia-smi
```

Docker should report both Client and Server details. The `nvidia-smi` command should identify the host NVIDIA GPU when one is available.

### 1. Clone the repository

```powershell
cd "$env:USERPROFILE\Desktop"
git clone https://github.com/BordeShruti/infosys-franchise-ai.git
cd ".\infosys-franchise-ai\Milestone-4"
```

Confirm that the deployment files are present:

```powershell
Get-ChildItem -Force
```

### 2. Prepare the environment file

Create a local environment file from the supplied template:

```powershell
Copy-Item .env.example .env
notepad .env
```

Set a private administrator password and review the application port. Replace demonstration defaults before using real user information or exposing the application beyond localhost.

### Important environment variables

| Variable | Description |
|---|---|
| `APP_PORT` | Host port used to access the application; default is `8000`. |
| `DATA_VOLUME_NAME` | Optional name of an existing Docker volume to reuse for application data. |
| `DEMO_MODE` | Controls creation of demonstration accounts during initial database setup. |
| `ADMIN_EMAIL_ID` | Email configured for the `admin` account. |
| `ADMIN_PASSWORD` | Password synchronised to the configured Admin account when enabled. |
| `SYNC_ADMIN_ACCOUNT` | When set to `1`, applies the configured Admin account details at container startup. |
| `HF_TOKEN` | Optional Hugging Face access token. |
| `LLM_MODEL` | Optional model override; use only when sufficient GPU memory is available. |
| `NLLB_MODEL` | Translation model identifier. |
| `JWT_SECRET_KEY` | Optional fixed JWT signing secret. |
| `EMAIL_ID`, `EMAIL_PASSWORD` | Optional SMTP notification credentials. |
| `SLACK_WEBHOOK_URL`, `TEAMS_WEBHOOK_URL` | Optional messaging integration endpoints. |
| `TWILIO_SID`, `TWILIO_TOKEN`, `TWILIO_FROM` | Optional SMS integration values. |

**Admin synchronisation:** If `SYNC_ADMIN_ACCOUNT=1`, the configured Admin email, password, and role are reapplied whenever the container starts. A password changed through the UI may therefore be overwritten at the next startup. After initial account setup, set `SYNC_ADMIN_ACCOUNT=0` if UI password changes should remain in effect, then recreate the app container:

```powershell
docker compose up -d --force-recreate app
```

Keep `.env` private. Do not commit it or publish its contents in screenshots.

### 3. Build and start the service

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs -f app
```

Use `Ctrl+C` to stop viewing the log stream; this does not stop the running container.

Open the application:

```text
http://localhost:8000
```

If you changed `APP_PORT`, use the corresponding local port.

### 4. Check application health

```powershell
Invoke-RestMethod http://localhost:8000/api/health | ConvertTo-Json -Depth 8
```

Check CUDA availability from inside the container:

```powershell
docker compose exec app python -c "import torch; print('CUDA available:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'No CUDA GPU')"
```

Check NVIDIA access:

```powershell
docker compose exec app nvidia-smi
```

Inspect the built image and current resource usage:

```powershell
docker images franchiseops-ai
docker stats --no-stream
```

For model readiness, open **Admin → GPU & models**. A successful HTTP health check confirms that the application endpoint responds; it does not guarantee that every model is ready.

### 5. Persistent Docker storage

The Compose deployment uses named volumes for application state and model files.

| Volume | Container path | Stored information |
|---|---|---|
| `franchiseops_ai_docker_franchiseops_data` (default explicit name) | `/data` | SQLite database and persisted runtime state/secrets. |
| Compose-managed `franchiseops_hf_cache` | `/models/huggingface` | Downloaded Hugging Face models and cache files. |

Rebuilding an image or stopping the Compose project normally leaves named volumes intact. Avoid `docker compose down -v` unless you deliberately intend to remove the stored database and model cache.

To identify a data volume from an earlier deployment:

```powershell
docker ps -a
docker inspect franchiseops-ai-notebook --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}'
```

If the command returns an existing volume name, place that exact value in `.env` as `DATA_VOLUME_NAME` before starting the new Compose project. Verify that the expected records and accounts are available before removing an older deployment.

### 6. Common Docker commands

```powershell
# Start services
docker compose up -d

# Stop services without deleting named volumes
docker compose down

# Restart the application service
docker compose restart app

# Rebuild after code changes
docker compose up -d --build

# Recreate after environment changes
docker compose up -d --force-recreate app

# View recent application logs
docker compose logs --tail 100 app

# Open a shell inside the application container
docker compose exec app bash

# List Compose services
docker compose ps
```

---

## Hardware and Model Availability

The current implementation selects its Qwen model according to the GPU VRAM detected by PyTorch in `app/gpu.py`.

**FULL, LITE, and OFF are documentation/evaluation profiles. They are not three selectable runtime modes or environment-variable switches in the current code.** The current application does not define a `HARDWARE_MODE=FULL/LITE/OFF` setting.

| Profile | Hardware guidance | Current model behaviour | Expected capability |
|---|---|---|---|
| **FULL** | NVIDIA GPU with at least 22 GB VRAM is recommended by the current model ladder. | Attempts Qwen2.5-7B-Instruct and falls back to 3B if necessary. | Higher-capacity GPU LLM path, depending on available memory and concurrent model usage. |
| **LITE** | NVIDIA GPU with less than 22 GB VRAM. The project's 6 GB RTX 4050 falls into this category. | For 8 to under 22 GB, tries 3B then 1.5B. Below 8 GB, tries 1.5B then 0.5B. | Smaller language models intended for constrained GPU resources. |
| **OFF** | No CUDA-capable GPU / CPU-only execution. | The LLM loader reports that no CUDA GPU is available and does not load the LLM. Other supported model paths may use CPU. | Allows supported non-LLM application features to be checked; it is not equivalent to full GPU-backed Copilot operation. |

### GPU deployment notes

The standard Compose configuration reserves NVIDIA GPU resources. With a 6 GB GPU, the current model-selection logic follows the smaller-model fallback path.

Avoid forcing a larger model through `LLM_MODEL` unless the host has enough memory. The language model, translation model, embedding model, and reranker may compete for GPU resources.

### CPU-only validation

The current `docker-compose.yml` requests NVIDIA GPU resources. To test a CPU-only deployment, edit `Milestone-4/docker-compose.yml` and remove or comment out the GPU device reservation under the `app` service:

```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

Then rebuild and recreate the service:

```powershell
docker compose up -d --build --force-recreate app
```

The web application may start without CUDA, but the current LLM loader does not load the LLM in this configuration. Use CPU-only execution to inspect supported non-LLM features; do not present it as a fully operational GPU LLM setup.

To return to GPU execution, restore the device reservation and recreate the app service.

### Hardware evidence

For every configuration actually tested, capture the System Check and GPU & models screens, along with relevant Docker status and resource information. If a FULL configuration was not available for testing, label it **not tested / hardware unavailable** rather than presenting simulated evidence as a successful test.

---

## User Roles and Demo Access

The application defines five roles in its current Franchise configuration. Menu visibility is tailored to each role, while backend capability checks protect restricted API operations.

| Role | Access overview |
|---|---|
| **Admin** | Full menu access, user and role administration, runtime checks, data governance, audit history, Copilot teaching and insights, and autonomy configuration. |
| **Franchise Owner** | Network-wide operational views, approvals, reports, notifications, Digital Twin, Copilot, and configured data-feed features. Admin-only controls remain restricted. |
| **Store Manager** | Outlet-scoped operations covering workforce, outlets, inventory, feedback, audit, approvals, reports, notifications, Digital Twin, Copilot, and profile/command pages. |
| **Staff** | Limited access to Copilot, approvals, notifications, profile, and Command Center, according to assigned permissions. |
| **Customer** | Restricted access to Copilot, feedback/sentiment, and profile features. |

### Demonstration accounts

When `DEMO_MODE=1`, the Franchise setup creates the following non-admin demonstration accounts during database initialisation:

| Username | Demo email | Role |
|---|---|---|
| `owner` | `owner@infosys.com` | Franchise Owner |
| `manager` | `manager@infosys.com` | Store Manager |
| `staff` | `staff@infosys.com` | Staff |
| `customer` | `customer@infosys.com` | Customer |
| `admin` | Value configured by `ADMIN_EMAIL_ID` | Admin |

Demo passwords should be obtained or reset locally. The Admin password is configured through the local `.env` file. Never add passwords, OTPs, security answers, or real account details to GitHub, screenshots, or notebook output.

**Final Admin protection:** The backend prevents the only remaining Admin account from being deleted or demoted. If an Admin account must be removed, another authorised account must first be promoted.

---

## Knowledge Base and Copilot Training Data

### Built-in knowledge documents

The application includes eight sample Franchise SOP/policy documents in `Milestone-4/app/kb_pack.py`:

1. Inventory and reorder procedures.
2. Staffing, overtime, and attrition guidance.
3. Food safety and FSSAI compliance.
4. Customer service and CSAT standards.
5. Marketing campaign and discount controls.
6. Outlet performance and health scoring.
7. Incident escalation and approval procedures.
8. Data privacy and employee records.

These are sample project documents. For real organisational use, add the relevant approved policies and verify their content and version before relying on them.

The number of indexed documents and chunks depends on what has been imported into the active database. Confirm the actual count from the Admin knowledge-base interface during a demonstration.

### Copilot teaching dataset

The repository contains:

```text
Milestone-4/taught_questions_expanded.csv
```

The CSV contains **260 question-and-answer records**, with 261 lines including the header. Its columns are:

```text
question, answer, keywords, added_by, when
```

The CSV is a source dataset, not the live SQLite teaching database. Adding the file to GitHub does not automatically import its rows into a new deployment.

The current UI uses a progress goal of **200**. If at least 200 valid entries have been imported, the progress display may show `200 / 200`, even though the source CSV contains 260 rows.

### Importing the teaching dataset

1. Start the Docker application and sign in with an Admin account.
2. Open **Admin → Teach Copilot**.
3. Select **Import CSV**.
4. Choose `Milestone-4/taught_questions_expanded.csv`.
5. Complete the import and check the application's confirmation message.
6. Review the taught-question count and entries in the Admin interface.
7. Check **Admin → Copilot Insights**.
8. Ask a sample of imported questions to confirm that matching works.

Use the exact column headers supported by the import endpoint. Back up the database before bulk changes. If the import interface is unavailable or returns an error, document the actual issue and use a tested migration method rather than editing the SQLite database without a backup.

### Interpreting Copilot metrics

Record the current Admin → Copilot Insights values immediately before evaluation. Report the displayed SQL route percentage together with the total number of logged questions.

Do not treat the number of taught questions as an answer-accuracy percentage. To report accuracy, prepare a fixed evaluation set, compare generated responses against verified expected answers, and record both the score and the number of questions tested.

---

## Screenshots and Demonstration Evidence

## 15. Screenshot evidence

Save every final screenshot under the repository-root `screenshots/` directory. Use the filenames below or update the image paths in this table to match your files. Each row places the screenshot on the left and its explanatory caption on the right.

**Evidence status:** The filenames below are an evidence checklist, not a claim that screenshots are already committed. Add the actual images before evaluation; otherwise GitHub will display missing-image placeholders.

### 15.1 Authentication and access control

<table>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/d1cefd95-3f89-4a14-8952-5d57773f50a2" alt="01 — Login" width="420" loading="lazy"></td><td><strong>01 — Login</strong><br>Shows the sign-in page and the entry point for authenticated, role-based access. Use a demo account and conceal passwords.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/2dbddae7-38d8-4998-bc08-8218cf4c7e79" alt="02 — Registration" width="420" loading="lazy"></td><td><strong>02 — Registration</strong><br>Shows self-registration and the restricted default role behaviour. Do not expose real personal details.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/a4fd8d6c-af7d-47e3-8cd1-0092ca22f645" alt="03 — User profile" width="420" loading="lazy"></td><td><strong>03 — User profile</strong><br>Shows the signed-in user's profile and permitted account details.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/f86da4b0-58e2-47dd-bd8a-600e3be1ba25" alt="04 — Forbidden action (HTTP 403)" width="420" loading="lazy"></td><td><strong>04 — Forbidden action (HTTP 403)</strong><br>Shows a lower-privileged role attempting a protected operation and being denied by the backend.</td></tr>
</table>

### 15.2 Home dashboard and every main menu page

<table>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/b69b34c6-315c-4991-b459-e17e11f4e311" alt="05 — Home / Command Center" width="420" loading="lazy"></td><td><strong>05 — Home / Command Center</strong><br>Shows network-level KPIs, outlet health, open tickets, alerts and operational summaries.</td></tr>
  <tr><td width="48%"><img width="1573" height="823" alt="Screenshot 2026-12-08 221209" src="https://github.com/user-attachments/assets/7b52a2b8-54b3-4e0c-8e53-a9c27bff6b6e" />
</td><td><strong>06 — AI Copilot</strong><br>Shows the Copilot interface and its question/answer workflow.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/76ab2346-e4b8-4def-94f9-a812a5c4f481" alt="07 — Approvals" width="420" loading="lazy"></td><td><strong>07 — Approvals</strong><br>Shows queued proposals, approver actions and approval status.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/715a836c-9c10-4cde-97bc-fa1d8d8b2a60" alt="08 — Workforce / Agent 1" width="420" loading="lazy"></td><td><strong>08 — Workforce / Agent 1</strong><br>Shows employee, attendance, overtime and attrition-risk analysis.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/51b6eccf-c414-4b58-b813-f8548432bd87" alt="09 — Outlets / Agent 2" width="420" loading="lazy"></td><td><strong>09 — Outlets / Agent 2</strong><br>Shows outlet performance tiers, health metrics and outlet drill-down.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/022e6e01-878b-4987-9d64-5ad7f7a76f4b" alt="10 — Inventory / Agent 3" width="420" loading="lazy"></td><td><strong>10 — Inventory / Agent 3</strong><br>Shows stock levels, cover, replenishment risk and reorder signals.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/f0409f6e-5d24-495e-a53d-43e014ff1499" alt="11 — Marketing / Agent 4" width="420" loading="lazy"></td><td><strong>11 — Marketing / Agent 4</strong><br>Shows campaign performance, ROI and customer-segment views.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/32f4cae3-eada-4a64-b0e1-dbd245af596d" alt="12 — Sentiment / Feedback / Agent 5" width="420" loading="lazy"></td><td><strong>12 — Sentiment / Feedback / Agent 5</strong><br>Shows ratings, sentiment and recurring customer-complaint themes.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/e3d752e2-87fe-444c-88d6-b849b00709c1" alt="13 — Audit / Agent 6" width="420" loading="lazy"></td><td><strong>13 — Audit / Agent 6</strong><br>Shows inspection scores, compliance findings and corrective-action status.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/0127156c-b65d-4f33-a4a7-492a26201728" alt="14 — Digital Twin" width="420" loading="lazy"></td><td><strong>14 — Digital Twin</strong><br>Shows the scenario-lab entry point and its available what-if simulations.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/2706a662-ecaa-4a2b-880c-b0196a454e5e" alt="15 — Reports" width="420" loading="lazy"></td><td><strong>15 — Reports</strong><br>Shows report generation and available operational summaries.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/4d99ad24-ab22-4926-ad1c-86a174b702fc" alt="16 — Notifications" width="420" loading="lazy"></td><td><strong>16 — Notifications</strong><br>Shows in-app notification and alert history.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/977373da-ad49-4c03-ad14-1dfd09c64278" alt="17 — Live map" width="420" loading="lazy"></td><td><strong>17 — Live map</strong><br>Shows outlet locations, health indicators and map-based operational context.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/0c356e83-096a-4fca-a09b-f7aec1d9343e" alt="18 — Data Feed Center" width="420" loading="lazy"></td><td><strong>18 — Data Feed Center</strong><br>Shows the configured ingestion options and feed status. Do not include active API keys.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/b6183831-0fdc-4c36-8053-ac6060857bf8" alt="19 — Admin" width="420" loading="lazy"></td><td><strong>19 — Admin</strong><br>Shows the administrator area and its runtime, access, knowledge and governance tabs.</td></tr>
</table>

### 15.3 Agent executions and simulator results

Capture at least one completed run/result for **each of the eight agents**. Capture the six simulator tabs separately; Digest and Anomaly do not have dedicated simulator tabs in the current build (see [Digital Twin and simulators](#6-digital-twin-and-simulators)).

<table>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/63a81822-0a56-4145-9d1e-f840dbe92369" alt="20 — Workforce simulator" width="420" loading="lazy"></td><td><strong>20 — Workforce simulator</strong><br>Shows absence/overtime/temp-cover scenario and workforce impact outputs.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/f616c176-7e09-4af7-a8fb-17f291685d22" alt="21 — Outlet P&amp;L simulator" width="420" loading="lazy"></td><td><strong>21 — Outlet P&amp;L simulator</strong><br>Shows demand, price and cost assumptions and simulated outlet profit/margin outcomes.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/c6850b43-7c62-44bf-877b-4567c94f09c7" alt="22 — Marketing budget simulator" width="420" loading="lazy"></td><td><strong>22 — Marketing budget simulator</strong><br>Shows diminishing-return settings and channel allocation/conversion results.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/9539b4bc-600a-4854-968e-1238899dd6b8" alt="23 — Reviews and rating simulator" width="420" loading="lazy"></td><td><strong>23 — Reviews and rating simulator</strong><br>Shows negative-review assumptions and projected rating/CSAT/recovery effects.</td></tr>
  <tr><td width="48%"><img src="https://github.com/user-attachments/assets/9277a06d-6282-44e6-b680-960634bf8b3f" alt="24 — Audit readiness simulator" width="420" loading="lazy"></td><td><strong>24 — Audit readiness simulator</strong><br>Shows inspection-risk assumptions, expected fines and remediation estimates.</td></tr>
</table>
---


## Python Packages

The pinned Python dependencies are listed in `Milestone-4/requirements.txt`. PyTorch is installed separately in the Dockerfile using the CUDA 12.4 wheel index.

| Package | Role in the application |
|---|---|
| `fastapi` | Web application and HTTP API framework. |
| `uvicorn[standard]` | ASGI server for FastAPI. |
| `python-multipart` | Multipart form and file-upload handling. |
| `PyJWT` | JWT token creation and validation. |
| `pandas` | Tabular data processing and aggregation. |
| `numpy` | Numerical operations and arrays. |
| `scikit-learn` | Clustering, classification, anomaly detection, and ML utilities. |
| `scipy` | Scientific and statistical calculations. |
| `vaderSentiment` | Sentiment scoring for customer feedback. |
| `pdfplumber` | PDF text extraction. |
| `reportlab` | PDF report generation. |
| `langgraph` | Graph-based agent workflows. |
| `langdetect` | Language identification. |
| `requests` | Synchronous HTTP requests. |
| `httpx` | Asynchronous HTTP requests. |
| `transformers` | Transformer tokenizers and model loading. |
| `accelerate` | Model placement and inference support. |
| `bitsandbytes` | Optional low-bit quantisation where compatible. |
| `sentence-transformers` | Text embeddings and cross-encoder reranking. |
| `sentencepiece` | Tokenisation support for multilingual models. |
| `hf_transfer` | Faster downloads for supported Hugging Face files. |
| `matplotlib` | Analytics and report charts. |
| `huggingface_hub` | Model file and cache management. |
| `prophet` | Time-series forecasting functionality where used. |
| `Pillow` | Image loading and processing. |
| `tabulate` | Readable tabular output in text/console reports. |

**System dependencies:** The Docker image includes its CUDA runtime base and operating-system/build libraries required by the Python packages. It installs PyTorch 2.5.1 from the CUDA 12.4 wheel index. NVIDIA host drivers and Docker GPU passthrough must be configured separately on the host.

---

## Project Deliverables

The internship work progressed through multiple milestones and resulted in the current application and deployment package.

The delivered work includes:

- A franchise dashboard with role-aware operational pages.
- Eight specialist agents and an Intelligence Engine for combining operational findings.
- Outlet health scoring, risk indicators, and action recommendations.
- Policy checks, approval routing, escalation, and audit history.
- A Copilot with read-only SQL, agent analysis, RAG retrieval, and taught-answer routes.
- Knowledge-base ingestion and hybrid retrieval with source-aware passages.
- An Admin teaching workflow and a CSV dataset containing 260 Q&A records.
- Six Digital Twin scenario simulators.
- User registration, profiles, role management, and final-Admin protection.
- Docker packaging with CUDA/PyTorch support and persistent data/model volumes.
- Administrative tools for runtime visibility, access management, and Copilot insights.
- Root-level project documentation and a screenshot evidence guide.

---

## Team and Mentor

### Team Members

The project was developed collaboratively by the following team members:

- Madhavi Katekhaaye
- Varsha Spoorthi
- Shruti Borde
- Akshita Pator
- Mrunali Karmore
- Kaushik B

### Project Mentor

**Mohamed Sipli M**

---


## License

This project is distributed under the **MIT License**. Refer to the [`LICENSE`](LICENSE) file for the full licence text.

Third-party models, datasets, source documents, and bundled assets may have separate licence terms and usage restrictions. Review those terms before redistribution or production deployment.

---

### Additional Project Resources

- **Deployment guide:** [`Milestone-4/README.md`](Milestone-4/README.md)
- **Copilot teaching dataset:** [`Milestone-4/taught_questions_expanded.csv`](Milestone-4/taught_questions_expanded.csv)
