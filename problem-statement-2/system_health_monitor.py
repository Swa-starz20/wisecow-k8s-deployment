#!/usr/bin/env python3
"""System Health Monitoring Script (Problem Statement 2 - Objective 1).

Monitors CPU, memory, disk utilization, and running process count using only
the Python 3 standard library. Prioritizes Linux /proc and ps interfaces with
cross-platform fallbacks for macOS and Windows.
"""

from __future__ import annotations

import argparse
import ctypes
import logging
import os
import platform
import shutil
import subprocess
import sys
import time
from typing import Dict, List, Optional, Tuple


class HealthLogger:
    """Writes timestamped [INFO] and [ALERT] records to a log file."""

    def __init__(self, log_file: str) -> None:
        log_dir = os.path.dirname(os.path.abspath(log_file))
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)

        self.logger = logging.getLogger("system_health_monitor")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()

        handler = logging.FileHandler(log_file, encoding="utf-8")
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname_tag)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)

    def info(self, msg: str) -> None:
        self.logger.info(msg, extra={"levelname_tag": "INFO"})

    def alert(self, msg: str) -> None:
        self.logger.warning(msg, extra={"levelname_tag": "ALERT"})


def _read_linux_cpu_times() -> Tuple[int, int]:
    """Read total and idle CPU jiffies from /proc/stat."""
    with open("/proc/stat", "r", encoding="utf-8") as f:
        first_line = f.readline().strip()
    parts = first_line.split()
    values = [int(x) for x in parts[1:]]
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    total = sum(values)
    return total, idle


def get_cpu_usage(sample_interval: float = 0.5) -> float:
    """Return system CPU utilization percentage."""
    system = platform.system()
    if system == "Linux" and os.path.exists("/proc/stat"):
        t1, i1 = _read_linux_cpu_times()
        time.sleep(sample_interval)
        t2, i2 = _read_linux_cpu_times()
        delta_total = t2 - t1
        delta_idle = i2 - i1
        if delta_total <= 0:
            return 0.0
        return round((1.0 - (delta_idle / delta_total)) * 100.0, 2)

    if system == "Darwin":
        out = subprocess.check_output(
            ["ps", "-A", "-o", "%cpu"], text=True, stderr=subprocess.DEVNULL
        )
        total_cpu = 0.0
        for line in out.splitlines()[1:]:
            line = line.strip()
            if line:
                total_cpu += float(line)
        cores = os.cpu_count() or 1
        return round(min(100.0, total_cpu / cores), 2)

    if system == "Windows":
        out = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return round(float(out), 2) if out else 0.0

    raise RuntimeError(f"Unsupported OS for CPU measurement: {system}")


def get_memory_usage() -> float:
    """Return system RAM utilization percentage."""
    system = platform.system()
    if system == "Linux" and os.path.exists("/proc/meminfo"):
        meminfo: Dict[str, int] = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if ":" in line:
                    key, val = line.split(":", 1)
                    num = val.strip().split()[0]
                    meminfo[key.strip()] = int(num)
        total = meminfo.get("MemTotal", 0)
        if total <= 0:
            return 0.0
        available = meminfo.get("MemAvailable")
        if available is None:
            available = (
                meminfo.get("MemFree", 0)
                + meminfo.get("Buffers", 0)
                + meminfo.get("Cached", 0)
            )
        used = total - available
        return round((used / total) * 100.0, 2)

    if system == "Darwin":
        total_bytes = int(
            subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
        )
        vm_out = subprocess.check_output(["vm_stat"], text=True)
        page_size = 4096
        pages: Dict[str, int] = {}
        for line in vm_out.splitlines():
            if "page size of" in line:
                page_size = int(line.split("page size of")[1].split("bytes")[0].strip())
            elif ":" in line:
                k, v = line.split(":", 1)
                v_clean = v.strip().rstrip(".")
                if v_clean.isdigit():
                    pages[k.strip()] = int(v_clean)
        free_pages = pages.get("Pages free", 0) + pages.get("Pages inactive", 0)
        used_bytes = total_bytes - (free_pages * page_size)
        return round((used_bytes / total_bytes) * 100.0, 2)

    if system == "Windows":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        mem_status = MEMORYSTATUSEX()
        mem_status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem_status))
        return round(float(mem_status.dwMemoryLoad), 2)

    raise RuntimeError(f"Unsupported OS for memory measurement: {system}")


