"""SentinelOps agent collectors package."""

from .system import (
    SystemCollector,
    collect_metrics,
    get_cpu_temp_c,
    get_load_avg,
    get_os_info,
)

__all__ = [
    "SystemCollector",
    "collect_metrics",
    "get_cpu_temp_c",
    "get_load_avg",
    "get_os_info",
]
