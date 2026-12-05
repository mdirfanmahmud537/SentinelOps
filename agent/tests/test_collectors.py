"""Collector tests: values returned on this (Linux) machine must be sane."""

import os

from collectors.system import (
    SystemCollector,
    collect_metrics,
    get_cpu_temp_c,
    get_load_avg,
    get_os_info,
)


def test_collect_returns_contract_fields():
    payload = collect_metrics()
    required = {
        "hostname", "os_info", "cpu_percent", "cpu_count",
        "memory_percent", "memory_used_bytes", "memory_total_bytes",
        "disk_percent", "disk_used_bytes", "disk_total_bytes",
        "disk_read_bps", "disk_write_bps", "net_rx_bps", "net_tx_bps",
        "uptime_seconds",
    }
    assert required <= payload.keys(), f"missing fields: {required - payload.keys()}"


def test_collect_values_are_sane():
    payload = collect_metrics()
    assert isinstance(payload["hostname"], str) and payload["hostname"]
    assert isinstance(payload["os_info"], str) and "Linux" in payload["os_info"]
    assert 0.0 <= payload["cpu_percent"] <= 100.0
    assert payload["cpu_count"] >= 1
    assert 0.0 <= payload["memory_percent"] <= 100.0
    assert 0 < payload["memory_used_bytes"] <= payload["memory_total_bytes"]
    assert 0.0 <= payload["disk_percent"] <= 100.0
    assert 0 < payload["disk_used_bytes"] <= payload["disk_total_bytes"]
    for key in ("disk_read_bps", "disk_write_bps", "net_rx_bps", "net_tx_bps"):
        assert payload[key] >= 0.0, key
    assert payload["uptime_seconds"] > 0


def test_rates_are_zero_on_first_sample_and_nonnegative_after():
    collector = SystemCollector()
    first = collector.collect()
    assert first["disk_read_bps"] == 0.0
    assert first["net_rx_bps"] == 0.0
    second = collector.collect()
    for key in ("disk_read_bps", "disk_write_bps", "net_rx_bps", "net_tx_bps"):
        assert second[key] >= 0.0, key


def test_load_avg_present_on_linux():
    # os.getloadavg exists on Linux; the collector must surface it.
    assert hasattr(os, "getloadavg")
    load_avg = get_load_avg()
    assert load_avg is not None and len(load_avg) == 3
    assert all(v >= 0.0 for v in load_avg)
    assert "load_avg" in collect_metrics()


def test_cpu_temp_is_none_or_plausible():
    temp = get_cpu_temp_c()
    # This VM has no readable sensor; either way the value must be plausible.
    assert temp is None or -40.0 <= temp <= 150.0


def test_os_info_format():
    info = get_os_info()
    assert info.startswith("Linux")
