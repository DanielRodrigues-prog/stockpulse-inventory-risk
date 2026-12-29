"""Local-only synthetic scenario studio; no account, upload, or cloud service."""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import hmac
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import stat
from pathlib import Path
import secrets
import tempfile
import threading
from typing import Callable
from urllib.parse import urlsplit

from .config import Config

# The studio uses stricter interactive bounds than the command-line research API.
BOUNDS = {
    "seed": (0, 2**31 - 1),
    "skus": (1, 60),
    "sites": (1, 3),
    "days": (36, 365),
    "training_days": (28, 357),
    "replications": (2, 8),
}
WORK_LIMIT = 60 * 3 * 365 * 8
MAX_BODY = 2048
MAX_HTTP_WORKERS = 16
MAX_DASHBOARD_BYTES = 8 * 1024 * 1024
MAX_EVIDENCE_BYTES = 2 * 1024 * 1024
EXPECTED_QUALITY_CHECKS = frozenset({
    "row_reconciliation", "grain_completeness", "lead_grain_completeness",
    "day_bounds", "lead_bounds", "lead_reference_integrity",
    "opening_lot_integrity", "valid_product_master",
})
PRESETS = {
    "smoke": dict(seed=2027, skus=6, sites=2, days=63, training_days=28, replications=2),
    "planning": dict(seed=2027, skus=24, sites=2, days=140, training_days=56, replications=4),
    "full": dict(seed=2027, skus=60, sites=3, days=365, training_days=84, replications=8),
}


def validate_params(values: object) -> Config:
    """Validate the exact form schema before creating any output directory."""
    if not isinstance(values, dict) or set(values) != set(BOUNDS):
        raise ValueError("Supply exactly seed, skus, sites, days, training_days and replications.")
    for key, (minimum, maximum) in BOUNDS.items():
        value = values[key]
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError(f"{key} must be a whole number between {minimum} and {maximum}.")
    if values["days"] - values["training_days"] < 8:
        raise ValueError("Leave at least 8 holdout days after calibration for the seven-day risk label.")
    if values["skus"] * values["sites"] * values["days"] * values["replications"] > WORK_LIMIT:
        raise ValueError("Workload exceeds the local studio cap.")
    return Config(**values)


