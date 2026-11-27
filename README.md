# Wisecow DevOps Assessment: Kubernetes + TLS + CI/CD & Health Monitoring

This repository implements **both Problem Statement 1 and Problem Statement 2**:

- **Problem Statement 1:** Production-ready containerization, Kubernetes deployment, TLS termination, and GitHub Actions CI/CD pipeline for the **Wisecow** web server (`fortune-mod` + `cowsay` over `netcat-openbsd` on port `4499`).
- **Problem Statement 2 ([`problem-statement-2/`](./problem-statement-2/README.md)):** Zero-dependency Python 3 **System Health Monitoring Script** (Objective 1) and **Application Health Checker** (Objective 4).

---

## Problem Statement 1: Wisecow Kubernetes + TLS + CI/CD

### Architecture Overview

```mermaid
flowchart LR
    Dev[Developer Push to main] --> GHA[GitHub Actions CI/CD]
    GHA -->|1. Build & Push| GHCR[(GitHub Container Registry<br/>ghcr.io/swa-starz20/wisecow)]
    GHA -->|2. kubectl apply & rollout| K8S[Kubernetes Cluster]
    Client[Client HTTPS Request<br/>https://wisecow.local] -->|TLS 443| Ingress[NGINX Ingress Controller<br/>Secret: wisecow-tls]
    Ingress -->|HTTP 80| Svc[Service: wisecow<br/>ClusterIP :80 -> :4499]
    Svc --> Pod1[Wisecow Pod 1<br/>:4499]
    Svc --> Pod2[Wisecow Pod 2<br/>:4499]
    GHCR -.->|Pull Image| Pod1
    GHCR -.->|Pull Image| Pod2
```

---

## Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci-cd.yml          # GitHub Actions CI (GHCR) + CD (Kubernetes)
├── k8s/
│   ├── namespace.yaml         # Dedicated `wisecow` namespace
│   ├── deployment.yaml        # 2 replicas, RollingUpdate, probes, resource limits
│   ├── service.yaml           # ClusterIP service (:80 -> :4499) + NodePort option
│   ├── tls-cert.yaml          # Option A: cert-manager ClusterIssuer & Certificate
│   └── ingress.yaml           # NGINX Ingress with TLS termination on port 443
├── problem-statement-2/
│   ├── system_health_monitor.py  # Objective 1: CPU, memory, disk & process monitor
│   ├── app_health_checker.py     # Objective 4: HTTP/HTTPS uptime & latency checker
│   └── README.md                 # CLI usage & sample outputs
├── scripts/
│   └── generate-tls.sh        # Option B: OpenSSL self-signed TLS Secret generator
├── .dockerignore
├── .gitattributes             # Enforces LF line endings for shell scripts
├── Dockerfile                 # Non-root Debian Bookworm image with HEALTHCHECK
├── wisecow.sh                 # Wisecow HTTP server (port 4499)
└── README.md
```

---

## 1. Local Docker Build & Smoke Test

Build the image locally:

```bash
docker build -t wisecow:local .
```

Run the container in detached mode on port `4499`:

```bash
docker run -d --name wisecow-test -p 4499:4499 wisecow:local
```

Verify the server responds with cow wisdom:

```bash
curl -i http://localhost:4499
```

Clean up the test container:

```bash
docker rm -f wisecow-test
```

---

## 2. Local Kubernetes Deployment (Minikube / Kind)

### Step 1: Enable NGINX Ingress Controller

* **Minikube:**
  ```bash
  minikube addons enable ingress
  ```
* **Kind:**
  ```bash
  kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
  kubectl wait --namespace ingress-nginx \
    --for=condition=ready pod \
    --selector=app.kubernetes.io/component=controller \
    --timeout=120s
  ```

### Step 2: Configure TLS (Choose Option A or Option B)

#### Option A — Automated TLS with `cert-manager`
If `cert-manager` is installed in your cluster:

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/tls-cert.yaml
```

*(For public production domains, update the `letsencrypt-prod` template in `k8s/tls-cert.yaml` and reference it in `k8s/ingress.yaml`.)*

