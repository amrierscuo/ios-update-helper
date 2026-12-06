"""Removes personal and device-identifying data before anything is shown, stored in a report or shared.

Two layers:

* :func:`sanitize_obj` works on structured data (dicts, lists, dataclass dicts) **before** it is
  serialized. Values of sensitive keys (``ecid``, ``udid``, ``serial_number``, ``device_name``, ``token``,
  ``instance_id``...) are replaced whole, whatever they look like; other strings go through
  :func:`sanitize`. Serializing afterwards always produces valid JSON.
* :func:`sanitize` works on free text (log lines, messages) with pattern rules.

The rules are deliberately aggressive: a redacted harmless value is better than a leaked identifier.
Raw logs written by Apple Devices, iTunes or pymobiledevice3 are never sanitized in place: they are
private and must not be shared.
"""
from __future__ import annotations

import getpass
import os
import re
from typing import Any

REDACTED = "<redacted>"

_V = r"[^\s,'\"}()\[\]<>]"   # characters of an unquoted secret value

_RULES: list[tuple[str, re.Pattern[str], str]] = [
    # UDID: 8-hex '-' 16-hex style (modern devices) and 40-hex legacy UDIDs
    ("udid", re.compile(r"\b[0-9A-F]{8}-[0-9A-F]{16}\b", re.I), "<udid>"),
    ("udid40", re.compile(r"\b[0-9a-f]{40}\b", re.I), "<udid>"),
    # ECID in hex (0x...) or decimal next to the word ECID
    ("ecid_kv", re.compile(r"(?i)(ap)?ecid['\"]?\s*[:=]\s*['\"]?(0x[0-9a-f]+|\d{6,})"), r"\1ECID: <ecid>"),
    ("ecid_hdr", re.compile(r"(?i)(x-intnt-apecid=)\d+"), r"\1<ecid>"),
    ("ecid_arg", re.compile(r"(?i)(--ecid[\s=]+)(?!<)\S+"), r"\1<ecid>"),
    ("ecid_tag", re.compile(r"(?i)\bECID:\s*[0-9A-F]{6,}\b"), "ECID: <ecid>"),
    ("chipid", re.compile(r"(?i)(uniquechipid['\"]?\s*[:=]\s*['\"]?)\d{6,}"), r"\1<ecid>"),
    # Serial numbers
    ("serial_kv", re.compile(r"(?i)(serial(\s*|_)?(number)?['\"]?\s*[:=]\s*['\"]?)[A-Z0-9]{8,14}\b"), r"\1<serial>"),
    ("srnm", re.compile(r"SRNM:\[[A-Z0-9]+\]"), "SRNM:[<serial>]"),
    # IMEI / MEID / phone numbers
    ("imei", re.compile(r"(?i)(imei2?|meid)['\"]?\s*[:=]\s*['\"]?\d{14,16}"), r"\1: <imei>"),
    ("phone", re.compile(r"\+\d{1,3}[\s-]?\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4}\b"), "<phone>"),
    # Nonces, tickets, keys, tokens, binary blobs
    ("bytes", re.compile(r"b'(?:[^'\\]|\\.){16,}'"), "b'<bytes>'"),
    ("hexblob", re.compile(r"\b[0-9a-f]{32,}\b", re.I), "<hex>"),
    ("bearer", re.compile(r"(?i)\b(bearer|basic)\s+(?!<)(?=[A-Za-z0-9._~+/=-]*[\d=_.~+/-])[A-Za-z0-9._~+/=-]{6,}"),
     r"\1 <secret>"),
    ("bearer_long", re.compile(r"(?i)\b(bearer)\s+(?!<)[A-Za-z]{16,}"), r"\1 <secret>"),
    # Any value after a secret-looking key: with a digit and 8+ chars, or 12+ chars of any kind.
    ("token", re.compile(r"(?i)\b(token|access_token|authorization|cookie|password|passwd|secret|api[_-]?key|"
                         r"x-apple-[a-z-]+)(['\"]?\s*[:=]\s*['\"]?)(?!<)(?=" + _V + r"*\d" + _V + r"*|" + _V
                         + r"{12,})" + _V + r"{8,}"), r"\1\2<secret>"),
    ("fcs_key", re.compile(r"(fcs-keys/)(?!<)[A-Za-z0-9/_+=.-]{8,}"), r"\1<key-id>"),
    # E-mail addresses
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "<email>"),
    # Windows user profile paths
    ("userpath", re.compile(r"(?i)([A-Z]:[\\/]+Users[\\/]+)(?!<)[^\\/\s'\"]+"), r"\1<user>"),
    # Device names: "Device Name: X", "DeviceName": "Alex's iPhone", device_name='...'  (privacy-scan: allow)
    ("devname", re.compile(r"(?i)(device[ _]?name['\"]?\s*[:=]\s*)(\"[^\"\n]*\"|'[^'\n]*(?:'[a-z][^'\n]*)*'|(?![\"'<])[^\n,}]+)"),
     r"\1<device-name>"),
]

