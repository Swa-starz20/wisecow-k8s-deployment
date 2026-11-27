# Problem Statement 2 — System & Application Health Monitoring

Zero-dependency **Python 3** monitoring scripts using only the Python standard library (`os`, `shutil`, `subprocess`, `time`, `argparse`, `logging`, `urllib.request`, `ssl`, etc.).

---

## 1. System Health Monitoring Script (`system_health_monitor.py`)

Monitors **CPU**, **Memory (RAM)**, **Disk space**, and **Running Process Count** against configurable thresholds. On Linux, it reads `/proc/stat`, `/proc/meminfo`, `shutil.disk_usage`, and `ps` directly (with fallbacks for macOS and Windows). When any threshold is breached, it prints and logs the **top 3 CPU- and memory-consuming processes** and exits with code `1`.

### CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--cpu-threshold` | `80.0` | CPU utilization alert threshold (%) |
| `--mem-threshold` | `80.0` | Memory utilization alert threshold (%) |
| `--disk-threshold` | `85.0` | Disk utilization alert threshold (%) |
| `--proc-threshold` | `300` | Running process count alert threshold |
| `--disk-path` | `/` (or OS root) | Filesystem path to check |
| `--log-file` | `problem-statement-2/system_health.log` | Output log file path |
| `--interval` | `None` | Optional continuous watch interval in seconds |

### Usage Examples

```bash
# Single check with default thresholds
python3 problem-statement-2/system_health_monitor.py

# Custom thresholds + continuous watch every 10 seconds
python3 problem-statement-2/system_health_monitor.py \
  --cpu-threshold 75 \
  --mem-threshold 80 \
  --disk-threshold 85 \
  --proc-threshold 250 \
  --interval 10
```

### Sample Console Output

```text
=== System Health Summary (2026-11-27 16:00:00) ===
Status         : HEALTHY
Host / OS      : k8s-worker-01 (Linux 6.8.0)
CPU Usage      :  14.25%  (threshold: 80.0%)
Memory Usage   :  42.10%  (threshold: 80.0%)
Disk Usage     :  38.50%  (path: /, threshold: 85.0%)
Process Count  : 142     (threshold: 300)
```

---

## 2. Application Health Checker (`app_health_checker.py`)

Checks HTTP/HTTPS endpoint availability, HTTP status codes (`200–299` = `UP`, otherwise `DOWN`), and response latency in milliseconds (`ms`), with retry support and `--insecure` mode for self-signed TLS certificates (e.g., `https://wisecow.local`).

### CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--url` | `https://wisecow.local` | Target HTTP/HTTPS URL to check |
| `--timeout` | `5.0` | Request timeout in seconds |
| `--insecure` | `False` | Skip TLS certificate verification (self-signed certs) |
| `--retries` | `2` | Number of retries on failure |
| `--log-file` | `problem-statement-2/app_health.log` | Output log file path |

### Usage Examples

```bash
# Check local Wisecow HTTPS Ingress with self-signed TLS
python3 problem-statement-2/app_health_checker.py --url https://wisecow.local --insecure

# Check local Wisecow HTTP endpoint
python3 problem-statement-2/app_health_checker.py --url http://localhost:4499

# Check a public endpoint
python3 problem-statement-2/app_health_checker.py --url https://httpbin.org/status/200
```

### Sample Console Output (`UP` / `DOWN`)

```text
=== Application Health Check (2026-11-27 16:00:05) ===
URL         : https://wisecow.local
Status      : UP
HTTP Code   : 200
Latency     : 18.42 ms
Detail      : Application is functioning correctly
```

```text
=== Application Health Check (2026-11-27 16:00:12) ===
URL         : http://localhost:4499
Status      : DOWN
HTTP Code   : N/A
Latency     : 2.15 ms
Detail      : Connection error: [Errno 111] Connection refused
```
