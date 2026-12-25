import ipaddress
import socket
from urllib.parse import urlparse

from fastapi import HTTPException

# Cloud metadata endpoint: never reachable, even for explicitly-allowed private targets.
METADATA_IPS = {"169.254.169.254", "fd00:ec2::254"}

def _check_ip(ip_str, allow_private=False):
    try: ip=ipaddress.ip_address(ip_str)
    except ValueError: raise HTTPException(400, f"Invalid IP: {ip_str}")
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
    still apply, and redirect targets are re-validated with the same flag."""
    if not url: raise HTTPException(400, "URL required")
    p=urlparse(url)
    if p.scheme not in ("http","https"): raise HTTPException(400, "URL must be http or https")
    if not p.hostname: raise HTTPException(400, "URL must have a host")
    host=p.hostname.lower()
    if host in ("localhost",) and not allow_private: raise HTTPException(400, "localhost blocked")
    try: ipaddress.ip_address(host)
    except ValueError:
        try: infos=socket.getaddrinfo(host, None)
        except OSError: raise HTTPException(400, "Host does not resolve")
        if not infos: raise HTTPException(400, "Host does not resolve")
        for info in infos:
            _check_ip(info[4][0], allow_private)
    else:
        _check_ip(host, allow_private)
    return p

def validate_host(host, allow_private=False):
    if not host: raise HTTPException(400, "host required")
    try:
        ipaddress.ip_address(host); _check_ip(host, allow_private); return
    except ValueError: pass
    try: infos=socket.getaddrinfo(host, None)
    except OSError: raise HTTPException(400, "Host does not resolve")
    for info in infos: _check_ip(info[4][0], allow_private)
