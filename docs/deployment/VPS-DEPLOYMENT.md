# NexusBridge V3 — Production VPS & Cloud Deployment Runbook

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Target Environment:** Ubuntu 22.04 / 24.04 LTS VPS (Hostinger, AWS, Azure, Hetzner)  
> **Deployment Architecture:** Docker Compose + Caddy TLS Reverse Proxy + Non-Root Containers  

---

## 1. Production Topology & Hardening Requirements

NexusBridge V3 is deployed as a coordinated Docker Compose topology:
- **Caddy Edge Proxy:** Automatic HTTPS with Let's Encrypt wildcard TLS (`*.nexusbridge.example`).
- **Least-Privilege Security:** All application containers run as non-root user `UID 10001:10001`.
- **Healthchecks:** Every service specifies an active `healthcheck`; services declare `condition: service_healthy`.
- **Zero Secrets in Code:** All database credentials, JWT secrets, and API keys are injected via environment variables or secret vaults.

---

## 2. Server Provisioning & OS Setup

Run on a fresh Ubuntu 22.04+ LTS host:

```bash
# 1. Update OS packages and install security essentials
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git ufw fail2ban jq

# 2. Configure UFW Firewall
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP (Caddy ACME)
sudo ufw allow 443/tcp   # HTTPS
sudo ufw enable

# 3. Install Docker & Docker Compose
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
```

---

## 3. Deployment Steps

```bash
# 1. Clone repository to /opt/nexusbridge
sudo mkdir -p /opt/nexusbridge
sudo chown -R $USER:$USER /opt/nexusbridge
git clone https://github.com/VijayPaliwalSolutionArchitect/NexusBridge-V2.git /opt/nexusbridge
cd /opt/nexusbridge

# 2. Configure production environment
cp .env.example .env
nano .env   # Set SIMULATE=0, production passwords, and Entra ID secrets

# 3. Build and launch the stack
docker compose up -d --build
```

---

## 4. Verification & Health Probing

```bash
# Check container status
docker compose ps

# Probe gateway health
curl -f http://localhost:8085/health

# Probe API health
curl -f http://localhost:8000/healthz

# Probe RAG service health
curl -f http://localhost:8090/health

# Inspect logs
docker compose logs -f --tail=50 api
```

---

## 5. Automated Backups & Disaster Recovery

Schedule daily PostgreSQL backups via cron:

```bash
# Add to crontab: crontab -e
0 2 * * * docker compose -f /opt/nexusbridge/compose.yaml exec -T postgres pg_dump -U nexusbridge nexusbridge | gzip > /opt/backups/nexusbridge_$(date +\%Y\%m\%d).sql.gz
```
