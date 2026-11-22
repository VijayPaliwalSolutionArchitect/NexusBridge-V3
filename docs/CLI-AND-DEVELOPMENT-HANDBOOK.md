# NexusBridge V3 — Terminal CLI & Enterprise Engineering Handbook

> **Author & System Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Target Audience:** Principal Architects, Systems Engineers, DevOps Leads  
> **Doctrine:** Terminal Fluency over GUI Abstractions — Speed, Reproducibility & Deep OS Visibility  

---

## Executive Overview

Modern enterprise AI platforms bridge compiled systems (.NET 8, Rust, C++), interpreted dynamic languages (Python 3.14), asynchronous web runtimes (Node.js 22 / Next.js 15), containerized topologies (Docker, Kubernetes), and multi-engine databases (PostgreSQL, Qdrant, Redis).

GUI abstractions (VS Code buttons, Docker Desktop menus, web dashboards) hide the operational ground truth. This handbook documents the definitive command-line toolkit required to build, test, profile, inspect, and run NexusBridge V3 across Windows (PowerShell) and Linux (Bash).

---

## PART A: General Operating System & Shell Commands

### 1. File & Directory Navigation and Inspection

| Concept / Task | Linux / Bash / macOS | Windows PowerShell | Architectural Notes & Senior Pro-Tips |
| :--- | :--- | :--- | :--- |
| **List Directory** | `ls -la` | `ls` or `dir` or `Get-ChildItem` | Lists entries. `-l` exposes permissions, size, owner; `-a` displays dotfiles (`.env`, `.git`). In PowerShell, `Get-ChildItem -Hidden` displays hidden configuration files. |
| **Current Path** | `pwd` | `pwd` or `(Get-Location).Path` | Prints Working Directory absolute path. Vital for resolving Python `sys.path` and Node `cwd` module resolution errors. |
| **Change Directory** | `cd path/to/dir` | `cd path/to/dir` | Moves session into target folder. `cd ..` navigates up; `cd -` (Linux) or `cd ~` returns to user home. |
| **Create Folder Tree** | `mkdir -p a/b/c` | `mkdir -p a/b/c` | `-p` creates all necessary parent directories idempotently without throwing an error if they already exist. |
| **Recursive Delete** | `rm -rf dir/` | `Remove-Item -Recurse -Force dir` | Bypasses recycle bin and permanently purges targets. |
| **Copy / Move** | `cp -r src/ dst/`<br>`mv old new` | `Copy-Item -Recurse src dst`<br>`Move-Item old new` | Recursive directory copy (`-r`) and atomic rename/relocation. |

---

### 2. File Reading, Slicing & Content Search

| Task | Linux / Bash | Windows PowerShell | Production Usage |
| :--- | :--- | :--- | :--- |
| **Dump Content** | `cat file.txt` | `cat file.txt` or `Get-Content file.txt` | Emits raw file content to standard output (`stdout`). |
| **Head & Tail Slicing** | `head -n 20 file`<br>`tail -n 20 file` | `Get-Content file -Head 20`<br>`Get-Content file -Tail 20` | Inspects leading or trailing $N$ lines of high-volume logs. |
| **Streaming Live Logs** | `tail -f app.log` | `Get-Content app.log -Wait -Tail 50` | Blocks and streams new log lines as background processes write them to disk. |
| **Pattern Grep** | `grep -rn "TODO" .` | `Select-String -Path .\* -Pattern "TODO" -Recurse` | Recursively searches file contents. (Modern standard: `rg` / ripgrep). |
| **Locate Files** | `find . -name "*.py"` | `Get-ChildItem -Filter *.py -Recurse` | Recursively finds files matching wildcard glob expressions. |

---

### 3. Process Management, Ports & Socket Diagnostics

| Task | Linux / Bash | Windows PowerShell | Diagnostic Reality |
| :--- | :--- | :--- | :--- |
| **List Processes** | `ps aux` | `Get-Process` | Lists PID, CPU%, memory footprint, and process names. |
| **Forcible Termination** | `kill -9 <PID>` | `Stop-Process -Id <PID> -Force` | Sends uncatchable SIGKILL to terminate hanging runtimes. |
| **Port Inspection** | `lsof -i :8000`<br>`ss -tulnp \| grep 8000` | `Get-NetTCPConnection -LocalPort 8000` | Identifies which process is binding a network port. |
| **Kill Port Owner** | `fuser -k 8000/tcp` | `Stop-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess -Force` | Frees an occupied port instantly without restarting the machine. |
| **CLI HTTP Probe** | `curl -i http://localhost:8000` | `curl.exe -i http://localhost:8000` | Tests REST endpoints. (PowerShell requires `.exe` to avoid alias bugs). |

---

### 4. Pipes, Redirections & Environment State

- **Standard Unix Pipeline (`|`)**: Passes standard output of command $A$ as standard input to command $B$:
  ```powershell
  # Windows: Sort top Python processes by memory usage
  Get-Process python | Sort-Object WorkingSet -Descending | Select-Object -First 5
  
  # Linux: Count lines of code across all python files
  find . -name "*.py" | xargs wc -l
  ```
- **Stream Redirections (`>`, `>>`, `2>&1`)**:
  - `>` Overwrites destination: `python script.py > stdout.log`
  - `>>` Appends to destination: `python script.py >> stdout.log`
  - `2>&1` Merges error stream (`stderr`) into output stream (`stdout`): `python script.py > combined.log 2>&1`