def _safe_read(path: Path, max_bytes: int) -> bytes:
    """Read only a bounded regular file; a replaced FIFO/symlink cannot block or release."""
    if path.is_symlink():
        raise ValueError("Artifact link refused.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        meta = os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or meta.st_size > max_bytes:
            raise ValueError("Artifact is not a bounded regular file.")
        with os.fdopen(fd,"rb",closefd=False) as handle:
            data = handle.read(max_bytes+1)
        if len(data)>max_bytes:
            raise ValueError("Artifact exceeded size limit.")
        return data
    finally:
        os.close(fd)


def _exact_json(body: bytes):
    """Reject ambiguous object keys rather than silently taking the last value."""
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:
                raise ValueError("Duplicate JSON field.")
            result[k]=v
        return result
    def nonfinite(_):
        raise ValueError("Non-finite JSON number.")
    return json.loads(body,object_pairs_hook=pairs,parse_constant=nonfinite)


def _pipeline(config: Config, out: Path, *, progress: Callable):
    # Lazy import keeps invalid config and the initial studio page lightweight.
    from .__main__ import run
    return run(config, out, progress=progress)


class Studio:
    """One active job, private run IDs, and no user-supplied filesystem paths."""

    def __init__(self, root: Path, runner: Callable = _pipeline):
        root = Path(root).expanduser()
        if root.is_symlink() or (root.exists() and not root.is_dir()):
            raise ValueError("Output root must be a real directory, not a file or symlink.")
        # Resolve once at launch, independent of user input; no folder is created yet.
        self.root = root.resolve()
        self.runner = runner
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()
        self.thread = None
        self.runs = {}
        self.latest = None
        self.last_good = None

    def start(self, values: object) -> str:
        config = validate_params(values)
        with self.lock:
            if self.latest and self.runs[self.latest]["state"] == "running":
                raise RuntimeError("A scenario is already running. Please wait.")
            # No supplied output path, no existing folder reuse. mkdtemp performs exclusive creation.
            if self.root.is_symlink() or (self.root.exists() and not self.root.is_dir()):
                raise ValueError("Output root must be a real directory, not a file or symlink.")
            self.root.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            out = Path(tempfile.mkdtemp(prefix=f"scenario-{stamp}-", dir=self.root))
            run_id = secrets.token_hex(16)
            self.runs[run_id] = {
                "id": run_id,
                "folder": out.name,
                "config": asdict(config),
                "state": "running",
                "stage": "Starting local worker",
                "completed": 0,
                "total": config.replications,
                "message": "",
            }
            self.latest = run_id
            self.thread = threading.Thread(target=self._execute, args=(run_id, config, out), daemon=False)
            try:
                self.thread.start()
            except RuntimeError:
                self.runs[run_id].update(
                    state="failed", stage="Worker could not start",
                    message="Local worker unavailable; no dashboard released.")
                self.thread=None
                raise OSError("Local worker could not start.") from None
            return run_id

    def _execute(self, run_id: str, config: Config, out: Path) -> None:
        def progress(stage, completed, total):
            with self.lock:
                self.runs[run_id].update(stage=str(stage), completed=completed, total=total)
        try:
            summary = self.runner(config, out, progress=progress)
            data_quality = summary.get("data_quality", {})
            quality = data_quality.get("checks", {})
            counts = [data_quality.get(k) for k in ("raw_rows","accepted_rows","rejected_rows")]
            expected_rows = config.skus * config.sites * config.days
            counts_good = (all(type(n) is int and n >= 0 for n in counts)
                           and counts[0] == counts[1] + counts[2]
                           and counts[1] == expected_rows)
            reported=summary.get("config")
            expected=asdict(config)
            config_good=(isinstance(reported,dict) and set(reported)==set(expected)
                         and all(type(reported[k]) is type(expected[k]) and reported[k]==expected[k]
                                 for k in expected))
            good = (isinstance(quality,dict) and set(quality)==EXPECTED_QUALITY_CHECKS
                    and all(v is True for v in quality.values()) and counts_good and config_good)
            violations = summary.get("mass_balance_violations")
            if not good or type(violations) is not int or violations != 0:
                raise RuntimeError("Release evidence, config or quality checks did not pass; dashboard unavailable.")
            # Check on-disk artifacts before allowing dashboard access.
            dashboard = out / "dashboard.html"
            receipt = out / "summary.json"
            if out.is_symlink() or out.resolve().parent != self.root:
                raise RuntimeError("Completed output path is unsafe.")
            summary_bytes = _safe_read(receipt, MAX_EVIDENCE_BYTES)
            if _exact_json(summary_bytes) != summary:
                raise RuntimeError("Saved evidence does not match checked run.")
            dashboard_sha = hashlib.sha256(_safe_read(dashboard, MAX_DASHBOARD_BYTES)).hexdigest()
            summary_sha = hashlib.sha256(summary_bytes).hexdigest()
            evidence = {
                "mode": "local_synthetic",
                "checks_passed": True,
                "mass_balance_violations": 0,
                "config": asdict(config),
                "dashboard_sha256": dashboard_sha,
                "summary_sha256": summary_sha,
            }
            release = json.dumps(evidence, indent=2).encode("utf-8")
            with (out / "studio_receipt.json").open("xb") as handle:
                handle.write(release)
            receipt_sha=hashlib.sha256(release).hexdigest()
            with self.lock:
                self.runs[run_id].update(
                    state="succeeded", stage="Verified local scenario complete",
                    completed=config.replications,
                    message="Data quality and mass balance passed; synthetic dashboard available.",
                    dashboard_sha256=dashboard_sha,
                    summary_sha256=summary_sha,
                    receipt_sha256=receipt_sha,
                )
                self.last_good = run_id
        except Exception as exc:
            # A failed/interrupted run never replaces or hides the previous good run.
            # Deliberately do not return arbitrary exception text in the browser.
            print(f"Scenario failed ({type(exc).__name__}): {exc}", flush=True)
            with self.lock:
                self.runs[run_id].update(
                    state="failed", stage="Run failed",
                    message="Scenario checks or execution failed. See the terminal for details; no dashboard released.",
                )

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "latest": deepcopy(self.runs.get(self.latest)),
                "last_good": deepcopy(self.runs.get(self.last_good)),
                "output_root": str(self.root),
            }

    def dashboard(self, run_id: str) -> bytes | None:
        with self.lock:
            info = self.runs.get(run_id)
            if not info or info["state"] != "succeeded":
                return None
            path = self.root / info["folder"] / "dashboard.html"
            expected_digest = info["dashboard_sha256"]
            summary_digest = info["summary_sha256"]
            receipt_digest = info["receipt_sha256"]
        # Reject symlinked/replaced or non-regular artifacts, including tampered proof.
        try:
            if path.parent.is_symlink() or path.resolve().parent != self.root / info["folder"]:
                return None
            summary = _safe_read(path.parent/"summary.json", MAX_EVIDENCE_BYTES)
            receipt = _safe_read(path.parent/"studio_receipt.json", MAX_EVIDENCE_BYTES)
            if hashlib.sha256(summary).hexdigest() != summary_digest or hashlib.sha256(receipt).hexdigest() != receipt_digest:
                return None
            data = _safe_read(path, MAX_DASHBOARD_BYTES)
            return data if hashlib.sha256(data).hexdigest() == expected_digest else None
        except (OSError, ValueError, RuntimeError):
            return None

    def wait(self, timeout: float | None = None):
        thread = self.thread
        if thread:
            thread.join(timeout)


