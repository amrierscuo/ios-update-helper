// iOS Update Helper dashboard. Plain TypeScript, no framework, no external requests.
// SPDX-License-Identifier: GPL-3.0-or-later

type Level = "info" | "warning" | "error";

interface UpdateEvent {
  kind: string;
  message: string;
  phase: string | null;
  percent: number | null;
  level: Level;
  timestamp: number;
  source_time: string | null;
  data: Record<string, unknown>;
}

interface PhaseInfo { id: string; label: string; }

interface Finding {
  cause: string;
  confidence: string;
  explanation: string;
  evidence: string[];
  consequence: boolean;
}

interface Attempt {
  started: string | null;
  status: number | null;
  fingerprint: string | null;
  last_checkpoint: string | null;
  error: string | null;
  findings: Finding[];
}

interface HostCheck { host: string; purpose: string; error: string | null; tls_version: string | null; tcp_ms: number | null; tls_ms: number | null; }

interface Overview {
  device: Record<string, string | number | null> | null;
  usb: { mode: string; pid: string; service: string | null; status: string | null; name: string | null }[];
  backups: { product_type: string; product_version: string; last_backup: string; complete: boolean; encrypted: boolean }[];
  firmware: { file: string; product_version: string; build_version: string; has_update_identity: boolean; matches_device?: boolean; error: string | null }[];
  network: HostCheck[];
  drivers: { admin: boolean; winusb_packages: { published_name: string }[]; usb_selective_suspend: { ac: number | null; dc: number | null } } | null;
  notes: string[];
}

interface Plan { code: string; title: string; details: string; reversible: boolean; }

const token = new URLSearchParams(location.hash.slice(1)).get("token") ?? "";
history.replaceState(null, "", location.pathname); // keep the token out of the visible URL

const $ = <T extends HTMLElement>(sel: string): T => {
  const el = document.querySelector<T>(sel);
  if (!el) throw new Error(`missing element ${sel}`);
  return el;
};

function h(tag: string, attrs: Record<string, string> = {}, ...children: (Node | string | null)[]): HTMLElement {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  for (const c of children) if (c !== null) el.append(c);
  return el;
}

