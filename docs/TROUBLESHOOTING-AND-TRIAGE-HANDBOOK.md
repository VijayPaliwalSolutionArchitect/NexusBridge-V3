# NexusBridge V3 — Enterprise Troubleshooting & Triage Field Manual

> **Author & System Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Target Audience:** Principal Architects, Systems Engineers, On-Call Operators  
> **Doctrine:** Authoritative Terminal Diagnostics — Dissect Failures from Network to Kernel  

---

## Executive Overview

In distributed enterprise platforms, failures manifest across multiple interdependent boundaries: network timeouts, port collisions, socket exhaustion, OOM container termination, corrupted lockfiles, and database deadlock states.

This handbook documents the diagnostic playbooks, triage commands, and recovery procedures to isolate and resolve operational incidents across Windows 11 and Linux hosts.

---

## PART 1: General File Management & Inspection

---

### 1. File & Directory Lifecycle Operations

| Task | Linux / Bash | Windows PowerShell | Scenario & Senior Pro-Tip |
| :--- | :--- | :--- | :--- |
| **Touch / Create File** | `touch .env.local` | `New-Item -ItemType File .env.local` | Creates an empty configuration file or updates modification timestamps without an editor. |
| **Idempotent Deep Dirs** | `mkdir -p services/core/adapters` | `New-Item -ItemType Directory -Path services/core/adapters -Force` | `-p` / `-Force` ensures parent creation without crashing if folders exist. |
| **Bulk Move by Pattern** | `mv logs/*.log archive/` | `Move-Item -Path logs\*.log -Destination archive\` | Atomically relocates all matching files. |
| **Force Purge Dirs** | `rm -rf build/ dist/` | `Remove-Item -Recurse -Force build, dist` | Recursive deletion bypassing OS recycle bin safeguards. |
| **Clean Bytecode Glob** | `find . -name "*.pyc" -delete` | `Get-ChildItem -Recurse -Filter *.pyc \| Remove-Item -Force` | Reclaims space and forces Python runtime to recompile fresh bytecode. |

---

### 2. File Content Inspection & Comparison

```powershell
# 1. Print numbered lines to locate stack-trace offsets
# Windows PowerShell:
Get-Content -Path services/api/app/main.py | ForEach-Object { "$($_.ReadCount): $_" } | Select-Object -First 30
# Linux:
nl -ba services/api/app/main.py | head -n 30

# 2. Terminal-native visual file diff
# Windows PowerShell:
Compare-Object (Get-Content .env.example) (Get-Content .env)
# Cross-platform via git engine:
git diff --no-index .env.example .env

# 3. Line, word, and character count metrics
(Get-Content services/api/app/main.py).Count
```

---

### 3. Disk Space, Model Weight Tracking & Volume Health

| Diagnostic Task | Linux / Bash | Windows PowerShell | Purpose |
| :--- | :--- | :--- | :--- |
| **Top 10 Largest Folders** | `du -sh * \| sort -hr \| head -n 10` | `Get-ChildItem -Directory \| Select-Object Name, @{N="Size(MB)";E={[math]::Round((Get-ChildItem $_ -Recurse -File \| Measure-Object -Property Length -Sum).Sum / 1MB, 2)}} \| Sort-Object "Size(MB)" -Descending` | Identifies whether `node_modules`, `.next`, or cache files are consuming disk space. |
| **Volume Free Space** | `df -h` | `Get-PSDrive C \| Select-Object Free, Used, @{N="Total";E={$_.Free + $_.Used}}` | Measures raw physical disk headroom. |
| **Locate Large Binaries** | `find . -size +100M` | `Get-ChildItem -Recurse -File \| Where-Object { $_.Length -gt 100MB }` | Detects accidental inclusion of raw model weights or database dumps. |

---

### 4. Cryptographic Checksums & Binary Verification

Ensures downloaded model weights, DLLs, and container archives are bit-for-bit identical to source manifests:

```powershell
# Windows PowerShell:
Get-FileHash -Path deploy/Dockerfile.api -Algorithm SHA256

# Linux / Bash:
sha256sum deploy/Dockerfile.api
```

---

## PART 2: Production War-Room Troubleshooting Toolkit

---

### 1. Port Conflicts & Socket Diagnostics ("Address already in use")

When a previous background worker or rogue uvicorn process refuses to yield a port:

```powershell
# STEP 1: Query which process ID (PID) owns the listening socket
# Windows PowerShell:
Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Format-Table LocalAddress, LocalPort, State, OwningProcess

# Linux:
lsof -i :8000 || ss -tulpn | grep 8000

# STEP 2: Inspect process name and launch path
# Windows PowerShell:
Get-Process -Id <PID> | Select-Object Id, ProcessName, Path, StartTime

