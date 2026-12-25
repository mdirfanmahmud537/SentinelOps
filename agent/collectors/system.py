"""SentinelOps monitoring agent — system metrics collectors.

Platform-safe by design: every platform-specific call is guarded, so the
same code runs on Linux and Windows. Linux-only data (load average,
CPU temperature via sensors) is included only when the platform reports it.
"""

from __future__ import annotations

import os
import platform
import socket
import time

import psutil


def get_hostname() -> str:
    """Return the machine hostname (override via AGENT_HOSTNAME in config)."""
    return socket.gethostname()


def get_os_info() -> str:
    """Human-readable OS string, e.g. ``Linux 6.8.0 (x86_64)``."""
    return f"{platform.system()} {platform.release()} ({platform.machine()})"


def get_load_avg() -> list[float] | None:
    """1/5/15-minute load averages, or None where unsupported (Windows)."""
    getloadavg = getattr(os, "getloadavg", None)
    if getloadavg is None:
        return None
    try:
        return [float(v) for v in getloadavg()]
    except (OSError, ValueError):
        return None


def get_cpu_temp_c() -> float | None:
    """CPU temperature in Celsius, or None when no sensor is available.

    ``psutil.sensors_temperatures()`` exists on Linux/FreeBSD only and
    returns {} on machines without readable sensors — both cases yield None.
    """
    sensors = getattr(psutil, "sensors_temperatures", None)
    if sensors is None:
        return None
    try:
        temps = sensors()
    except (AttributeError, OSError, NotImplementedError):
        return None
    if not temps:
        return None
    # Prefer a sensor literally named for the CPU; otherwise take the first
    # reading with a plausible current temperature. Some virtual sensors
    # report -273.15 (absolute zero) as a "no reading" placeholder — that is
    # not a real temperature and must never leak into the payload.
    def _plausible(entries) -> float | None:
        for entry in entries:
            value = float(entry.current)
            if -40.0 <= value <= 150.0:
                return value
        return None

    for preferred in ("coretemp", "cpu_thermal", "k10temp", "zenpower"):
        entries = temps.get(preferred)
        if entries:
            value = _plausible(entries)
            if value is not None:
                return value
    for entries in temps.values():
        value = _plausible(entries)
        if value is not None:
            return value
    return None


def _disk_root() -> str:
    """Filesystem root to measure: ``C:\\`` on Windows, ``/`` elsewhere."""
    return "C:\\" if os.name == "nt" else "/"


class SystemCollector:
    """Collects one ingest payload per call; rates need two samples.

    Disk read/write and network rx/tx rates are computed from the delta
    since the previous ``collect()`` call. The first call reports 0.0 for
    all rates (there is no earlier sample to compare against).
    """

    def __init__(self) -> None:
        self._prev_time: float | None = None
        self._prev_disk_read: int | None = None
        self._prev_disk_write: int | None = None
        self._prev_net_rx: int | None = None
        self._prev_net_tx: int | None = None

    @staticmethod
    def _rate(current: int, previous: int | None, elapsed: float) -> float:
        if previous is None or elapsed <= 0:
            return 0.0
        return max(0.0, (current - previous) / elapsed)

    def collect(self) -> dict:
        """Return a dict matching the ``POST /agents/ingest`` contract body."""
        now = time.time()
        elapsed = now - self._prev_time if self._prev_time is not None else 0.0

        cpu_percent = float(psutil.cpu_percent(interval=0.1))
        cpu_count = psutil.cpu_count(logical=True) or 1

        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(_disk_root())

        disk_io = psutil.disk_io_counters()
        net_io = psutil.net_io_counters()

        disk_read_bps = self._rate(
            disk_io.read_bytes if disk_io else 0, self._prev_disk_read, elapsed
        )
        disk_write_bps = self._rate(
            disk_io.write_bytes if disk_io else 0, self._prev_disk_write, elapsed
        )
        net_rx_bps = self._rate(
            net_io.bytes_recv if net_io else 0, self._prev_net_rx, elapsed
        )
        net_tx_bps = self._rate(
            net_io.bytes_sent if net_io else 0, self._prev_net_tx, elapsed
        )

        self._prev_time = now
        # Keep None when counters are unavailable: storing 0 made the next
        # real sample look like an enormous rate spike.
        self._prev_disk_read = disk_io.read_bytes if disk_io else None
        self._prev_disk_write = disk_io.write_bytes if disk_io else None
        self._prev_net_rx = net_io.bytes_recv if net_io else None
        self._prev_net_tx = net_io.bytes_sent if net_io else None

        payload: dict = {
            "hostname": get_hostname(),
            "os_info": get_os_info(),
            "cpu_percent": cpu_percent,
            "cpu_count": int(cpu_count),
            "memory_percent": float(mem.percent),
            "memory_used_bytes": int(mem.used),
            "memory_total_bytes": int(mem.total),
            "disk_percent": float(disk.percent),
            "disk_used_bytes": int(disk.used),
            "disk_total_bytes": int(disk.total),
            "disk_read_bps": float(disk_read_bps),
            "disk_write_bps": float(disk_write_bps),
            "net_rx_bps": float(net_rx_bps),
            "net_tx_bps": float(net_tx_bps),
            "uptime_seconds": max(0, int(now - psutil.boot_time())),
        }

        load_avg = get_load_avg()
        if load_avg is not None:
            payload["load_avg"] = load_avg

        cpu_temp = get_cpu_temp_c()
        if cpu_temp is not None:
            payload["cpu_temp_c"] = cpu_temp

        return payload


def collect_metrics() -> dict:
    """One-shot convenience wrapper (first call: rates are 0.0)."""
    return SystemCollector().collect()