- **Session Environment Variables**:
  - **PowerShell**: `$env:SIMULATE="1"` · Read: `$env:SIMULATE` · Delete: `Remove-Item env:SIMULATE`
  - **Bash**: `export SIMULATE=1` · Read: `echo $SIMULATE` · One-shot: `SIMULATE=1 python main.py`

---

## PART B: Enterprise Development Commands

---

### 1. Python 3.14 & Enterprise AI / Machine Learning Engine

#### Environment Isolation & Pinned Dependency Management
```bash
# 1. Initialize dedicated virtual environment
python -m venv .venv

# 2. Activate environment
# Windows:
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# 3. Upgrade foundational wheel management
python -m pip install --upgrade pip setuptools wheel

# 4. Deterministic installation from pinned manifest
pip install -r services/api/requirements.txt

# 5. Freeze exact resolved lockfile
pip freeze > requirements.lock
```

#### Modern High-Velocity Tooling (`uv` & `ruff`)
```bash
# Ultra-fast package installation via Rust-backed uv
uv pip install -r services/api/requirements.txt

# Sub-second linter with automated correction
ruff check . --fix

# Code formatting enforcing PEP 8 standards
ruff format .
```

#### Verification & Pytest Test Battery
```bash
# Full test suite execution with per-test duration profiling
python -m pytest tests/ -v --durations=10

# Targeted test file verification
python -m pytest tests/test_budget_router.py -v

# Run tests matching pattern (-k) and abort immediately on first failure (-x)
python -m pytest -k "test_fallback" -x --tb=short
```

#### Running FastAPI / Uvicorn Server
```powershell
# Windows development with multi-path resolution and hot reloading:
$env:PYTHONPATH="C:\Vijay-Projects\NexusBridge-V3;C:\Vijay-Projects\NexusBridge-V3\services\api"
$env:SIMULATE="1"
python -m uvicorn services.api.app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

### 2. .NET 8 / C# Enterprise CLI

```bash
# 1. Solution & Project creation
dotnet new sln -n NexusBridge
dotnet new webapi -n NexusBridge.Gateway -f net8.0
dotnet sln add NexusBridge.Gateway/NexusBridge.Gateway.csproj

# 2. Package restore & strict build
dotnet restore
dotnet build -c Release /p:TreatWarningsAsErrors=true

# 3. Execution & hot-reload
dotnet run --project NexusBridge.Gateway/NexusBridge.Gateway.csproj

# 4. Single-file self-contained production binary output
dotnet publish -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -o ./publish
```

---

### 3. Modern Node.js, TypeScript & Next.js 15

```bash
# 1. Strict frozen package installation
npm ci
# Or via pnpm:
pnpm install --frozen-lockfile

# 2. Development server with Turbopack engine
npm run dev

# 3. Static type-checking pass without emitting files
npx tsc --noEmit

# 4. Production build & static prerendering
npm run build

# 5. Production server start
npm start
```

---

### 4. Git & GitHub Enterprise Professional Workflow

```bash
# Concise status
git status -s

# Visual diff of unstaged modifications
git diff

# Visual diff of staged index ready for commit
git diff --staged

# Atomic stage and commit following Conventional Commits standard
git add .
git commit -m "feat(rag): implement reciprocal rank fusion with k=60"

# Graph log history with commit hashes, author, and branch decorations
git log --graph --pretty=format:'%Cred%h%Creset -%C(yellow)%d%Creset %s %Cgreen(%cr) %C(bold blue)<%an>%Creset' --abbrev-commit -n 15

# Safe branch management & stashing
git checkout -b feat/voice-jitter-buffer
git stash push -m "wip: audio frame buffer"
git stash pop

# Emergency recovery: inspect full reflog history
git reflog
```

---

### 5. Docker & Multi-Container Topology

```bash
# 1. Multi-stage Docker build with caching
docker build -t nexusbridge-api:3.0.0 -f deploy/Dockerfile.api .

# 2. Docker Compose lifecycle
docker compose up --build -d     # Build and start all services in background
docker compose ps                # Inspect active container status and ports
docker compose logs -f api       # Follow streaming logs of core API
docker compose down              # Stop and remove containers and virtual bridge
docker compose down -v           # Full wipe including named persistent volumes

# 3. Interactive container shell
docker exec -it nexusbridge-db psql -U nexus -d nexusbridge

# 4. Reclaim storage from dead images and dangling layers
docker system prune -af --volumes
```

---

### 6. Database & Cache CLIs (Postgres, Qdrant, Redis)

#### PostgreSQL (`psql`)
```bash
psql -h localhost -p 5432 -U nexus -d nexusbridge
# Commands: \dt (tables), \d+ leads (schema), \timing (query clock), \q (quit)
```

#### Redis (`redis-cli`)
```bash
redis-cli ping                   # Returns PONG
redis-cli monitor                # Live command traffic inspector
redis-cli keys "nexus:session:*" # Session keys query
redis-cli ttl "nexus:budget:*"   # Key expiration countdown
```

#### Qdrant Vectorstore (HTTP REST CLI)
```bash
curl.exe http://localhost:6333/healthz
curl.exe http://localhost:6333/collections
curl.exe http://localhost:6333/collections/tenant-1-docs
```

---

### 7. The Automation Engine: Makefile Directives

Encode frequent operational chains into repeatable targets:

```bash
make dev        # Starts FastAPI with hot reloading
make test       # Executes Pytest, Guardrails, and Evals gate in sequence
make simulate   # Runs dual backend + web in offline simulated mode
make docker-up  # Boots full 7-service container stack
make clean      # Purges all __pycache__, .pytest_cache, and .next artifacts
```