# Keys whose values are always replaced, whatever they contain (compared without case, _ and -).
SENSITIVE_KEYS = {
    "ecid", "apecid", "uniquechipid", "udid", "uniquedeviceid", "serial", "serialnumber", "srnm",
    "imei", "imei2", "meid", "phonenumber", "devicename", "name_of_device", "instanceid", "instance",
    "token", "accesstoken", "authorization", "cookie", "password", "secret", "apikey", "apnonce", "sepnonce",
    "nonce", "email", "username", "user", "computername", "hostname", "wifiaddress", "bluetoothaddress",
    "ethernetaddress", "macaddress",
}
_NOT_NAMES = {"root", "admin", "administrator", "user", "users", "guest", "test", "runner", "ubuntu", "build",
              "default", "public", "system", "localhost", "desktop", "laptop", "windows", "home", "owner", "pc"}


def _key(k: str) -> str:
    return re.sub(r"[_\-\s]", "", k).lower()


def _local_names() -> list[str]:
    """Local user and computer names worth redacting. Common words (root, admin, test...) are skipped."""
    names = set()
    candidates = [os.environ.get("USERNAME"), os.environ.get("USER"), os.environ.get("COMPUTERNAME")]
    try:
        candidates.append(getpass.getuser())
    except Exception:
        pass
    for c in candidates:
        if c and len(c) >= 4 and c.lower() not in _NOT_NAMES and not c.isdigit():
            names.add(c)
    return sorted(names, key=len, reverse=True)


def sanitize(text: str, extra_terms: list[str] | None = None) -> str:
    """Return ``text`` with identifiers replaced by placeholders."""
    for _, pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    for term in [*(extra_terms or []), *_local_names()]:
        if term:
            text = re.sub(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", "<name>", text, flags=re.I)
    return text


def sanitize_obj(obj: Any, extra_terms: list[str] | None = None) -> Any:
    """Recursively sanitize structured data before it is serialized."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(k, str) and _key(k) in SENSITIVE_KEYS and v not in (None, "", [], {}):
                out[k] = REDACTED
            else:
                out[k] = sanitize_obj(v, extra_terms)
        return out
    if isinstance(obj, (list, tuple, set)):
        return [sanitize_obj(v, extra_terms) for v in obj]
    if isinstance(obj, str):
        return sanitize(obj, extra_terms)
    if isinstance(obj, bytes):
        return "b'<bytes>'"
    if obj is None or isinstance(obj, (bool, int, float)):
        return obj
    return sanitize(str(obj), extra_terms)


def find_identifiers(text: str) -> list[tuple[str, str]]:
    """Report (rule, match) pairs that :func:`sanitize` would replace. Used by the privacy scanner."""
    hits = []
    for name, pattern, _ in _RULES:
        for m in pattern.finditer(text):
            if "<" not in m.group(0):
                hits.append((name, m.group(0)))
    return hits