#### Option B — Direct Self-Signed TLS Secret (No `cert-manager` required)
Run the helper script to generate a self-signed certificate for `wisecow.local` and create the `wisecow-tls` secret directly in the `wisecow` namespace:

```bash
chmod +x scripts/generate-tls.sh
./scripts/generate-tls.sh
```

### Step 3: Deploy Wisecow Manifests

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml
```

Verify all pods and ingress are ready:

```bash
kubectl get pods,svc,ingress -n wisecow
```

### Step 4: Map `wisecow.local` and Test HTTPS

1. Get your Ingress IP:
   * **Minikube:** `minikube ip` (or run `minikube tunnel` in a separate terminal and use `127.0.0.1`)
   * **Kind:** `127.0.0.1`
2. Add the host entry to `/etc/hosts` (Linux/macOS) or `C:\Windows\System32\drivers\etc\hosts` (Windows):
   ```text
   127.0.0.1 wisecow.local
   ```
3. Test TLS termination over HTTPS:
   ```bash
   curl -k https://wisecow.local
   ```

---

## 3. CI/CD Setup (GitHub Actions + GHCR + Kubernetes)

The workflow in `.github/workflows/ci-cd.yml` runs on every push to `main` (and manual `workflow_dispatch`):

1. **Build & Push (`build-and-push`):** Automatically authenticates to `ghcr.io` using `${{ secrets.GITHUB_TOKEN }}` and pushes `ghcr.io/swa-starz20/wisecow:latest` and `ghcr.io/swa-starz20/wisecow:<commit-sha>`.
2. **Deploy (`deploy`):** Runs when `KUBECONFIG_DATA` is configured in GitHub Secrets, applies `/k8s` manifests, updates the deployment image to the exact commit SHA, and waits for rollout completion.

### Making the GHCR Package Public
1. After the first CI run succeeds, go to your GitHub profile -> **Packages** -> **wisecow**.
2. Click **Package settings** (right sidebar).
3. Under **Danger Zone**, click **Change visibility** -> select **Public**.
   *(This allows any Kubernetes cluster to pull `ghcr.io/swa-starz20/wisecow` without needing an `imagePullSecret`.)*

### Configuring `KUBECONFIG_DATA` for Continuous Deployment
1. Base64-encode your kubeconfig file (ensure single-line output):
   * **Linux:**
     ```bash
     base64 -w0 ~/.kube/config
     ```
   * **macOS:**
     ```bash
     base64 -i ~/.kube/config | tr -d '\n'
     ```
   * **Windows (PowerShell):**
     ```powershell
     [Convert]::ToBase64String([IO.File]::ReadAllBytes("$HOME\.kube\config"))
     ```
2. In your GitHub repository, navigate to **Settings** -> **Secrets and variables** -> **Actions** -> **New repository secret**.
3. Name: `KUBECONFIG_DATA`
4. Value: Paste the base64 string and save.

---

## Problem Statement 2: System & Application Health Monitoring

Implemented in [`problem-statement-2/`](./problem-statement-2/README.md) using **Python 3 standard library only** (zero external `pip` dependencies):

1. **System Health Monitor ([`problem-statement-2/system_health_monitor.py`](./problem-statement-2/system_health_monitor.py)):**
   - Monitors CPU, RAM, Disk (`/`), and running process count against configurable CLI thresholds (`--cpu-threshold`, `--mem-threshold`, `--disk-threshold`, `--proc-threshold`).
   - Lists top 3 CPU and memory-consuming processes on alert, logs timestamped `[INFO]` / `[ALERT]` entries to `problem-statement-2/system_health.log`, and exits `0` (healthy) or `1` (alert).
   ```bash
   python3 problem-statement-2/system_health_monitor.py
   ```

2. **Application Health Checker ([`problem-statement-2/app_health_checker.py`](./problem-statement-2/app_health_checker.py)):**
   - Probes HTTP/HTTPS endpoints (`--url`, `--timeout`, `--insecure` for self-signed TLS, `--retries`), measures latency in `ms`, reports `UP` (`200–299`, exit `0`) or `DOWN` (exit `1`), and logs to `problem-statement-2/app_health.log`.
   ```bash
   python3 problem-statement-2/app_health_checker.py --url https://wisecow.local --insecure
   ```