# STEP 3: Terminate the rogue process immediately
# Windows PowerShell:
Stop-Process -Id <PID> -Force

# One-liner to kill the port owner automatically without PID lookup:
Stop-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess -Force

# Linux One-Liner:
fuser -k 8000/tcp
```

---

### 2. Network Connectivity, DNS & Socket Health

When backend services cannot reach Dataverse, OpenAI, Qdrant, or Postgres:

```powershell
# 1. DNS Resolution Probe
Resolve-DnsName api.openai.com

# 2. Raw TCP Handshake Test (Bypasses ICMP blocks)
Test-NetConnection -ComputerName localhost -Port 6333

# 3. HTTP Handshake & Latency Breakdown
curl.exe -w "\nDNS: %{time_namelookup}s\nTCP Connect: %{time_connect}s\nTTFB: %{time_starttransfer}s\nTotal: %{time_total}s\nHTTP Status: %{http_code}\n" -o NUL -s http://localhost:8000/readyz
```

---

### 3. CPU Spikes, Memory Leaks & Process Deadlocks

When workers spike to 100% CPU or leak memory during embeddings generation:

```powershell
# Top 5 CPU Consumers
Get-Process | Sort-Object CPU -Descending | Select-Object -First 5 -Property Id, ProcessName, CPU, WorkingSet

# Top 5 Memory Consumers (Formatted in MB)
Get-Process | Sort-Object WorkingSet -Descending | Select-Object -First 5 -Property Id, ProcessName, @{N="RAM (MB)";E={[math]::Round($_.WorkingSet / 1MB, 2)}}
```

---

### 4. Log Forensics & Error Slicing

When pinpointing root-cause exceptions in voluminous log files:

```powershell
# 1. Continuous tail filtering for exceptions
Get-Content -Path app.log -Wait | Select-String -Pattern "ERROR", "CRITICAL", "Exception"

# 2. Contextual Grep (5 lines before, 10 lines after stack trace)
Select-String -Path app.log -Pattern "Traceback" -Context 5, 10

# 3. JSON Structured Log Filtering with JQ
cat logs.jsonl | jq -r 'select(.level == "ERROR") | "\(.timestamp) [\(.logger)] \(.message)"'
```

---

### 5. Python & FastAPI Common Runtime Triage

| Symptom | Diagnostic Command | Root Cause & Resolution |
| :--- | :--- | :--- |
| **`ModuleNotFoundError`** | `python -c "import sys; print(sys.path)"` | Missing directory in Python module search path. Fix: `$env:PYTHONPATH="."`. |
| **Interpreter Mismatch** | `Get-Command python \| Select-Object Source` | Global Python being invoked instead of virtualenv. Fix: `.venv\Scripts\Activate.ps1`. |
| **Broken Package Graph** | `pip check` | Dependency collision or missing sub-dependency. |
| **Uvicorn Silent Exit** | Run with debug logging: `python -m uvicorn app.main:app --log-level debug` | Native C-extensions (PyTorch, Tokenizers) crashing before Python exception handler runs. |

---

### 6. Docker & Container Triage

When containers fail to boot or exit prematurely:

```bash
# 1. Inspect exit codes (Exit 137 = OOM Killed; Exit 1 = Uncaught Exception)
docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.State}}"

# 2. Tail dead container logs
docker logs --tail 100 <container_name>

# 3. Interactive shell inside container filesystem
docker exec -it <container_name> /bin/sh

# 4. Real-time resource stream
docker stats --no-stream

# 5. Inspect container environment variables and network IP
docker inspect <container_name> | jq '.[0].Config.Env'
```

---

### 7. Windows 11 Host Specific Quirks

1. **PowerShell Script Execution Restriction**:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```
2. **Locked File Handles**:
   ```powershell
   Get-Process | Where-Object { $_.Modules.FileName -like "*nexusbridge.db*" } | Select-Object Id, ProcessName
   ```
3. **Long Path Limit Bypass**:
   ```powershell
   New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force
   ```

---

### The 60-Second Disaster Recovery Checklist

Run this sequential battery whenever services appear degraded:

```powershell
# 1. Check listening ports
Get-NetTCPConnection -LocalPort 8000, 3000 -ErrorAction SilentlyContinue

# 2. Probe API readiness
curl.exe -s -o NUL -w "API Status: %{http_code}\n" http://localhost:8000/readyz

# 3. Verify SQLite/Postgres persistence layer
python -c "from services.api.app.db_apply import init_db; init_db(); print('DB OK')"

# 4. Execute offline guardrails selfcheck
python -m guardrails.selfcheck

# 5. Run test suite
python -m pytest tests/ -q
```
