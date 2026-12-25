import ipaddress
import re
import socket
from urllib.parse import urlparse

from fastapi import HTTPException

# Cloud metadata endpoints: never reachable, even for explicitly-allowed
# private targets. Includes GCP/AWS/Azure IMDS, ECS task metadata and
# Alibaba Cloud metadata.
METADATA_IPS = {"169.254.169.254", "169.254.170.2", "100.100.100.200", "fd00:ec2::254"}


def _normalise(ip):
    # ::ffff:169.254.169.254 must not bypass the metadata block: unwrap
    # IPv4-mapped / 6to4 / Teredo forms to the embedded IPv4 address.
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        return mapped
    for attr in ("sixtofour", "teredo"):
        embedded = getattr(ip, attr, None)
        if embedded is not None:
            return embedded[1] if attr == "teredo" else embedded
    return ip


def _check_ip(ip_str, allow_private=False):
    try: ip = ipaddress.ip_address(ip_str)
    except ValueError: raise HTTPException(400, f"Invalid IP: {ip_str}")
    ip = _normalise(ip)
    if str(ip) in METADATA_IPS:
        raise HTTPException(400, "Metadata IP blocked")
    if allow_private:
        return ip
    if not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        raise HTTPException(400, "URL resolves to a non-public IP (SSRF blocked)")
    return ip


def validate_url(url, allow_private=False):
    """Validate a monitoring URL. By default only public IPs are allowed (SSRF).
    With allow_private=True (explicit admin/owner opt-in per service) private and
    loopback targets are permitted for controlled local monitoring (e.g. the demo
    service), but the scheme/host/resolution checks and the metadata-IP block
    still apply, and redirect targets are re-validated with the same flag.

    NOTE: this resolves DNS here and the HTTP client resolves again when it
    connects, so a DNS-rebinding attacker with a near-zero TTL can still race
    the two lookups. Closing that fully requires connecting to the validated
    IP with Host/SNI pinning; re-validating at check time (checker.py) only
    narrows the window."""
    if not url or not isinstance(url, str): raise HTTPException(400, "URL required")
    p = urlparse(url)
    if p.scheme not in ("http", "https"): raise HTTPException(400, "URL must be http or https")
    if not p.hostname: raise HTTPException(400, "URL must have a host")
    if p.username or p.password:
        # Embedded credentials would be stored in plaintext and returned to
        # every workspace viewer in service_out; use auth_header instead.
        raise HTTPException(400, "URL must not contain credentials; use the auth header field")
    try:
        port = p.port
    except ValueError:
        raise HTTPException(400, "URL has an invalid port")
    if port is not None and not (1 <= port <= 65535):
        raise HTTPException(400, "URL has an invalid port")
    host = p.hostname.lower()
    if host in ("localhost",) and not allow_private: raise HTTPException(400, "localhost blocked")
    try: ipaddress.ip_address(host)
    except ValueError:
        try: infos = socket.getaddrinfo(host, None)
        except OSError: raise HTTPException(400, "Host does not resolve")
        if not infos: raise HTTPException(400, "Host does not resolve")
        for info in infos:
            _check_ip(info[4][0], allow_private)
    else:
        _check_ip(host, allow_private)
    return p


_HOST_RE = re.compile(r"^[A-Za-z0-9._\-]+$")


def validate_host(host, allow_private=False):
    if not host or not isinstance(host, str): raise HTTPException(400, "host required")
    host = host.strip()
    try:
        ipaddress.ip_address(host); _check_ip(host, allow_private); return
    except ValueError: pass
    if not _HOST_RE.match(host):
        raise HTTPException(400, "Invalid host")
    if host.lower() == "localhost" and not allow_private:
        raise HTTPException(400, "localhost blocked")
    try: infos = socket.getaddrinfo(host, None)
    except OSError: raise HTTPException(400, "Host does not resolve")
    if not infos: raise HTTPException(400, "Host does not resolve")
    for info in infos: _check_ip(info[4][0], allow_private)
