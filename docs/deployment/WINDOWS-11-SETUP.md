# NexusBridge V3 — Windows 11 Local Setup & Developer Guide

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Verified Environment:** Windows 11 Pro 64-bit, Python 3.14.0, .NET 8 SDK, Node.js v20+  

---

## 1. Prerequisites (One-Time Setup)

Ensure the following tools are installed on your Windows 11 system:

| Tool | Purpose | How to Verify |
|---|---|---|
| **Python 3.12+ / 3.14** | Core API, AI router, hybrid RAG engine | `python --version` |
| **.NET 8 SDK** | C# Ingress Gateway edge service | `dotnet --version` |
| **Node.js 18+ / 20+** | Next.js 15 Copilot workspace frontend | `node --version` |
| **Git for Windows** | Git Bash & version control | `git --version` |
| **Docker Desktop** | Optional: PostgreSQL, Qdrant, Redis containers | `docker --version` |

---

## 2. Clone Repository & Environment Configuration

```powershell
cd C:\Vijay-Projects
git clone https://github.com/VijayPaliwalSolutionArchitect/NexusBridge-V2.git NexusBridge-V3
cd NexusBridge-V3

# Copy sample environment configuration
Copy-Item .env.example .env
```

> **Simulate Mode Note:** NexusBridge V3 runs completely **offline with zero cloud credentials** by default (`SIMULATE=1`). Golden enterprise datasets are pre-seeded in code.

---

## 3. Python Virtual Environment Setup

```powershell
cd C:\Vijay-Projects\NexusBridge-V3

# Create and activate virtual environment (or use system Python)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Upgrade pip and install pinned requirements
python -m pip install --upgrade pip
pip install -r services\api\requirements.txt
pip install -r services\nexus-bridge\requirements.txt
```

---

## 4. Run the Verification Test Suite (29 Tests)

Verify that your local environment is correctly configured by running the test suite:

```powershell
python -m pytest tests -v
```

### Expected Output:
```
============================== test session starts ==============================
collected 29 items

tests/test_api_smoke.py::test_healthz_and_readyz_never_500 PASSED         [  3%]
...
tests/test_write_confirmation.py::test_reader_persona_cannot_trigger_write PASSED [100%]

======================== 29 passed, 1 warning in 1.50s ========================
```

---

## 5. Running the Services Locally

### Step 5a: Launch .NET 8 Ingress Gateway (Port 8085)
```powershell
cd C:\Vijay-Projects\NexusBridge-V3\apps\gateway-dotnet
dotnet run
```
Probe gateway health in a new terminal:
```powershell
curl http://localhost:8085/health
```

### Step 5b: Launch Standalone Nexus-Bridge RAG Service (Port 8090)
```powershell
cd C:\Vijay-Projects\NexusBridge-V3\services\nexus-bridge
python -m uvicorn app.main:app --host 0.0.0.0 --port 8090
```
Probe health:
```powershell
curl http://localhost:8090/health
```

### Step 5c: Launch FastAPI Core Engine (Port 8000)
```powershell
cd C:\Vijay-Projects\NexusBridge-V3\services\api
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Probe health:
```powershell
curl http://localhost:8000/healthz
```

### Step 5d: Launch Next.js 15 Copilot Workspace (Port 3000)
```powershell
cd C:\Vijay-Projects\NexusBridge-V3\apps\web
npm install
npm run dev
```
Open your browser to `http://localhost:3000` to interact with Copilot Chat and the Approvals Inbox.