def _page(token: str) -> bytes:
    return PAGE.replace("__TOKEN__", token).replace(
        "__PRESETS__", json.dumps(PRESETS, separators=(",", ":"))
    ).replace("__BOUNDS__", json.dumps(BOUNDS, separators=(",", ":"))).encode("utf-8")


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler):
        self.worker_slots = threading.BoundedSemaphore(MAX_HTTP_WORKERS)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self.worker_slots.acquire(blocking=False):
            # Bound worker threads even if local clients leave requests hanging.
            try:
                request.settimeout(0.5)
                request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,client_address)
        except BaseException:
            self.worker_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request,client_address)
        finally:
            self.worker_slots.release()


def make_server(studio: Studio, port: int = 8765) -> ThreadingHTTPServer:
    """Bind strictly to IPv4 loopback, even when a caller chooses a port."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, _format, *args):
            # No HTTP request logs/headers; terminal only displays verified local run progress.
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def _host(self):
            return self.headers.get_all("Host",[]) == [f"127.0.0.1:{self.server.server_address[1]}"]

        def _reply(self, status, body: bytes, kind):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status, value):
            self._reply(status, json.dumps(value, allow_nan=False).encode(), "application/json; charset=utf-8")

        def _trusted(self):
            # Do not enable CORS. Browser writes need both same origin and a
            # random session CSRF header; rejects cross-site and DNS rebinding.
            origin = f"http://127.0.0.1:{self.server.server_address[1]}"
            supplied = self.headers.get_all("X-Studio-Token",[])
            return self._host() and self.headers.get_all("Origin",[]) == [origin] and len(supplied)==1 and hmac.compare_digest(
                supplied[0].encode("utf-8"), studio.token.encode("utf-8")
            )

        def do_GET(self):
            if not self._host():
                return self._json(403, {"error": "Invalid local Host."})
            try:
                path = urlsplit(self.path).path
            except ValueError:
                return self._json(400, {"error": "Invalid request path."})
            if path == "/":
                return self._reply(200, _page(studio.token), "text/html; charset=utf-8")
            if path == "/api/state":
                return self._json(200, studio.snapshot())
            if path.startswith("/dashboard/"):
                run_id = path.removeprefix("/dashboard/")
                result = studio.dashboard(run_id)
                if result is not None:
                    return self._reply(200, result, "text/html; charset=utf-8")
            return self._json(404, {"error": "Route or verified result not found."})

        def do_POST(self):
            if not self._trusted():
                return self._json(403, {"error": "Invalid local origin or session token."})
            if self.path != "/api/run":
                return self._json(404, {"error": "Unknown route."})
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                return self._json(415, {"error": "Expected JSON scenario parameters."})
            if self.headers.get_all("Transfer-Encoding",[]):
                return self._json(400, {"error": "Transfer encoding not supported."})
            lengths=self.headers.get_all("Content-Length",[])
            if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit():
                return self._json(400, {"error":"Exactly one decimal Content-Length required."})
            try:
                length = int(lengths[0])
                if not 0 < length <= MAX_BODY:
                    return self._json(413, {"error": "Request must be a small parameter object."})
                body=self.rfile.read(length)
                if len(body)!=length:
                    return self._json(400, {"error":"Incomplete request body."})
                values = _exact_json(body)
                run_id = studio.start(values)
            except (ValueError, RecursionError) as exc:
                return self._json(400, {"error": "Invalid JSON or scenario parameters." if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError, RecursionError)) else str(exc)})
            except RuntimeError as exc:
                return self._json(409, {"error": str(exc)})
            except OSError:
                return self._json(500, {"error": "Unable to create a fresh local output directory."})
            return self._json(202, {"id": run_id})

    return _Server(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description="StockPulse local-only scenario studio.")
    parser.add_argument("--port", type=int, default=8765, help="Loopback port (0 chooses a free port).")
    parser.add_argument("--output-root", type=Path, default=Path("outputs/studio"))
    args = parser.parse_args()
    studio = Studio(args.output_root)
    with make_server(studio, args.port) as server:
        print(f"StockPulse Studio: http://127.0.0.1:{server.server_address[1]}/", flush=True)
        print(f"Synthetic results: {studio.root} (new folder per run; no overwrites)", flush=True)
        print("Press Ctrl+C to stop; an active scenario is allowed to finish safely.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping local studio.", flush=True)
    studio.wait()


PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>StockPulse Studio | Local Scenario Lab</title>
<style>
:root{color-scheme:dark;--bg:#081522;--panel:#11273b;--border:#28445a;--text:#f2f8fd;--muted:#b0c2d2;--accent:#45e4b8}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,sans-serif;color:var(--text);background:var(--bg)}
main{max-width:1050px;margin:auto;padding:30px 20px}header{border-bottom:1px solid var(--border);padding-bottom:20px}
h1{font-size:clamp(1.6rem,5vw,2.5rem);margin:0}h2{margin-top:0;font-size:1.2rem}.kicker{color:var(--accent);font-size:.8rem;font-weight:800;letter-spacing:.14em}
p{color:var(--muted);overflow-wrap:anywhere}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:24px 0}
section{background:var(--panel);border:1px solid var(--border);border-radius:14px;padding:20px;min-width:0}
fieldset{border:0;padding:0;margin:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
legend{font-weight:700;margin:12px 0}label{display:block;font-size:.9rem;color:var(--muted)}
input,select,button{font:inherit;width:100%;padding:9px;border:1px solid var(--border);border-radius:8px;background:var(--bg);color:var(--text)}
button{background:var(--accent);color:#08271f;font-weight:750;margin-top:16px;cursor:pointer}button:disabled{opacity:.5;cursor:not-allowed}
a{color:var(--accent);overflow-wrap:anywhere}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid white;outline-offset:2px}
progress{width:100%;height:15px;accent-color:var(--accent)}.error{color:#ffc3aa;min-height:1.5em}.pill{display:inline-block;border-radius:99px;background:#1c4c42;color:#a1f8df;padding:4px 10px;font-size:.85rem}
#result{overflow-wrap:anywhere}.run{border-top:1px solid var(--border);margin-top:18px;padding-top:14px}
@media(max-width:750px){.grid{grid-template-columns:1fr}main{padding:20px 12px}section{padding:15px}}
@media(max-width:380px){fieldset{grid-template-columns:1fr}}
</style></head>
<body><main>
<header><div class="kicker">STOCKPULSE / SCENARIO STUDIO</div><h1>Configure a synthetic inventory experiment</h1>
<p>Compare two FEFO inventory policies on controlled synthetic demand. Everything runs on this computer; no credentials, uploads, cloud service, external API or real employer data.</p><span class="pill">LOCAL ONLY · 127.0.0.1</span></header>
<div class="grid">
<section><h2>1 / Scenario parameters</h2><form id="scenario" autocomplete="off">
<label for="preset">Preset</label><select id="preset"><option value="smoke">Quick smoke · 2 pairs</option><option value="planning">Planning experiment · 4 pairs</option><option value="full">Full portfolio experiment · 8 pairs</option></select>
<fieldset><legend>Bounded controls</legend>
<label>Seed<input name="seed" type="number" required></label>
<label>SKUs<input name="skus" type="number" required></label>
<label>Sites<input name="sites" type="number" required></label>
<label>Total days<input name="days" type="number" required></label>
<label>Calibration days<input name="training_days" type="number" required></label>
<label>Paired scenarios<input name="replications" type="number" required></label>
</fieldset><p id="estimate"></p><button id="start" type="submit">Run synthetic scenario</button>
<p class="error" id="error" role="alert"></p></form></section>
<section><h2>2 / Local execution</h2><p id="state" role="status" aria-live="polite">No scenario started.</p><progress id="progress" max="1" value="0" aria-label="Completed scenario pairs"></progress>
<p id="details">A new, unique folder is created only after validation. Previous runs are not changed.</p>
<div class="run"><h2>3 / Last verified result</h2><p id="result">No verified result in this studio session.</p><a id="open" hidden>Open checked dashboard</a></div></section>
</div><p>Dashboard access is enabled only after data-quality and mass-balance checks pass and the generated evidence is saved. Failure does not overwrite an earlier successful result. Figures are model outputs, not real savings.</p>
</main><script>
'use strict';
const token='__TOKEN__', presets=__PRESETS__, bounds=__BOUNDS__, form=document.querySelector('#scenario');
const preset=document.querySelector('#preset'), start=document.querySelector('#start'), error=document.querySelector('#error');
let submitted=false, polling=false;
const values=()=>Object.fromEntries(Object.keys(bounds).map(k=>[k,Number(form.elements[k].value)]));
function estimate(){const v=values();document.querySelector('#estimate').textContent='Holdout: '+(v.days-v.training_days)+' days · up to '+(v.skus*v.sites*v.days*v.replications).toLocaleString()+' synthetic SKU-site-day inputs across pairs. The full preset can take several minutes.';}
for(const [k,[minimum,maximum]] of Object.entries(bounds)){const input=form.elements[k];input.min=minimum;input.max=maximum;input.step=1;}
function applyPreset(){for(const [k,v] of Object.entries(presets[preset.value])) form.elements[k].value=v;estimate();}
preset.addEventListener('change',applyPreset);form.addEventListener('input',estimate);applyPreset();
async function refresh(){
if(polling)return;polling=true;
try{const response=await fetch('/api/state',{cache:'no-store'});if(!response.ok)throw Error('Cannot read local status.');
const data=await response.json(), latest=data.latest, good=data.last_good, open=document.querySelector('#open');
if(latest){document.querySelector('#state').textContent=latest.stage+' · '+latest.completed+'/'+latest.total+' paired scenarios';const bar=document.querySelector('#progress');bar.max=latest.total;bar.value=latest.completed;
document.querySelector('#details').textContent=(latest.message||'Output: '+latest.folder)+(latest.state==='failed'?' Failed folder: '+latest.folder:'');
}
start.disabled=submitted||!!latest&&latest.state==='running';
if(good){document.querySelector('#result').textContent=good.folder+' · seed '+good.config.seed+' · '+good.total+' pairs · '+data.output_root;open.href='/dashboard/'+good.id;open.target='_blank';open.rel='noopener';open.hidden=false;}
}catch(e){error.textContent=String(e.message||e);start.disabled=submitted;}finally{polling=false;}
}
form.addEventListener('submit',async event=>{event.preventDefault();if(submitted)return;submitted=true;start.disabled=true;error.textContent='';
try{const options=values();if(options.days-options.training_days<8)throw Error('Leave at least 8 holdout days.');
const response=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json','X-Studio-Token':token},body:JSON.stringify(options)});
const data=await response.json();if(!response.ok)throw Error(data.error||'Scenario could not start.');
}catch(e){error.textContent=e.message;}finally{submitted=false;await refresh();}
});
refresh();setInterval(refresh,850);
</script></body></html>'''


if __name__ == "__main__":
    main()