def get_disk_usage(path: str) -> float:
    """Return disk space utilization percentage for the given mount/path."""
    usage = shutil.disk_usage(path)
    if usage.total <= 0:
        return 0.0
    return round((usage.used / usage.total) * 100.0, 2)


def get_process_stats() -> Tuple[int, List[Tuple[str, str, float, float]]]:
    """Return (total_processes, [(pid, name, cpu_pct, mem_pct), ...])."""
    system = platform.system()
    processes: List[Tuple[str, str, float, float]] = []

    if system in ("Linux", "Darwin"):
        cmd = (
            ["ps", "-eo", "pid,comm,%cpu,%mem", "--no-headers"]
            if system == "Linux"
            else ["ps", "-axo", "pid,comm,%cpu,%mem"]
        )
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
        lines = out.splitlines()
        if system == "Darwin" and lines:
            lines = lines[1:]
        for line in lines:
            parts = line.split(None, 3)
            if len(parts) == 4:
                pid, comm, cpu_s, mem_s = parts
                try:
                    processes.append((pid, comm, float(cpu_s), float(mem_s)))
                except ValueError:
                    continue
        return len(processes), processes

    if system == "Windows":
        out = subprocess.check_output(
            ["tasklist", "/FO", "CSV", "/NH"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        lines = [ln for ln in out.splitlines() if ln.strip()]
        return len(lines), processes

    return 0, processes


def get_top_processes(
    processes: List[Tuple[str, str, float, float]], by: str = "cpu", limit: int = 3
) -> List[Tuple[str, str, float, float]]:
    """Return top N processes sorted by 'cpu' or 'mem'."""
    if processes:
        key_idx = 2 if by == "cpu" else 3
        return sorted(processes, key=lambda p: p[key_idx], reverse=True)[:limit]

    if platform.system() == "Windows":
        prop = "CPU" if by == "cpu" else "WorkingSet64"
        cmd = (
            f"Get-Process | Sort-Object {prop} -Descending | "
            f"Select-Object -First {limit} Id,ProcessName,CPU,WorkingSet64 | "
            "ForEach-Object { \"$($_.Id)|$($_.ProcessName)|$([math]::Round($_.CPU,2))|$([math]::Round($_.WorkingSet64/1MB,1))\" }"
        )
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", cmd],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            result: List[Tuple[str, str, float, float]] = []
            for line in out.splitlines():
                parts = line.strip().split("|")
                if len(parts) == 4:
                    pid, name, cpu_s, mem_mb_s = parts
                    result.append(
                        (
                            pid,
                            name,
                            float(cpu_s or 0.0),
                            float(mem_mb_s or 0.0),
                        )
                    )
            return result
        except Exception:
            return []

    return []


def run_check(args: argparse.Namespace, logger: HealthLogger) -> int:
    """Execute a single health check cycle. Returns 0 if healthy, 1 if alerted."""
    cpu_pct = get_cpu_usage()
    mem_pct = get_memory_usage()
    disk_pct = get_disk_usage(args.disk_path)
    proc_count, proc_list = get_process_stats()

    alerts: List[str] = []
    if cpu_pct > args.cpu_threshold:
        alerts.append(f"CPU usage {cpu_pct:.1f}% > {args.cpu_threshold:.1f}%")
    if mem_pct > args.mem_threshold:
        alerts.append(f"Memory usage {mem_pct:.1f}% > {args.mem_threshold:.1f}%")
    if disk_pct > args.disk_threshold:
        alerts.append(
            f"Disk usage ({args.disk_path}) {disk_pct:.1f}% > {args.disk_threshold:.1f}%"
        )
    if proc_count > args.proc_threshold:
        alerts.append(f"Process count {proc_count} > {args.proc_threshold}")

    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    status_label = "ALERT" if alerts else "HEALTHY"

    summary_lines = [
        f"=== System Health Summary ({timestamp}) ===",
        f"Status         : {status_label}",
        f"Host / OS      : {platform.node()} ({platform.system()} {platform.release()})",
        f"CPU Usage      : {cpu_pct:6.2f}%  (threshold: {args.cpu_threshold:.1f}%)",
        f"Memory Usage   : {mem_pct:6.2f}%  (threshold: {args.mem_threshold:.1f}%)",
        f"Disk Usage     : {disk_pct:6.2f}%  (path: {args.disk_path}, threshold: {args.disk_threshold:.1f}%)",
        f"Process Count  : {proc_count:<6d}  (threshold: {args.proc_threshold})",
    ]

    metric_log = (
        f"CPU={cpu_pct:.2f}% | MEM={mem_pct:.2f}% | "
        f"DISK({args.disk_path})={disk_pct:.2f}% | PROCS={proc_count}"
    )

    if alerts:
        summary_lines.append("Alerts Triggered:")
        for alert_msg in alerts:
            summary_lines.append(f"  - [ALERT] {alert_msg}")
            logger.alert(f"{alert_msg} ({metric_log})")

        top_cpu = get_top_processes(proc_list, by="cpu", limit=3)
        top_mem = get_top_processes(proc_list, by="mem", limit=3)
        unit = "MB" if platform.system() == "Windows" else "%"

        if top_cpu:
            summary_lines.append("Top 3 CPU-Consuming Processes:")
            for pid, name, cpu_v, mem_v in top_cpu:
                line = f"  PID={pid:<7} NAME={name:<20} CPU={cpu_v:<6} MEM={mem_v}{unit}"
                summary_lines.append(line)
                logger.alert(f"Top CPU Process: {line.strip()}")

        if top_mem:
            summary_lines.append("Top 3 Memory-Consuming Processes:")
            for pid, name, cpu_v, mem_v in top_mem:
                line = f"  PID={pid:<7} NAME={name:<20} MEM={mem_v}{unit:<4} CPU={cpu_v}"
                summary_lines.append(line)
                logger.alert(f"Top MEM Process: {line.strip()}")
    else:
        logger.info(f"All metrics within thresholds ({metric_log})")

    print("\n".join(summary_lines))
    return 1 if alerts else 0


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    default_disk = os.path.abspath(os.sep)
    parser = argparse.ArgumentParser(
        description="Monitor CPU, memory, disk, and process count against thresholds."
    )
    parser.add_argument(
        "--cpu-threshold",
        type=float,
        default=80.0,
        help="CPU utilization alert threshold in %% (default: 80.0)",
    )
    parser.add_argument(
        "--mem-threshold",
        type=float,
        default=80.0,
        help="Memory utilization alert threshold in %% (default: 80.0)",
    )
    parser.add_argument(
        "--disk-threshold",
        type=float,
        default=85.0,
        help="Disk utilization alert threshold in %% (default: 85.0)",
    )
    parser.add_argument(
        "--proc-threshold",
        type=int,
        default=300,
        help="Running process count alert threshold (default: 300)",
    )
    parser.add_argument(
        "--disk-path",
        type=str,
        default=default_disk,
        help=f"Filesystem path to check disk usage (default: {default_disk})",
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default=os.path.join("problem-statement-2", "system_health.log"),
        help="Path to log file (default: problem-statement-2/system_health.log)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=None,
        help="Optional continuous watch interval in seconds (runs once if omitted)",
    )
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    logger = HealthLogger(args.log_file)

    if args.interval is None:
        return run_check(args, logger)

    last_code = 0
    try:
        while True:
            last_code = run_check(args, logger)
            print()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nMonitoring stopped by user.")
    return last_code


if __name__ == "__main__":
    sys.exit(main())
