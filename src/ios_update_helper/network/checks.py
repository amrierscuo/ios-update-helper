"""Read-only network checks for the Apple services an update needs.

The checks resolve each host, open a TCP connection and, for HTTPS hosts, complete a TLS handshake with
certificate validation. They do not download firmware or decryption keys and never change DNS, proxy,
firewall or hosts settings.

pymobiledevice3 sends TSS (signing) requests to ``http://gs.apple.com`` over plain HTTP on port 80, so
that host is checked on the same port without TLS. (Its HTTPS endpoint chains to the Apple Root CA, which
public trust stores do not contain; checking it would only produce a misleading failure.)
"""
from __future__ import annotations

import socket
import ssl
import time
from dataclasses import dataclass

# host: (purpose, port, TLS with certificate validation)
HOSTS = {
    "gs.apple.com": ("Apple signing server (TSS), plain HTTP as used by pymobiledevice3", 80, False),
    "wkms-public.apple.com": ("Decryption key service (WKMS), redirects to the CDN below", 443, True),
    "fcs-keys-pub-prod.cdn-apple.com": ("CDN that serves WKMS keys", 443, True),
    "updates.cdn-apple.com": ("Firmware downloads", 443, True),
}


@dataclass
class HostCheck:
    host: str
    purpose: str
    addresses: list[str]
    tcp_ms: float | None
    tls_ms: float | None
    tls_version: str | None
    error: str | None
    port: int = 443

    @property
    def ok(self) -> bool:
        return self.error is None


def check_host(host: str, purpose: str = "", timeout: float = 10.0, port: int = 443, tls: bool = True) -> HostCheck:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        return HostCheck(host, purpose, [], None, None, None, f"DNS lookup failed: {exc}", port)
    addrs = sorted({i[4][0] for i in infos})
    t0 = time.perf_counter()
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except OSError as exc:
        return HostCheck(host, purpose, addrs, None, None, None, f"TCP connection failed: {exc}", port)
    tcp_ms = (time.perf_counter() - t0) * 1000
    if not tls:
        sock.close()
        return HostCheck(host, purpose, addrs, round(tcp_ms, 1), None, None, None, port)
    ctx = ssl.create_default_context()  # certificate validation stays on
    try:
        t1 = time.perf_counter()
        with ctx.wrap_socket(sock, server_hostname=host) as tls:
            return HostCheck(host, purpose, addrs, round(tcp_ms, 1), round((time.perf_counter() - t1) * 1000, 1),
                             tls.version(), None, port)
    except (ssl.SSLError, OSError) as exc:
        return HostCheck(host, purpose, addrs, round(tcp_ms, 1), None, None, f"TLS handshake failed: {exc}", port)
    finally:
        sock.close()


def check_all(timeout: float = 10.0) -> list[HostCheck]:
    return [check_host(h, purpose, timeout, port, tls) for h, (purpose, port, tls) in HOSTS.items()]


def detect_proxy() -> dict:
    """Reports the WinINET proxy settings (read-only)."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
            enabled = winreg.QueryValueEx(k, "ProxyEnable")[0]
            server = winreg.QueryValueEx(k, "ProxyServer")[0] if enabled else None
            return {"enabled": bool(enabled), "server": server}
    except Exception:
        return {"enabled": None, "server": None}