async function api<T>(path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { headers: { "X-IUH-Token": token } };
  if (body !== undefined) {
    init.method = "POST";
    init.headers = { "X-IUH-Token": token, "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  const res = await fetch(path, init);
  const data = await res.json();
  if (!res.ok) throw new Error((data as { error?: string }).error ?? res.statusText);
  return data as T;
}

// ------------------------------------------------------------------ navigation

function show(screen: string): void {
  document.querySelectorAll<HTMLElement>("main > section").forEach((s) => { s.hidden = s.id !== screen; });
  document.querySelectorAll<HTMLButtonElement>("nav button").forEach((b) => {
    b.setAttribute("aria-current", b.dataset.screen === screen ? "page" : "false");
  });
}

// ------------------------------------------------------------------ overview

function gib(n: unknown): string {
  return typeof n === "number" ? `${(n / 1024 ** 3).toFixed(1)} GiB` : "?";
}

function badge(ok: boolean | null, yes: string, no: string): HTMLElement {
  return h("span", { class: `badge ${ok === null ? "neutral" : ok ? "ok" : "bad"}` }, ok ? yes : no);
}

async function loadOverview(network: boolean): Promise<void> {
  const box = $("#overview-body");
  box.replaceChildren(h("p", { class: "muted" }, network ? "Checking Apple services…" : "Reading device and files…"));
  try {
    const o = await api<Overview>(`/api/overview?network=${network ? 1 : 0}`);
    const cards: HTMLElement[] = [];

    const dev = o.device;
    cards.push(h("article", { class: "card" }, h("h3", {}, "Device"),
      dev ? h("dl", {},
        h("dt", {}, "Model"), h("dd", {}, String(dev.product_type)),
        h("dt", {}, "iOS"), h("dd", {}, `${dev.product_version} (${dev.build_version})`),
        h("dt", {}, "Free space"), h("dd", {}, `${gib(dev.free_bytes)} of ${gib(dev.total_capacity_bytes)}`))
        : h("p", {}, o.usb.length ? `Connected in ${o.usb[0].mode} mode.` : "No device. Connect it, unlock it and tap Trust.")));

    cards.push(h("article", { class: "card" }, h("h3", {}, "USB"),
      o.usb.length ? h("ul", {}, ...o.usb.map((u) => h("li", {}, `${u.mode} (PID ${u.pid}) — driver ${u.service ?? "none"}`)))
        : h("p", { class: "muted" }, "No Apple USB device present.")));

    cards.push(h("article", { class: "card" }, h("h3", {}, "Backups"),
      o.backups.length ? h("ul", {}, ...o.backups.map((b) => h("li", {},
        `${b.product_type} iOS ${b.product_version}, ${b.last_backup?.slice(0, 16) ?? "?"} `,
        badge(b.complete, "complete", "incomplete"), " ", badge(b.encrypted, "encrypted", "not encrypted"))))
        : h("p", {}, badge(false, "", "none found"), " Make a full backup before updating.")));

    cards.push(h("article", { class: "card" }, h("h3", {}, "Firmware"),
      o.firmware.length ? h("ul", {}, ...o.firmware.map((f) => h("li", {}, `${f.file}: iOS ${f.product_version} `,
        f.matches_device === undefined ? null : badge(f.matches_device, "matches device", "other model"), " ",
        badge(f.has_update_identity, "update", "erase only"))))
        : h("p", { class: "muted" }, "No .ipsw files in Downloads or the iTunes/Apple Devices folders.")));

    if (o.network.length) {
      cards.push(h("article", { class: "card wide" }, h("h3", {}, "Apple services"),
        h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Host"), h("th", {}, "Result"), h("th", {}, "TLS"), h("th", {}, "Handshake"))),
          h("tbody", {}, ...o.network.map((n) => h("tr", {}, h("td", {}, n.host), h("td", {}, badge(!n.error, "reachable", n.error ?? "")),
            h("td", {}, n.tls_version ?? "–"), h("td", {}, n.tls_ms !== null ? `${n.tls_ms} ms` : "–")))))));
    }

    if (o.drivers) {
      const d = o.drivers;
      cards.push(h("article", { class: "card" }, h("h3", {}, "Windows drivers"),
        h("p", {}, `WinUSB packages for Recovery Mode: ${d.winusb_packages.length ? d.winusb_packages.map((p) => p.published_name).join(", ") : "none"}`),
        h("p", {}, `USB selective suspend: AC ${d.usb_selective_suspend.ac ?? "?"}, DC ${d.usb_selective_suspend.dc ?? "?"}`)));
    }
    for (const n of o.notes) cards.push(h("article", { class: "card note" }, n));
    box.replaceChildren(...cards);
  } catch (e) {
    box.replaceChildren(h("p", { class: "error" }, String(e)));
  }
}

// ------------------------------------------------------------------ diagnostics

async function loadDiagnostics(): Promise<void> {
  const box = $("#diagnose-body");
  box.replaceChildren(h("p", { class: "muted" }, "Reading Apple Devices logs…"));
  try {
    const { attempts } = await api<{ attempts: Attempt[] }>("/api/diagnose");
    if (!attempts.length) {
      box.replaceChildren(h("p", {}, "No Apple Devices or iTunes updater logs found on this computer."));
      return;
    }
    box.replaceChildren(...attempts.reverse().map((a) => h("article", { class: "card wide" },
      h("h3", {}, a.status === 0 ? "Successful update" : `Failed: status ${a.status ?? "?"}`, a.fingerprint ? ` · fingerprint ${a.fingerprint}` : ""),
      a.last_checkpoint ? h("p", { class: "muted" }, `Last checkpoint ${a.last_checkpoint}`) : null,
      ...a.findings.map((f) => h("div", { class: `finding ${f.consequence ? "consequence" : "primary"}` },
        h("strong", {}, f.cause.replace(/_/g, " ")), ` — ${f.confidence}${f.consequence ? " (consequence)" : ""}`,
        h("p", {}, f.explanation),
        f.evidence.length ? h("pre", {}, f.evidence.join("\n")) : null)))));
  } catch (e) {
    box.replaceChildren(h("p", { class: "error" }, String(e)));
  }
}

// ------------------------------------------------------------------ live update monitor

let phases: PhaseInfo[] = [];
const seen = new Set<string>();
let current: string | null = null;

// Only phases that were actually observed in the log are marked. A phase that was never seen stays
// unmarked even if a later phase appeared: not observed is not the same as completed.
function renderTimeline(): void {
  $("#timeline").replaceChildren(...phases.map((p) => h("li", {
    class: p.id === current ? "active" : seen.has(p.id) ? "seen" : "",
    title: p.id === current ? "current phase" : seen.has(p.id) ? "observed in the log" : "not observed",
  }, p.label)));
}

const WKMS_TEXT: Record<string, string> = {
  requested: "requested by the device",
  http_completed: "downloaded by the computer (HTTP 200), not yet delivered",
  delivered: "delivered to the device",
  "delivered (inferred)": "assumed delivered (the restore finished with status 0)",
  failed: "FAILED: the computer could not fetch or deliver it",
};

function showWkms(state: unknown): void {
  if (typeof state !== "string") return;
  const el = $("#wkms");
  el.hidden = false;
  el.textContent = `Activation asset (WKMS): ${WKMS_TEXT[state] ?? state}`;
  el.className = state === "failed" ? "error" : "muted";
}

function onEvent(e: UpdateEvent): void {
  if (e.phase) {
    seen.add(e.phase);
    current = e.phase;
    renderTimeline();
  }
  if (e.data && "wkms" in e.data) showWkms(e.data.wkms);
  const bar = $<HTMLProgressElement>("#progress");
  if (e.percent !== null) {
    bar.value = e.percent;
    bar.hidden = false;
    $("#progress-label").textContent = `${e.percent.toFixed(0)}% (reported by the device)`;
  }
  const time = e.source_time ?? new Date(e.timestamp * 1000).toLocaleTimeString();
  const log = $("#events");
  log.append(h("li", { class: e.level }, h("time", {}, time), " ", e.message));
  log.scrollTop = log.scrollHeight;
  if (e.kind === "exit" || e.kind === "stall" || e.level === "error") {
    $("#status").textContent = e.message;
    $("#status").className = `status ${e.level}`;
  }
}

function connectEvents(): void {
  const src = new EventSource(`/api/events?token=${encodeURIComponent(token)}`); // privacy-scan: allow (code, not a token)
  src.onmessage = (m) => onEvent(JSON.parse(m.data) as UpdateEvent);
  src.onerror = () => { $("#conn").textContent = "Disconnected from the helper. Is it still running?"; };
  src.onopen = () => { $("#conn").textContent = ""; };
}

// ------------------------------------------------------------------ confirmations

function confirmDialog(plan: Plan): Promise<boolean> {
  const dlg = $<HTMLDialogElement>("#confirm");
  $("#confirm-title").textContent = plan.title;
  $("#confirm-details").textContent = plan.details;
  $("#confirm-undo").textContent = plan.reversible ? "This can be undone." : "This cannot be undone.";
  const check = $<HTMLInputElement>("#confirm-check");
  const ok = $<HTMLButtonElement>("#confirm-ok");
  check.checked = false;
  ok.disabled = true;
  check.onchange = () => { ok.disabled = !check.checked; };
  dlg.showModal();
  return new Promise((resolve) => {
    dlg.onclose = () => resolve(dlg.returnValue === "ok");
  });
}

async function runAction(body: Record<string, unknown>, out: HTMLElement): Promise<void> {
  out.textContent = "";
  try {
    const plan = await api<Plan>("/api/plan", body);
    if (!(await confirmDialog(plan))) {
      out.textContent = "Cancelled. Nothing was changed.";
      return;
    }
    const res = await api<Record<string, unknown>>("/api/confirm", { code: plan.code });
    out.textContent = JSON.stringify(res);
  } catch (e) {
    out.textContent = String(e);
    out.className = "error";
  }
}

// ------------------------------------------------------------------ report

async function loadReport(): Promise<void> {
  const pre = $("#report-body");
  pre.textContent = "Building report…";
  try {
    pre.textContent = (await api<{ markdown: string }>("/api/report")).markdown;
  } catch (e) {
    pre.textContent = String(e);
  }
}

// ------------------------------------------------------------------ update lock state

async function pollState(): Promise<void> {
  try {
    const st = await api<{ update_running: boolean }>("/api/state");
    const running = st.update_running;
    $("#busy").hidden = !running;
    for (const id of ["#start-update", "#drivers-prepare", "#drivers-rollback"]) {
      $<HTMLButtonElement>(id).disabled = running;
    }
  } catch {
    // connection problems are shown by the event stream
  }
}

// ------------------------------------------------------------------ wiring

function init(): void {
  if (!token) {
    document.body.replaceChildren(h("p", { class: "error" }, "Open the dashboard with the link printed by 'ios-update-helper dashboard'."));
    return;
  }
  document.querySelectorAll<HTMLButtonElement>("nav button").forEach((b) => {
    b.onclick = () => {
      const s = b.dataset.screen ?? "overview";
      show(s);
      if (s === "diagnose") void loadDiagnostics();
      if (s === "report") void loadReport();
    };
  });
  $("#refresh").onclick = () => void loadOverview(false);
  $("#check-network").onclick = () => void loadOverview(true);
  $("#start-update").onclick = () => void runAction({
    action: "update",
    ipsw: $<HTMLInputElement>("#ipsw").value.trim(),
    backup_confirmed: $<HTMLInputElement>("#backup-ok").checked,
  }, $("#update-result"));
  $("#start-monitor").onclick = async () => {
    try {
      await api("/api/monitor", { log: $<HTMLInputElement>("#monitor-log").value.trim() });
    } catch (e) {
      $("#update-result").textContent = String(e);
    }
  };
  $("#drivers-prepare").onclick = () => void runAction({ action: "drivers_prepare" }, $("#drivers-result"));
  $("#drivers-rollback").onclick = () => void runAction({ action: "drivers_rollback" }, $("#drivers-result"));
  $("#drivers-stop").onclick = async () => {
    await api("/api/drivers/stop", {});
    $("#drivers-result").textContent = "Stop requested.";
  };
  $("#copy-report").onclick = () => void navigator.clipboard.writeText($("#report-body").textContent ?? "");

  void api<PhaseInfo[]>("/api/phases").then((p) => { phases = p; renderTimeline(); });
  connectEvents();
  void pollState();
  window.setInterval(() => void pollState(), 5000);
  show("overview");
  void loadOverview(false);
}

init();
