"""Builds an anonymized status/diagnostic report (Markdown or JSON).

Every report passes through :func:`sanitize` and is checked again with :func:`find_identifiers`
before it is returned. Only model-level information is included (for example ``iPhone14,7`` and the
iOS version), never serial numbers, UDIDs, ECIDs, device names, user names or backup contents.
"""
from __future__ import annotations

import json
import platform
import time
from dataclasses import dataclass, field

from ios_update_helper import PYMOBILEDEVICE3_TESTED, __version__
from ios_update_helper.reporting.sanitize import find_identifiers, sanitize, sanitize_obj


@dataclass
class ReportData:
    device: dict | None = None
    usb: list[dict] = field(default_factory=list)
    backups: list[dict] = field(default_factory=list)
    firmware: list[dict] = field(default_factory=list)
    network: list[dict] = field(default_factory=list)
    proxy: dict | None = None
    attempts: list[dict] = field(default_factory=list)
    progress: dict | None = None
    drivers: dict | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "tool": {"name": "ios-update-helper", "version": __version__,
                     "pymobiledevice3_tested": PYMOBILEDEVICE3_TESTED},
            "host": {"os": f"{platform.system()} {platform.release()}", "python": platform.python_version()},
            "generated": time.strftime("%Y-%m-%d %H:%M"),
            **{k: v for k, v in self.__dict__.items()},
        }


def attempt_to_dict(a) -> dict:
    return {
        "started": a.started, "status": a.finished_status, "fingerprint": a.fingerprint,
        "last_checkpoint": a.last_checkpoint, "error": a.error_description, "versions": a.app_versions,
        "findings": [{"cause": f.cause.value, "confidence": f.confidence, "explanation": f.explanation,
                      "evidence": f.evidence, "consequence": f.is_consequence} for f in a.findings],
    }


def _gib(n) -> str:
    return f"{n / 1024**3:.1f} GiB" if isinstance(n, (int, float)) else "?"


def to_markdown(data: ReportData) -> str:
    data = ReportData(**sanitize_obj({k: v for k, v in data.__dict__.items()}))
    d = data.to_dict()
    out = ["# iOS Update Helper report", "",
           f"Generated {d['generated']} by ios-update-helper {d['tool']['version']} on {d['host']['os']}.", ""]
    out += ["## Device", ""]
    if data.device:
        dev = data.device
        out.append(f"- Model: {dev.get('product_type')} ({dev.get('device_class')})")
        out.append(f"- iOS: {dev.get('product_version')} ({dev.get('build_version')})")
        if dev.get("total_capacity_bytes"):
            out.append(f"- Free space: {_gib(dev.get('free_bytes'))} of {_gib(dev.get('total_capacity_bytes'))}")
    else:
        out.append("- No trusted device reachable in normal mode.")
    if data.usb:
        out += ["", "| USB mode | PID | Driver | Status |", "|---|---|---|---|"]
        out += [f"| {u['mode']} | {u['pid']} | {u.get('service') or '-'} | {u.get('status') or '-'} |" for u in data.usb]
    out += ["", "## Backups", ""]
    out += [f"- {b.get('product_type')} iOS {b.get('product_version')}, {b.get('last_backup')}, "
            f"{'complete' if b.get('complete') else 'NOT complete'}, "
            f"{'encrypted' if b.get('encrypted') else 'not encrypted'}" for b in data.backups] or ["- None found."]
    out += ["", "## Firmware files", ""]
    out += [f"- {f['file']}: iOS {f.get('product_version')} ({f.get('build_version')}), "
            f"{len(f.get('supported_product_types') or [])} models, update identity: {f.get('has_update_identity')}"
            for f in data.firmware] or ["- None found."]
    if data.network:
        out += ["", "## Network", "", "| Host | Result | TLS | TCP ms | TLS ms |", "|---|---|---|---|---|"]
        out += [f"| {n['host']} | {'ok' if not n.get('error') else n['error']} | {n.get('tls_version') or '-'} | "
                f"{n.get('tcp_ms') or '-'} | {n.get('tls_ms') or '-'} |" for n in data.network]
        if data.proxy and data.proxy.get("enabled"):
            out.append("\nA system proxy is enabled.")
    if data.attempts:
        out += ["", "## Apple Devices restore attempts", ""]
        for i, a in enumerate(data.attempts, 1):
            status = "success" if a["status"] == 0 else f"status {a['status']}"
            out.append(f"### Attempt {i}: {status}" + (f", fingerprint {a['fingerprint']}" if a["fingerprint"] else ""))
            if a["last_checkpoint"]:
                out.append(f"- Last checkpoint: {a['last_checkpoint']}")
            if a["error"]:
                out.append(f"- Error: {a['error']}")
            for f in a["findings"]:
                tag = " (consequence)" if f["consequence"] else ""
                out.append(f"- **{f['cause']}**{tag}, {f['confidence']}: {f['explanation']}")
                out += [f"  - `{e}`" for e in f["evidence"]]
            out.append("")
    if data.progress:
        out += ["", "## Last update run", "", "```json", json.dumps(data.progress, indent=2), "```"]
    if data.drivers:
        out += ["", "## Windows drivers", "", "```json", json.dumps(data.drivers, indent=2), "```"]
    if data.notes:
        out += ["", "## Notes", ""] + [f"- {n}" for n in data.notes]
    return finalize("\n".join(out) + "\n")


def to_json(data: ReportData) -> str:
    text = json.dumps(sanitize_obj(json.loads(json.dumps(data.to_dict(), default=str))), indent=2, ensure_ascii=False)
    if find_identifiers(text):
        raise RuntimeError("Report still contains identifiers after structured redaction.")
    return text


def finalize(text: str) -> str:
    """Last line of defence for Markdown built from already-redacted data."""
    clean = sanitize(text) if find_identifiers(text) else text
    leftovers = find_identifiers(clean)
    if leftovers:  # should never happen: sanitize uses the same rules
        raise RuntimeError(f"Report still contains identifiers: {[r for r, _ in leftovers]}")
    return clean
