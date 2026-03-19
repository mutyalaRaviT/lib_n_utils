#!/usr/bin/env python3
"""
LineageQ API Server — Multi-kernel Haskell/Python/Elixir/Clojure REPL
REST API on top of Jupyter kernels. Claude uses curl; you watch in the browser.
"""

import atexit
import json
import time
import uuid
import os
import threading
import subprocess
import tempfile
import socket as socketlib
from datetime import datetime
from flask import Flask, request, jsonify, Response

import logging
from collections import deque

import jupyter_client

app = Flask(__name__)

# ── Server Log Ring Buffer ────────────────────────────────────────────────
_LOG_BUFFER = deque(maxlen=200)
_log_buf_lock = threading.Lock()


class _RingHandler(logging.Handler):
    """Push log records into the in-memory ring buffer."""
    def emit(self, record):
        ts = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        line = f"[{ts}] {record.getMessage()}"
        with _log_buf_lock:
            _LOG_BUFFER.append(line)


# Attach to Flask/werkzeug loggers so we capture request logs + app prints
_ring = _RingHandler()
_ring.setLevel(logging.DEBUG)
logging.getLogger("werkzeug").addHandler(_ring)
logging.getLogger().addHandler(_ring)  # root logger for print-style logs


def _server_log(msg):
    """Log a message to both stdout and the ring buffer."""
    print(msg)
    ts = datetime.now().strftime("%H:%M:%S")
    with _log_buf_lock:
        _LOG_BUFFER.append(f"[{ts}] {msg}")

# Optional API key auth — set LINEAGEQ_API_KEY env var to enable
_API_KEY = os.environ.get("LINEAGEQ_API_KEY")


def _check_auth():
    """Return error response if API key is set and request doesn't match, else None."""
    if not _API_KEY:
        return None
    token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    if not token:
        token = request.args.get("key", "")
    if token != _API_KEY:
        return jsonify({"error": "unauthorized"}), 401
    return None


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
NOTEBOOKS_DIR = os.path.join(SCRIPT_DIR, "notebooks")
os.makedirs(NOTEBOOKS_DIR, exist_ok=True)

# ── Multi-Kernel Manager ────────────────────────────────────────────────────

KERNEL_DISPLAY = {
    "haskell":   {"name": "Haskell",    "lang": "haskell",  "icon": "\u03bb"},
    "python3.13":{"name": "Python 3.13","lang": "python",   "icon": "\u03c0"},
    "python3":   {"name": "Python 3",   "lang": "python",   "icon": "\u03c0"},
    "ielixir":   {"name": "Elixir",     "lang": "elixir",   "icon": "\u2756"},
    "clojure":   {"name": "Clojure",    "lang": "clojure",  "icon": "\u03bb\u0332"},
    "clojurescript": {"name": "ClojureScript", "lang": "clojurescript", "icon": "\u03bbjs"},
}

# Kernels that run via subprocess (no Jupyter kernel)
SUBPROCESS_KERNELS = {"clojurescript"}

kernels = {}        # kernel_name -> { "km": KernelManager, "kc": KernelClient }
kernel_locks = {}   # kernel_name -> Lock
active_kernel = "haskell"

# Per-kernel execution logs
execution_logs = {}  # kernel_name -> list of entries
log_lock = threading.Lock()

# ── Session Persistence (.jsonl) ──────────────────────────────────────────
SESSIONS_DIR = os.path.join(SCRIPT_DIR, "sessions")
os.makedirs(SESSIONS_DIR, exist_ok=True)


def _session_path(kernel_name):
    """Path to the .jsonl file for a kernel."""
    safe = "".join(c for c in kernel_name if c.isalnum() or c in "-_.")
    return os.path.join(SESSIONS_DIR, safe + ".jsonl")


def _append_session(kernel_name, entry):
    """Append a single log entry to the kernel's .jsonl file."""
    path = _session_path(kernel_name)
    with open(path, "a") as f:
        f.write(json.dumps(entry, separators=(",", ":")) + "\n")


def _rewrite_session(kernel_name):
    """Rewrite the kernel's .jsonl file from execution_logs."""
    path = _session_path(kernel_name)
    entries = execution_logs.get(kernel_name, [])
    with open(path, "w") as f:
        for entry in entries:
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")


def _truncate_session(kernel_name):
    """Truncate the kernel's .jsonl file."""
    path = _session_path(kernel_name)
    if os.path.exists(path):
        open(path, "w").close()


def _replay_sessions():
    """On startup, replay all .jsonl files into execution_logs."""
    for fname in os.listdir(SESSIONS_DIR):
        if not fname.endswith(".jsonl"):
            continue
        kernel_name = fname[:-6]  # strip .jsonl
        path = os.path.join(SESSIONS_DIR, fname)
        entries = []
        with open(path, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        if entries:
            execution_logs[kernel_name] = entries
            _server_log(f"[*] Restored {len(entries)} cells for {kernel_name}")


_replay_sessions()


def start_kernel(name):
    """Start a single kernel by name."""
    if name in kernels:
        return
    _server_log(f"[*] Starting {name} kernel...")
    km = jupyter_client.KernelManager(kernel_name=name)
    km.start_kernel()
    kc = km.client()
    kc.start_channels()
    try:
        kc.wait_for_ready(timeout=30)
    except RuntimeError:
        _server_log(f"[!] {name} kernel did not become ready in 30s, continuing...")
    kernels[name] = {"km": km, "kc": kc}
    kernel_locks[name] = threading.Lock()
    execution_logs.setdefault(name, [])
    _server_log(f"[*] {name} kernel ready.")


def get_kernel(name=None):
    """Get kernel client by name, starting it if needed."""
    name = name or active_kernel
    if name not in kernels:
        try:
            start_kernel(name)
        except Exception as e:
            raise RuntimeError(f"Failed to start {name} kernel: {e}")
    return kernels[name]["kc"], kernel_locks[name]


# ── nbb nREPL (persistent ClojureScript) ──────────────────────────────────────

NBB_NREPL_PORT = 1667
_nbb_proc = None
_nbb_lock = threading.Lock()


def _bencode_encode(data):
    """Encode a Python object to bencode bytes."""
    if isinstance(data, int):
        return f"i{data}e".encode()
    if isinstance(data, str):
        b = data.encode("utf-8")
        return f"{len(b)}:".encode() + b
    if isinstance(data, list):
        return b"l" + b"".join(_bencode_encode(x) for x in data) + b"e"
    if isinstance(data, dict):
        out = b"d"
        for k in sorted(data):
            out += _bencode_encode(k) + _bencode_encode(data[k])
        return out + b"e"
    raise TypeError(f"cannot bencode {type(data)}")


def _bencode_decode(buf, idx=0):
    """Decode one bencode value from buf starting at idx. Returns (value, next_idx)."""
    if idx >= len(buf):
        raise ValueError("unexpected end")
    c = buf[idx:idx+1]
    if c == b"i":
        end = buf.index(b"e", idx + 1)
        return int(buf[idx+1:end]), end + 1
    if c.isdigit():
        colon = buf.index(b":", idx)
        length = int(buf[idx:colon])
        start = colon + 1
        return buf[start:start+length].decode("utf-8", errors="replace"), start + length
    if c == b"l":
        items, idx = [], idx + 1
        while buf[idx:idx+1] != b"e":
            val, idx = _bencode_decode(buf, idx)
            items.append(val)
        return items, idx + 1
    if c == b"d":
        d, idx = {}, idx + 1
        while buf[idx:idx+1] != b"e":
            k, idx = _bencode_decode(buf, idx)
            v, idx = _bencode_decode(buf, idx)
            d[k] = v
        return d, idx + 1
    raise ValueError(f"unexpected byte {c!r} at {idx}")


def _start_nbb_nrepl():
    """Start nbb nrepl-server if not running."""
    global _nbb_proc
    if _nbb_proc and _nbb_proc.poll() is None:
        return
    env = {**os.environ, "NODE_PATH": os.path.join(SCRIPT_DIR, "node_modules")}
    _nbb_proc = subprocess.Popen(
        ["nbb", "nrepl-server", ":port", str(NBB_NREPL_PORT)],
        cwd=SCRIPT_DIR, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    # Wait for nREPL to be ready
    for _ in range(30):
        time.sleep(0.3)
        try:
            s = socketlib.create_connection(("127.0.0.1", NBB_NREPL_PORT), timeout=1)
            s.close()
            _server_log(f"[*] nbb nREPL ready on port {NBB_NREPL_PORT}")
            return
        except OSError:
            pass
    _server_log("[!] nbb nREPL did not start in time")


def _stop_nbb_nrepl():
    """Kill nbb nREPL process on server exit."""
    if _nbb_proc and _nbb_proc.poll() is None:
        _nbb_proc.terminate()
        try:
            _nbb_proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            _nbb_proc.kill()


atexit.register(_stop_nbb_nrepl)


def _nrepl_eval(code, timeout=30):
    """Send code to nbb nREPL, return (stdout_text, value, error)."""
    _start_nbb_nrepl()
    s = socketlib.create_connection(("127.0.0.1", NBB_NREPL_PORT), timeout=timeout)
    s.settimeout(timeout)

    msg_id = str(uuid.uuid4())[:8]
    s.sendall(_bencode_encode({"op": "eval", "code": code, "id": msg_id}))

    out_parts, val, err = [], None, None
    buf = b""
    try:
        while True:
            chunk = s.recv(8192)
            if not chunk:
                break
            buf += chunk
            # Decode all complete messages from buffer
            while buf:
                try:
                    resp, consumed = _bencode_decode(buf)
                    buf = buf[consumed:]
                except (ValueError, IndexError):
                    break  # need more data
                if "out" in resp:
                    out_parts.append(resp["out"])
                if "value" in resp:
                    val = resp["value"]
                if "err" in resp:
                    err = (err or "") + resp["err"]
                if "ex" in resp:
                    err = (err or "") + resp.get("ex", "")
                if "status" in resp and "done" in resp["status"]:
                    s.close()
                    return "".join(out_parts), val, err
    except socketlib.timeout:
        pass
    s.close()
    return "".join(out_parts), val, err or "timeout"


def execute_subprocess(code, kernel_name):
    """Execute code on persistent nbb nREPL (ClojureScript with state)."""
    start = time.time()
    outputs = []
    status = "ok"

    if kernel_name == "clojurescript":
        try:
            stdout_text, value, error = _nrepl_eval(code)

            if error:
                status = "error"
                outputs.append({"type": "error", "ename": "Error",
                                "evalue": error, "traceback": error})

            # stdout from println
            if stdout_text.strip():
                text = stdout_text.rstrip("\n")
                if text.lstrip().startswith("<") and ">" in text:
                    outputs.append({"type": "html", "html": text})
                else:
                    outputs.append({"type": "plain", "text": text})

            # return value (if no stdout and no error)
            if value and value != "nil" and not stdout_text.strip() and not error:
                outputs.append({"type": "plain", "text": value})

        except Exception as e:
            status = "error"
            outputs.append({"type": "error", "ename": "Error",
                            "evalue": str(e), "traceback": str(e)})

    # Ensure log and lock exist for subprocess kernels
    execution_logs.setdefault(kernel_name, [])
    if kernel_name not in kernel_locks:
        kernel_locks[kernel_name] = threading.Lock()

    duration_ms = round((time.time() - start) * 1000)
    return outputs, status, duration_ms


def execute_code(code, kernel_name=None):
    """Execute code on the specified kernel and collect outputs."""
    kernel_name = kernel_name or active_kernel
    if kernel_name in SUBPROCESS_KERNELS:
        return execute_subprocess(code, kernel_name)
    try:
        kc, lock = get_kernel(kernel_name)
    except RuntimeError as e:
        return [{"type": "error", "ename": "KernelError", "evalue": str(e), "traceback": str(e)}], "error", 0

    km = kernels.get(kernel_name, {}).get("km")

    with lock:
        kc.execute(code)
        outputs = []
        status = "ok"
        start = time.time()

        while True:
            try:
                msg = kc.get_iopub_msg(timeout=5)
            except Exception:
                # No message in 5s — check if kernel is still alive
                if km and not km.is_alive():
                    _server_log(f"[!] {kernel_name} kernel died during execution — auto-restarting")
                    # Auto-restart the dead kernel in background
                    try:
                        km.shutdown_kernel(now=True)
                    except Exception:
                        pass
                    if kernel_name in kernels:
                        kernel_locks.pop(kernel_name, None)
                        del kernels[kernel_name]
                    try:
                        start_kernel(kernel_name)
                        restart_msg = "Kernel auto-restarted. Run again."
                    except Exception as restart_err:
                        restart_msg = f"Auto-restart failed: {restart_err}. Click restart manually."
                    status = "error"
                    outputs.append({
                        "type": "error",
                        "ename": "KernelDied",
                        "evalue": f"The {kernel_name} kernel crashed. {restart_msg}",
                        "traceback": f"KernelDied: The {kernel_name} kernel process exited unexpectedly.\nThis usually means the computation used too much memory or hit a fatal error.\n{restart_msg}"
                    })
                    break
                # Kernel alive but slow — keep waiting (up to 120s total)
                if time.time() - start > 120:
                    status = "timeout"
                    _server_log(f"[!] {kernel_name} execution timed out after 120s")
                    outputs.append({
                        "type": "error",
                        "ename": "Timeout",
                        "evalue": "Execution timed out after 120s",
                        "traceback": "Timeout: execution did not complete within 120 seconds."
                    })
                    break
                continue

            msg_type = msg["msg_type"]
            content = msg["content"]

            if msg_type == "stream":
                outputs.append({
                    "type": "stream",
                    "name": content.get("name", "stdout"),
                    "text": content["text"]
                })
            elif msg_type in ("display_data", "execute_result"):
                data = content.get("data", {})
                if "text/html" in data:
                    outputs.append({"type": "html", "html": data["text/html"]})
                elif "text/plain" in data:
                    outputs.append({"type": "plain", "text": data["text/plain"]})
                else:
                    outputs.append({"type": "data", "data": data})
            elif msg_type == "error":
                status = "error"
                tb = "\n".join(content.get("traceback", []))
                outputs.append({
                    "type": "error",
                    "ename": content.get("ename", ""),
                    "evalue": content.get("evalue", ""),
                    "traceback": tb
                })
            elif msg_type == "status" and content.get("execution_state") == "idle":
                break

        duration_ms = round((time.time() - start) * 1000)
        return outputs, status, duration_ms


# ── Notebook Export ──────────────────────────────────────────────────────────

import re

# Patterns that count as import lines (Haskell, Python, Elixir)
_IMPORT_RE = re.compile(
    r"^\s*("
    r"import\b|from\s+\S+\s+import\b"       # Python / Haskell
    r"|:ext\s|:set\s"                         # GHCi extensions / flags
    r"|alias\b|use\b|require\b"              # Elixir
    r"|\(ns\b|\(require\b|\(import\b|\(use\b"  # Clojure
    r")",
    re.MULTILINE,
)


def _nb_lines(text):
    """Split text into .ipynb source array — each line except the last ends with '\\n'."""
    lines = text.split("\n")
    return [line + "\n" for line in lines[:-1]] + [lines[-1]] if lines else [""]


def _extract_imports(code):
    """Split a code block into (import_lines, remaining_lines)."""
    imports, rest = [], []
    for line in code.split("\n"):
        if _IMPORT_RE.match(line):
            imports.append(line)
        else:
            rest.append(line)
    return imports, "\n".join(rest)


def log_to_notebook(log_entries, kernel_name):
    """Convert execution log to .ipynb format.

    - Collects all import/extension lines into a single setup cell at the top.
    - Drops error cells unless it's the very last entry (user may want to fix it).
    """
    info = KERNEL_DISPLAY.get(kernel_name, {"name": kernel_name, "lang": kernel_name})
    cells = []
    all_imports = []  # collected across all entries
    last_idx = len(log_entries) - 1

    for i, entry in enumerate(log_entries):
        # Skip failed cells — unless it's the last cell (keep for manual fixing)
        if entry["status"] == "error" and i != last_idx:
            continue

        imports, remaining = _extract_imports(entry["code"])
        all_imports.extend(imports)

        # Skip cells that were *only* imports (no remaining code)
        if not remaining.strip():
            continue

        # Build cell outputs in notebook format
        nb_outputs = []
        for o in entry["outputs"]:
            if o["type"] == "stream":
                nb_outputs.append({
                    "output_type": "stream",
                    "name": o.get("name", "stdout"),
                    "text": _nb_lines(o["text"])
                })
            elif o["type"] == "plain":
                nb_outputs.append({
                    "output_type": "execute_result",
                    "execution_count": i + 1,
                    "data": {"text/plain": _nb_lines(o["text"])},
                    "metadata": {}
                })
            elif o["type"] == "html":
                nb_outputs.append({
                    "output_type": "execute_result",
                    "execution_count": i + 1,
                    "data": {
                        "text/html": _nb_lines(o["html"]),
                        "text/plain": [""]
                    },
                    "metadata": {}
                })
            elif o["type"] == "error":
                nb_outputs.append({
                    "output_type": "error",
                    "ename": o.get("ename", "Error"),
                    "evalue": o.get("evalue", ""),
                    "traceback": o.get("traceback", "").split("\n")
                })

        cells.append({
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "source": _nb_lines(remaining),
            "outputs": nb_outputs
        })

    # Deduplicate imports preserving order, then prepend as cell 0
    seen = set()
    unique_imports = []
    for imp in all_imports:
        if imp not in seen:
            seen.add(imp)
            unique_imports.append(imp)

    if unique_imports:
        setup_source = "\n".join(unique_imports)
        cells.insert(0, {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "source": _nb_lines(setup_source),
            "outputs": []
        })

    # Renumber execution_count sequentially
    for idx, cell in enumerate(cells):
        cell["execution_count"] = idx + 1

    return {
        "nbformat": 4,
        "nbformat_minor": 4,
        "metadata": {
            "kernelspec": {
                "display_name": info["name"],
                "language": info["lang"],
                "name": kernel_name
            },
            "language_info": {
                "name": info["lang"]
            }
        },
        "cells": cells
    }


# ── SSE (Server-Sent Events) ──────────────────────────────────────────────────

import queue

_sse_subscribers = []  # list of queue.Queue
_sse_lock = threading.Lock()


def _notify_sse(kernel, entry, event_type="cell"):
    """Push a cell event to all SSE subscribers."""
    event_data = json.dumps({"kernel": kernel, "entry": entry, "type": event_type}, separators=(",", ":"))
    with _sse_lock:
        dead = []
        for q in _sse_subscribers:
            try:
                q.put_nowait(event_data)
            except queue.Full:
                dead.append(q)
        for q in dead:
            _sse_subscribers.remove(q)


# ── API Routes ───────────────────────────────────────────────────────────────

def _parse_code(raw):
    """Extract code from JSON body or raw text."""
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data.get("code", ""), data.get("kernel", None)
        return raw, None
    except (json.JSONDecodeError, TypeError):
        return raw, None


def _resolve_kernel(req_kernel):
    """Resolve kernel name from request param, JSON field, or active default."""
    k = request.args.get("kernel") or req_kernel or active_kernel
    return k


@app.route("/execute", methods=["POST"])
def api_execute():
    """Execute code. Body: {"code":"...","kernel":"haskell"} or raw text. ?kernel= also works."""
    auth_err = _check_auth()
    if auth_err:
        return auth_err
    raw = request.get_data(as_text=True)
    code, json_kernel = _parse_code(raw)
    kernel = _resolve_kernel(json_kernel)

    if not code.strip():
        return jsonify({"error": "No code provided"}), 400

    outputs, status, duration_ms = execute_code(code, kernel)

    entry = {
        "id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "kernel": kernel,
        "code": code,
        "outputs": outputs,
        "status": status,
        "duration_ms": duration_ms,
    }
    with log_lock:
        execution_logs.setdefault(kernel, []).append(entry)
    _append_session(kernel, entry)
    _notify_sse(kernel, entry)

    text_parts = []
    for o in outputs:
        if o["type"] in ("stream", "plain"):
            text_parts.append(o.get("text", ""))
        elif o["type"] == "html":
            text_parts.append(o["html"])
        elif o["type"] == "error":
            text_parts.append(o["traceback"])
        elif o["type"] == "data":
            text_parts.append(json.dumps(o["data"]))

    return jsonify({
        "id": entry["id"],
        "kernel": kernel,
        "status": status,
        "duration_ms": duration_ms,
        "output": "\n".join(text_parts),
        "outputs": outputs,
    })


@app.route("/rerun", methods=["POST"])
def api_rerun():
    """Re-execute a cell in-place. Body: {"code":"...","kernel":"haskell","index":0}."""
    auth_err = _check_auth()
    if auth_err:
        return auth_err
    raw = request.get_data(as_text=True)
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return jsonify({"error": "Invalid JSON"}), 400

    code = data.get("code", "")
    kernel = request.args.get("kernel") or data.get("kernel") or active_kernel
    index = data.get("index")

    if not code.strip():
        return jsonify({"error": "No code provided"}), 400
    if index is None:
        return jsonify({"error": "No index provided"}), 400

    with log_lock:
        log = execution_logs.get(kernel, [])
        if index < 0 or index >= len(log):
            return jsonify({"error": f"Index {index} out of range (0..{len(log)-1})"}), 400

    outputs, status, duration_ms = execute_code(code, kernel)

    entry = {
        "id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "kernel": kernel,
        "code": code,
        "outputs": outputs,
        "status": status,
        "duration_ms": duration_ms,
    }
    with log_lock:
        log = execution_logs.get(kernel, [])
        if index < len(log):
            log[index] = entry
        else:
            log.append(entry)
    _rewrite_session(kernel)
    _notify_sse(kernel, entry, event_type="rerun")

    text_parts = []
    for o in outputs:
        if o["type"] in ("stream", "plain"):
            text_parts.append(o.get("text", ""))
        elif o["type"] == "html":
            text_parts.append(o["html"])
        elif o["type"] == "error":
            text_parts.append(o["traceback"])
        elif o["type"] == "data":
            text_parts.append(json.dumps(o["data"]))

    return jsonify({
        "id": entry["id"],
        "index": index,
        "kernel": kernel,
        "status": status,
        "duration_ms": duration_ms,
        "output": "\n".join(text_parts),
        "outputs": outputs,
    })


@app.route("/run", methods=["POST"])
def api_run():
    """Execute code, return plain text only. ?kernel= to pick kernel."""
    auth_err = _check_auth()
    if auth_err:
        return auth_err
    raw = request.get_data(as_text=True)
    code, json_kernel = _parse_code(raw)
    kernel = _resolve_kernel(json_kernel)

    if not code.strip():
        return "error: no code provided", 400

    outputs, status, duration_ms = execute_code(code, kernel)

    entry = {
        "id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "kernel": kernel, "code": code, "outputs": outputs,
        "status": status, "duration_ms": duration_ms,
    }
    with log_lock:
        execution_logs.setdefault(kernel, []).append(entry)
    _append_session(kernel, entry)
    _notify_sse(kernel, entry)

    text_parts = []
    for o in outputs:
        if o["type"] in ("stream", "plain"):
            text_parts.append(o.get("text", ""))
        elif o["type"] == "error":
            text_parts.append(o["traceback"])
        elif o["type"] == "html":
            text_parts.append(o["html"])
        elif o["type"] == "data":
            text_parts.append(json.dumps(o["data"]))

    result = "\n".join(text_parts)
    if status == "error":
        return result or "execution error", 400
    return result


@app.route("/log", methods=["GET"])
def api_log():
    """Return execution log. ?kernel= to filter, otherwise active kernel."""
    kernel = request.args.get("kernel", active_kernel)
    with log_lock:
        return jsonify(execution_logs.get(kernel, []))


@app.route("/log/all", methods=["GET"])
def api_log_all():
    """Return logs for all kernels."""
    with log_lock:
        return jsonify(execution_logs)


@app.route("/kernel", methods=["GET"])
def api_kernel_info():
    """Return active kernel and available kernels."""
    return jsonify({
        "active": active_kernel,
        "running": list(kernels.keys()),
        "available": list(KERNEL_DISPLAY.keys()),
    })


@app.route("/kernel/<name>", methods=["POST"])
def api_switch_kernel(name):
    """Switch the active kernel."""
    global active_kernel
    if name not in KERNEL_DISPLAY:
        return jsonify({"error": f"Unknown kernel: {name}"}), 400
    active_kernel = name
    if name not in kernels and name not in SUBPROCESS_KERNELS:
        start_kernel(name)
    return jsonify({"active": active_kernel, "status": "switched"})


@app.route("/save", methods=["POST"])
def api_save():
    """Save kernel log as .ipynb. Body: {"name":"...", "from_idx":0, "to_idx":N} or ?name=."""
    raw = request.get_data(as_text=True)
    try:
        data = json.loads(raw)
        name = data.get("name", "")
        kernel = data.get("kernel", active_kernel)
        clear = data.get("clear", True)
        from_idx = data.get("from_idx")
        to_idx = data.get("to_idx")
    except (json.JSONDecodeError, TypeError):
        name = request.args.get("name", "")
        kernel = request.args.get("kernel", active_kernel)
        clear = request.args.get("clear", "true").lower() == "true"
        from_idx = None
        to_idx = None

    if not name.strip():
        name = f"session_{kernel}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    # Sanitize filename
    safe_name = "".join(c for c in name if c.isalnum() or c in "-_ ").strip()
    if not safe_name:
        safe_name = "session"
    filename = safe_name + ".ipynb"
    filepath = os.path.join(NOTEBOOKS_DIR, filename)

    with log_lock:
        all_entries = list(execution_logs.get(kernel, []))

    if not all_entries:
        return jsonify({"error": "No entries to save"}), 400

    # Slice to requested range (1-based from frontend, convert to 0-based)
    lo = max((from_idx or 1) - 1, 0)
    hi = min(to_idx or len(all_entries), len(all_entries))
    entries = all_entries[lo:hi]

    if not entries:
        return jsonify({"error": "No entries in selected range"}), 400

    nb = log_to_notebook(entries, kernel)
    with open(filepath, "w") as f:
        json.dump(nb, f, indent=1)

    if clear:
        with log_lock:
            execution_logs[kernel] = []

    # Build Jupyter URL for auto-open (Jupyter serves from NOTEBOOKS_DIR)
    jupyter_url = f"http://localhost:8888/notebooks/{filename}"

    return jsonify({
        "saved": filename,
        "path": filepath,
        "cells": len(entries),
        "range": [lo + 1, hi],
        "cleared": clear,
        "jupyter_url": jupyter_url,
    })


@app.route("/kernel/status/<name>", methods=["GET"])
def api_kernel_status(name):
    """Return status of a specific kernel: running, stopped, or unknown."""
    if name not in KERNEL_DISPLAY:
        return jsonify({"error": f"Unknown kernel: {name}"}), 400
    if name in SUBPROCESS_KERNELS:
        alive = _nbb_proc is not None and _nbb_proc.poll() is None
        return jsonify({"kernel": name, "status": "running" if alive else "stopped"})
    if name in kernels:
        try:
            alive = kernels[name]["km"].is_alive()
        except Exception:
            alive = False
        return jsonify({"kernel": name, "status": "running" if alive else "stopped"})
    return jsonify({"kernel": name, "status": "stopped"})


@app.route("/restart", methods=["POST"])
def api_restart():
    """Restart the kernel but keep the execution log."""
    auth_err = _check_auth()
    if auth_err:
        return auth_err
    global _nbb_proc
    kernel = request.args.get("kernel", active_kernel)

    if kernel in SUBPROCESS_KERNELS:
        if _nbb_proc and _nbb_proc.poll() is None:
            _nbb_proc.terminate()
            _nbb_proc.wait(timeout=5)
            _nbb_proc = None
        return jsonify({"status": "restarted", "kernel": kernel, "log": "preserved"})

    def _kill_and_recreate(kernel):
        """Force-kill kernel and start fresh."""
        if kernel in kernels:
            try:
                kernels[kernel]["km"].shutdown_kernel(now=True)
            except Exception:
                pass
            lock = kernel_locks.pop(kernel, None)
            del kernels[kernel]
        _server_log(f"[*] Force-recreating {kernel} kernel...")
        start_kernel(kernel)

    if kernel not in kernels:
        try:
            start_kernel(kernel)
            return jsonify({"status": "started", "kernel": kernel, "log": "preserved"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    # If kernel is dead, skip graceful restart — go straight to kill+recreate
    try:
        alive = kernels[kernel]["km"].is_alive()
    except Exception:
        alive = False

    if not alive:
        _server_log(f"[!] {kernel} kernel is dead, force-recreating...")
        try:
            _kill_and_recreate(kernel)
        except Exception as e:
            return jsonify({"error": f"Restart failed: {e}"}), 500
        return jsonify({"status": "restarted", "kernel": kernel, "log": "preserved"})

    # Kernel is alive — try graceful restart
    with kernel_locks[kernel]:
        try:
            kernels[kernel]["km"].restart_kernel()
            kc = kernels[kernel]["km"].client()
            kc.start_channels()
            kc.wait_for_ready(timeout=30)
            kernels[kernel]["kc"] = kc
        except Exception:
            try:
                _kill_and_recreate(kernel)
            except Exception as e2:
                return jsonify({"error": f"Full restart failed: {e2}"}), 500
    return jsonify({"status": "restarted", "kernel": kernel, "log": "preserved"})


@app.route("/clear", methods=["POST"])
def api_clear():
    """Clear the execution log (UI) without restarting the kernel. Variables persist."""
    kernel = request.args.get("kernel", active_kernel)
    with log_lock:
        execution_logs[kernel] = []
    _truncate_session(kernel)
    return jsonify({"status": "log cleared", "kernel": kernel, "vars": "preserved"})


@app.route("/reset", methods=["POST"])
def api_reset():
    """Restart the kernel AND clear its log. All variables are lost."""
    auth_err = _check_auth()
    if auth_err:
        return auth_err
    global _nbb_proc
    kernel = request.args.get("kernel", active_kernel)

    if kernel in SUBPROCESS_KERNELS:
        # Kill and restart the nbb nREPL process
        if _nbb_proc and _nbb_proc.poll() is None:
            _nbb_proc.terminate()
            _nbb_proc.wait(timeout=5)
            _nbb_proc = None
        with log_lock:
            execution_logs[kernel] = []
        _truncate_session(kernel)
        return jsonify({"status": "kernel restarted", "kernel": kernel, "log": "cleared"})

    if kernel not in kernels:
        # Not running — start fresh
        try:
            start_kernel(kernel)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    else:
        # Check if alive; if dead, force-recreate
        try:
            alive = kernels[kernel]["km"].is_alive()
        except Exception:
            alive = False
        if not alive:
            try:
                if kernel in kernels:
                    try:
                        kernels[kernel]["km"].shutdown_kernel(now=True)
                    except Exception:
                        pass
                    kernel_locks.pop(kernel, None)
                    del kernels[kernel]
                start_kernel(kernel)
            except Exception as e:
                return jsonify({"error": f"Restart failed: {e}"}), 500
        else:
            with kernel_locks[kernel]:
                try:
                    kernels[kernel]["km"].restart_kernel()
                    kc = kernels[kernel]["km"].client()
                    kc.start_channels()
                    kc.wait_for_ready(timeout=30)
                    kernels[kernel]["kc"] = kc
                except Exception as e:
                    return jsonify({"error": str(e)}), 500
    with log_lock:
        execution_logs[kernel] = []
    _truncate_session(kernel)
    return jsonify({"status": "kernel restarted", "kernel": kernel, "log": "cleared"})


@app.route("/stream")
def api_stream():
    """SSE endpoint — pushes new cell events to connected browsers."""
    def generate():
        q = queue.Queue(maxsize=256)
        with _sse_lock:
            _sse_subscribers.append(q)
        try:
            yield "data: {\"type\":\"connected\"}\n\n"
            while True:
                try:
                    data = q.get(timeout=30)
                    yield f"data: {data}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"  # prevent timeout
        except GeneratorExit:
            pass
        finally:
            with _sse_lock:
                if q in _sse_subscribers:
                    _sse_subscribers.remove(q)

    return Response(generate(), content_type="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


@app.route("/server/logs")
def api_server_logs():
    """Return last N server log lines. ?n=100"""
    n = int(request.args.get("n", 100))
    with _log_buf_lock:
        lines = [_ANSI_RE.sub("", l) for l in list(_LOG_BUFFER)[-n:]]
    return jsonify({"lines": lines, "count": len(lines)})


@app.route("/")
def view():
    """Live HTML view."""
    return Response(HTML_PAGE, content_type="text/html")


# ── HTML Frontend ────────────────────────────────────────────────────────────

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>LineageQ</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,300;0,8..60,400;0,8..60,600;1,8..60,400&family=JetBrains+Mono:wght@400;500;700&display=swap');

  :root {
    --bg: #fffff8; --text: #111; --dim: #777; --rule: #e0e0e0;
    --code-bg: #f7f7f0; --margin-note: #888;
    --ok: #2a6e3f; --err: #a3261b; --accent: #4a6fa5;
    --serif: 'Source Serif 4', 'Georgia', serif;
    --mono: 'JetBrains Mono', 'SF Mono', 'Consolas', monospace;
    --measure: 680px; --margin: 220px;
    --haskell: #5e5086; --python: #306998; --elixir: #6e4a7e; --clojure: #5881d8; --clojurescript: #96ca4b;
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    background: var(--bg); color: var(--text);
    font-family: var(--serif); font-size: 16px; line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }

  .page {
    max-width: calc(var(--measure) + var(--margin) + 40px);
    margin: 0 auto; padding: 40px 20px 160px;
    position: relative;
  }

  .title { font-size: 28px; font-weight: 300; letter-spacing: -0.5px; margin-bottom: 2px; }
  .title span { color: var(--accent); }
  .subtitle { font-size: 14px; color: var(--dim); font-style: italic; margin-bottom: 8px; }

  .meta-bar {
    display: flex; align-items: center; gap: 12px;
    font-size: 12px; color: var(--dim); font-family: var(--mono);
    padding-bottom: 16px; border-bottom: 1px solid var(--rule);
    margin-bottom: 24px; flex-wrap: wrap;
  }
  .pulse { width: 7px; height: 7px; border-radius: 50%; background: var(--ok);
    animation: pulse 2s ease-in-out infinite; }
  .pulse.off { background: var(--err); animation: none; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }

  /* ── Kernel tabs ──────────────────────────────────────────────── */
  .kernel-tabs {
    display: flex; gap: 0; margin-left: 12px;
  }
  .ktab {
    font-family: var(--mono); font-size: 11px;
    padding: 3px 12px; cursor: pointer;
    border: 1px solid var(--rule); border-right: none;
    background: transparent; color: var(--dim);
    transition: all 0.15s;
  }
  .ktab:first-child { border-radius: 3px 0 0 3px; }
  .ktab:last-child { border-radius: 0 3px 3px 0; border-right: 1px solid var(--rule); }
  .ktab:hover { background: #f0f0e8; }
  .ktab.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .ktab.active + .ktab { border-left-color: var(--accent); }

  .kern-status {
    display: inline-flex; align-items: center; gap: 5px;
    font-family: var(--mono); font-size: 10px; color: var(--dim);
    margin-left: 6px; padding: 2px 8px;
    border: 1px solid var(--rule); border-radius: 3px;
    background: transparent;
  }
  .kern-status .sdot {
    width: 6px; height: 6px; border-radius: 50%; display: inline-block;
  }
  .kern-status .sdot.running { background: var(--ok); }
  .kern-status .sdot.stopped { background: var(--err); }
  .kern-status .sdot.checking { background: #daa520; animation: pulse 1s ease-in-out infinite; }
  .restart-btn {
    font-family: var(--mono); font-size: 10px;
    padding: 2px 8px; cursor: pointer;
    border: 1px solid var(--rule); border-radius: 3px;
    background: transparent; color: var(--dim);
    transition: all 0.15s; margin-left: 2px;
  }
  .restart-btn:hover { background: #f0f0e8; color: var(--text); }

  .meta-right { margin-left: auto; display: flex; align-items: center; gap: 10px; }
  .action-btn {
    font-family: var(--mono); font-size: 11px;
    padding: 3px 10px; cursor: pointer;
    border: 1px solid var(--rule); border-radius: 3px;
    background: transparent; color: var(--dim);
    transition: all 0.15s;
  }
  .action-btn:hover { background: #f0f0e8; color: var(--text); }
  .action-btn.save:hover { background: var(--ok); color: #fff; border-color: var(--ok); }
  .action-btn.warn:hover { background: var(--err); color: #fff; border-color: var(--err); }

  /* ── Modal ────────────────────────────────────────────────────── */
  .modal-overlay {
    position: fixed; inset: 0; background: rgba(0,0,0,0.3);
    display: none; align-items: center; justify-content: center;
    z-index: 100;
  }
  .modal-overlay.open { display: flex; }
  .modal {
    background: var(--bg); border: 1px solid var(--rule);
    border-radius: 6px; padding: 28px 32px;
    min-width: 380px; box-shadow: 0 8px 32px rgba(0,0,0,0.12);
  }
  .modal h2 {
    font-family: var(--serif); font-size: 18px; font-weight: 400;
    margin-bottom: 4px;
  }
  .modal p { font-size: 13px; color: var(--dim); margin-bottom: 16px; }
  .modal input {
    width: 100%; font-family: var(--mono); font-size: 14px;
    padding: 8px 12px; border: 1px solid var(--rule);
    border-radius: 4px; background: var(--code-bg);
    outline: none;
  }
  .modal input[type="text"]:focus { border-color: var(--accent); }
  .range-row {
    display: flex; align-items: center; gap: 10px;
    margin-top: 14px; font-family: var(--mono); font-size: 12px; color: var(--dim);
  }
  .range-row label { min-width: 36px; text-align: right; }
  .range-row input[type="range"] {
    flex: 1; -webkit-appearance: none; appearance: none;
    height: 4px; background: var(--rule); border-radius: 2px;
    outline: none; border: none; padding: 0;
  }
  .range-row input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none; width: 16px; height: 16px;
    border-radius: 50%; background: var(--accent); cursor: pointer;
    border: 2px solid #fff; box-shadow: 0 1px 3px rgba(0,0,0,0.2);
  }
  .range-row .range-val {
    min-width: 28px; text-align: center;
    font-weight: 500; color: var(--text);
  }
  .range-summary {
    font-family: var(--mono); font-size: 11px;
    color: var(--dim); margin-top: 8px; text-align: right;
  }
  .modal-actions {
    display: flex; gap: 8px; justify-content: flex-end;
    margin-top: 16px;
  }
  .modal-actions button {
    font-family: var(--mono); font-size: 12px;
    padding: 6px 16px; border-radius: 4px; cursor: pointer;
    border: 1px solid var(--rule); background: transparent; color: var(--text);
    transition: all 0.15s;
  }
  .modal-actions .primary {
    background: var(--accent); color: #fff; border-color: var(--accent);
  }
  .modal-actions .primary:hover { opacity: 0.85; }
  .modal-actions button:not(.primary):hover { background: #f0f0e8; }

  /* ── Toast ────────────────────────────────────────────────────── */
  .toast {
    position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%);
    font-family: var(--mono); font-size: 12px;
    padding: 8px 20px; border-radius: 4px;
    background: #333; color: #fff;
    opacity: 0; transition: opacity 0.3s;
    z-index: 200; pointer-events: none;
  }
  .toast.show { opacity: 1; }

  .new-cells-pill {
    position: fixed; bottom: 72px; left: 50%; transform: translateX(-50%);
    font-family: var(--mono); font-size: 11px;
    padding: 6px 16px; border-radius: 16px;
    background: var(--accent); color: #fff;
    cursor: pointer; z-index: 60;
    box-shadow: 0 2px 8px rgba(0,0,0,0.2);
    opacity: 0; pointer-events: none;
    transition: opacity 0.25s, transform 0.25s;
    transform: translateX(-50%) translateY(8px);
  }
  .new-cells-pill.show {
    opacity: 1; pointer-events: auto;
    transform: translateX(-50%) translateY(0);
  }

  /* ── Log panel ──────────────────────────────────────────────── */
  .log-panel {
    position: fixed; top: 0; right: -460px; width: 440px; height: 100vh;
    background: #0d1117; color: #c9d1d9; z-index: 300;
    font-family: var(--mono); font-size: 11px; line-height: 1.6;
    transition: right 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    display: flex; flex-direction: column;
    box-shadow: -8px 0 32px rgba(0,0,0,0.4);
    border-left: 1px solid #21262d;
  }
  .log-panel.open { right: 0; }
  .log-panel-header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 12px 16px; border-bottom: 1px solid #21262d;
    background: #161b22;
  }
  .log-panel-title {
    display: flex; align-items: center; gap: 8px;
    font-size: 13px; font-weight: 600; color: #e6edf3;
  }
  .log-panel-title .live-dot {
    width: 6px; height: 6px; border-radius: 50%;
    background: #3fb950; animation: pulse 2s ease-in-out infinite;
  }
  .log-panel-filters {
    display: flex; gap: 4px; padding: 8px 16px;
    border-bottom: 1px solid #21262d; background: #161b22;
  }
  .log-filter {
    font-family: var(--mono); font-size: 10px; padding: 3px 10px;
    border: 1px solid #30363d; border-radius: 12px;
    background: transparent; color: #8b949e; cursor: pointer;
    transition: all 0.15s;
  }
  .log-filter:hover { border-color: #58a6ff; color: #58a6ff; }
  .log-filter.active { background: #1f6feb; border-color: #1f6feb; color: #fff; }
  .log-panel-header button {
    font-family: var(--mono); font-size: 10px; padding: 4px 10px;
    border: 1px solid #30363d; border-radius: 4px; background: transparent;
    color: #8b949e; cursor: pointer; transition: all 0.15s;
  }
  .log-panel-header button:hover { background: #21262d; color: #e6edf3; border-color: #58a6ff; }
  .log-panel-body {
    flex: 1; overflow-y: auto; padding: 4px 0;
  }
  .log-panel-body::-webkit-scrollbar { width: 6px; }
  .log-panel-body::-webkit-scrollbar-track { background: transparent; }
  .log-panel-body::-webkit-scrollbar-thumb { background: #30363d; border-radius: 3px; }
  .log-panel-body::-webkit-scrollbar-thumb:hover { background: #484f58; }
  .log-line {
    padding: 2px 16px; border-left: 2px solid transparent;
    transition: background 0.1s;
  }
  .log-line:hover { background: #161b22; }
  .log-line .log-ts { color: #484f58; margin-right: 6px; }
  .log-line .log-method { font-weight: 600; }
  .log-line .log-method.get { color: #58a6ff; }
  .log-line .log-method.post { color: #3fb950; }
  .log-line .log-status { font-weight: 600; margin-left: 4px; }
  .log-line .log-status.s2xx { color: #3fb950; }
  .log-line .log-status.s4xx { color: #d29922; }
  .log-line .log-status.s5xx { color: #f85149; }
  .log-line.err { color: #f85149; border-left-color: #f85149; background: rgba(248,81,73,0.05); }
  .log-line.warn { color: #d29922; border-left-color: #d29922; background: rgba(210,153,34,0.05); }
  .log-line.kern { color: #a5d6ff; border-left-color: #58a6ff; }
  .log-line.hidden { display: none; }
  .log-panel-footer {
    padding: 8px 16px; border-top: 1px solid #21262d;
    background: #161b22; font-size: 10px; color: #484f58;
    display: flex; justify-content: space-between;
  }

  /* ── Cells ────────────────────────────────────────────────────── */
  .cell {
    position: relative; margin-bottom: 28px; padding-left: 0;
    animation: fadeIn 0.3s ease;
  }
  @keyframes fadeIn { from{opacity:0;transform:translateY(6px)} to{opacity:1} }

  .cell-num {
    position: absolute; left: -44px; top: 2px;
    font-family: var(--mono); font-size: 11px;
    color: var(--dim); text-align: right; width: 36px;
    user-select: none;
  }

  .code {
    font-family: var(--mono); font-size: 13px; line-height: 1.55;
    background: var(--code-bg); padding: 10px 14px;
    border-left: 2px solid var(--accent);
    white-space: pre-wrap; word-break: break-word;
    position: relative; overflow-x: auto;
  }
  .code.haskell { border-left-color: var(--haskell); }
  .code.python { border-left-color: var(--python); }
  .code.elixir { border-left-color: var(--elixir); }
  .code.clojure { border-left-color: var(--clojure); }
  .code.clojurescript { border-left-color: var(--clojurescript); }
  .code .ln {
    display: inline-block; width: 28px; color: #bbb;
    text-align: right; margin-right: 12px;
    user-select: none; font-size: 11px;
  }
  .cell { cursor: pointer; }
  .cell:hover:not(.selected):not(.insert) .code { outline: 1px dashed var(--rule); outline-offset: -1px; }
  .cell.selected > .code { border-left-color: var(--accent); outline: 2px solid var(--accent); outline-offset: -1px; }
  .cell.insert > .code { display: none; }
  .cell .code-edit-wrap { display: none; }
  .cell.insert .code-edit-wrap { display: block; }
  .code .kw { color: #7c4dff; font-weight: 500; }
  .code .str { color: #2a6e3f; }
  .code .num { color: #c75000; }
  .code .cmt { color: #999; font-style: italic; }
  .code .op { color: #a3261b; }
  .code .ty { color: #4a6fa5; }

  .code-edit {
    font-family: var(--mono); font-size: 13px; line-height: 1.55;
    background: #fffde8; padding: 10px 14px;
    border-left: 2px solid var(--accent);
    border: 1px solid var(--accent); border-radius: 0;
    white-space: pre; width: 100%; resize: none;
    outline: none; min-height: 40px; box-sizing: border-box;
  }
  .code-edit-hint {
    font-family: var(--mono); font-size: 10px;
    color: var(--dim); padding: 2px 14px;
  }

  .out {
    font-family: var(--mono); font-size: 13px; line-height: 1.5;
    padding: 6px 14px 6px 16px;
    border-left: 2px solid transparent;
    white-space: pre-wrap; word-break: break-word; color: #333;
  }
  .out.stream { color: #444; }
  .out.result { color: var(--ok); border-left-color: var(--ok); }
  .out.error { color: var(--err); border-left-color: var(--err); background: #fdf0ef; }
  .out.html-out { color: var(--text); }
  .out.html-out table { border-collapse: collapse; margin: 4px 0; }
  .out.html-out td, .out.html-out th {
    border-bottom: 1px solid var(--rule); padding: 3px 10px;
    text-align: left; font-size: 13px;
  }
  .no-out { font-size: 12px; color: #ccc; padding: 2px 14px; font-style: italic; }

  .margin {
    position: absolute; right: calc(-1 * var(--margin) - 10px);
    width: var(--margin); top: 0;
    font-family: var(--mono); font-size: 10px; color: var(--margin-note);
    line-height: 1.6; padding-top: 2px;
  }
  .margin .dur { font-weight: 500; }
  .margin .ts { display: block; }
  .margin .st { font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; }
  .margin .st.ok { color: var(--ok); }
  .margin .st.err { color: var(--err); }
  .margin .kern-badge {
    font-size: 9px; padding: 1px 5px; border-radius: 2px;
    background: #eee; color: #666; display: inline-block;
  }

  .empty-state { text-align: center; padding: 80px 0; color: var(--dim); }
  .empty-state p { font-style: italic; margin-bottom: 16px; }
  .empty-state code {
    font-family: var(--mono); font-size: 12px;
    background: var(--code-bg); padding: 8px 16px;
    display: inline-block; border-radius: 3px;
    color: var(--text); text-align: left;
  }

  .end-rule { border: none; border-top: 1px solid var(--rule); margin-top: 40px; }

  /* ── Input bar ─────────────────────────────────────────────── */
  .input-bar {
    position: fixed; bottom: 0; left: 0; right: 0;
    background: var(--bg); border-top: 1px solid var(--rule);
    padding: 10px 20px 12px;
    z-index: 50;
    display: flex; align-items: flex-end; gap: 0;
    max-width: calc(var(--measure) + var(--margin) + 100px);
    margin: 0 auto;
  }
  .input-wrap {
    flex: 1; position: relative;
    border: 1px solid var(--rule); border-radius: 4px;
    background: var(--code-bg);
    display: flex; flex-direction: column;
  }
  .input-wrap:focus-within { border-color: var(--accent); }
  .input-kern {
    font-family: var(--mono); font-size: 10px;
    color: var(--dim); padding: 4px 10px 0;
    cursor: pointer; user-select: none;
    display: flex; align-items: center; gap: 4px;
  }
  .input-kern:hover { color: var(--text); }
  .input-kern .dot {
    width: 6px; height: 6px; border-radius: 50%;
    display: inline-block;
  }
  .input-kern .dot.haskell { background: var(--haskell); }
  .input-kern .dot.python { background: var(--python); }
  .input-kern .dot.elixir { background: var(--elixir); }
  .input-kern .dot.clojure { background: var(--clojure); }
  .input-kern .dot.clojurescript { background: var(--clojurescript); }
  #codeInput {
    font-family: var(--mono); font-size: 13px; line-height: 1.5;
    background: transparent; color: var(--text);
    border: none; outline: none; resize: none;
    padding: 6px 10px 8px; width: 100%;
    min-height: 36px; max-height: 200px;
  }
  .input-hint {
    font-family: var(--mono); font-size: 10px;
    color: #bbb; padding: 0 10px 4px;
    text-align: right;
  }

  @media (max-width: 1000px) {
    .margin { position: static; width: auto; padding: 2px 14px 4px; display: flex; gap: 12px; }
    .margin .ts { display: inline; }
    .cell-num { position: static; width: auto; text-align: left; margin-bottom: 2px; }
    .cell { padding-left: 0; }
    .input-bar { max-width: 100%; }
  }
</style>
</head>
<body>
<div class="page" style="padding-left: 60px;">
  <div class="title"><span>&lambda;</span> LineageQ</div>
  <div class="subtitle">Multi-kernel REPL. A record of computation.</div>
  <div class="meta-bar">
    <div class="pulse" id="pulse"></div>
    <span id="status">connecting...</span>
    <div class="kernel-tabs" id="kernelTabs"></div>
    <span class="kern-status" id="kernStatus"><span class="sdot checking" id="kernDot"></span><span id="kernStatusText">...</span></span>
    <button class="restart-btn" onclick="restartKernel()" title="Restart kernel (keep log)">restart</button>
    <div class="meta-right">
      <span id="count"></span>
      <button class="action-btn save" onclick="openSaveModal()">save to jupyter</button>
      <button class="action-btn" onclick="resetUI()">reset ui</button>
      <button class="action-btn warn" onclick="resetVars()">reset vars</button>
      <button class="action-btn" onclick="toggleLogs()">logs</button>
    </div>
  </div>
  <div id="cells"></div>
</div>

<!-- Log panel -->
<div class="log-panel" id="logPanel">
  <div class="log-panel-header">
    <div class="log-panel-title"><span class="live-dot"></span> Server Logs</div>
    <div style="display:flex;gap:4px">
      <button onclick="refreshLogs()">refresh</button>
      <button onclick="toggleLogs()">close</button>
    </div>
  </div>
  <div class="log-panel-filters">
    <span class="log-filter active" data-filter="all" onclick="setLogFilter('all',this)">all</span>
    <span class="log-filter" data-filter="err" onclick="setLogFilter('err',this)">errors</span>
    <span class="log-filter" data-filter="kern" onclick="setLogFilter('kern',this)">kernel</span>
    <span class="log-filter" data-filter="req" onclick="setLogFilter('req',this)">requests</span>
  </div>
  <div class="log-panel-body" id="logBody"></div>
  <div class="log-panel-footer">
    <span id="logCount">0 lines</span>
    <span>auto-refresh 3s</span>
  </div>
</div>

<!-- Input bar -->
<div class="input-bar">
  <div class="input-wrap">
    <div class="input-kern" id="inputKern" onclick="cycleKernel()">
      <span class="dot" id="inputDot"></span>
      <span id="inputKernLabel"></span>
    </div>
    <textarea id="codeInput" rows="1" placeholder="Type code here..." spellcheck="false"></textarea>
    <div class="input-hint">shift+enter to run</div>
  </div>
</div>

<!-- Save modal -->
<div class="modal-overlay" id="saveModal">
  <div class="modal">
    <h2>Save session</h2>
    <p>Export as .ipynb notebook to Jupyter.</p>
    <input type="text" id="saveName" placeholder="session name (e.g. tokenizer-v2)" autofocus>
    <div class="range-row">
      <label>from</label>
      <input type="range" id="saveFrom" min="1" max="1" value="1" oninput="updateRangeLabels()">
      <span class="range-val" id="saveFromVal">1</span>
    </div>
    <div class="range-row">
      <label>to</label>
      <input type="range" id="saveTo" min="1" max="1" value="1" oninput="updateRangeLabels()">
      <span class="range-val" id="saveToVal">1</span>
    </div>
    <div class="range-summary" id="rangeSummary">all cells</div>
    <div class="modal-actions">
      <button onclick="closeSaveModal()">cancel</button>
      <button class="primary" onclick="doSave()">save</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>
<div class="new-cells-pill" id="newCellsPill" onclick="scrollToNewCells()"></div>

<script>
// ── State ────────────────────────────────────────────────────────────
let activeKernel = 'haskell';
let lastLen = 0;
const KERNELS = {
  haskell:    {name:'Haskell',  icon:'\u03bb', lang:'haskell'},
  ielixir:    {name:'Elixir',   icon:'\u2756', lang:'elixir'},
  clojure:    {name:'Clojure',  icon:'\u03bb\u0332', lang:'clojure'},
  clojurescript:{name:'ClojureScript', icon:'\u03bbjs', lang:'clojurescript'},
  'python3.13':{name:'Python',  icon:'\u03c0', lang:'python'},
};

// ── Syntax highlighting (basic, multi-lang) ──────────────────────────
const HS_KW = new Set(['module','where','import','qualified','as','hiding',
  'data','type','newtype','class','instance','deriving','let','in','do',
  'case','of','if','then','else','infixl','infixr','infix','forall','pattern']);
const PY_KW = new Set(['def','class','import','from','as','return','if','elif',
  'else','for','while','try','except','finally','with','yield','lambda',
  'pass','break','continue','raise','in','not','and','or','is','True','False','None']);
const EX_KW = new Set(['def','defmodule','defp','do','end','fn','if','else','cond',
  'case','when','with','for','in','raise','rescue','try','catch','after',
  'import','alias','use','require','true','false','nil','and','or','not']);
const CLJ_KW = new Set(['def','defn','defn-','defmacro','defonce','defprotocol','defrecord',
  'deftype','defmulti','defmethod','fn','let','loop','recur','do','if','when',
  'when-let','when-not','cond','condp','case','try','catch','finally','throw',
  'for','doseq','dotimes','while','ns','require','import','use','refer','in-ns',
  'quote','var','deref','atom','swap!','reset!','and','or','not','nil','true','false']);

function highlight(code, lang) {
  const isClj = lang === 'clojure' || lang === 'clojurescript';
  const kws = lang === 'haskell' ? HS_KW : lang === 'python' ? PY_KW : isClj ? CLJ_KW : EX_KW;
  const commentChar = lang === 'haskell' ? '--' : isClj ? ';' : '#';
  let out = '', i = 0;
  while (i < code.length) {
    // Comments
    if (code.slice(i, i + commentChar.length) === commentChar) {
      let end = code.indexOf('\n', i);
      if (end === -1) end = code.length;
      out += '<span class="cmt">' + esc(code.slice(i, end)) + '</span>';
      i = end; continue;
    }
    // Strings (double)
    if (code[i] === '"') {
      let j = i + 1;
      while (j < code.length && code[j] !== '"') { if (code[j] === '\\') j++; j++; }
      j = Math.min(j + 1, code.length);
      out += '<span class="str">' + esc(code.slice(i, j)) + '</span>';
      i = j; continue;
    }
    // Strings (single, python/elixir)
    if (code[i] === "'" && lang !== 'haskell') {
      let j = i + 1;
      while (j < code.length && code[j] !== "'") { if (code[j] === '\\') j++; j++; }
      j = Math.min(j + 1, code.length);
      out += '<span class="str">' + esc(code.slice(i, j)) + '</span>';
      i = j; continue;
    }
    // Haskell char literals
    if (code[i] === "'" && lang === 'haskell' && i+2 < code.length && code[i+1] !== ' ') {
      let j = i+1; if (code[j]==='\\') j++; j++;
      if (j < code.length && code[j] === "'") {
        j++; out += '<span class="str">' + esc(code.slice(i,j)) + '</span>';
        i = j; continue;
      }
    }
    // Numbers
    if (/[0-9]/.test(code[i]) && (i===0 || /[\s([\-+*\/,;{:=]/.test(code[i-1]))) {
      let j = i;
      while (j < code.length && /[0-9.xXa-fA-F_]/.test(code[j])) j++;
      out += '<span class="num">' + esc(code.slice(i,j)) + '</span>';
      i = j; continue;
    }
    // Identifiers
    if (/[a-zA-Z_]/.test(code[i])) {
      let j = i;
      const idRe = isClj ? /[a-zA-Z0-9_'?!\-]/ : /[a-zA-Z0-9_'?!]/;
      while (j < code.length && idRe.test(code[j])) j++;
      const w = code.slice(i,j);
      if (kws.has(w)) out += '<span class="kw">' + esc(w) + '</span>';
      else if (/^[A-Z]/.test(w)) out += '<span class="ty">' + esc(w) + '</span>';
      else out += esc(w);
      i = j; continue;
    }
    // Clojure/ClojureScript keywords
    if (code[i] === ':' && isClj && i+1 < code.length && /[a-zA-Z_]/.test(code[i+1])) {
      let j = i+1;
      while (j < code.length && /[a-zA-Z0-9_?!\-/.]/.test(code[j])) j++;
      out += '<span class="str">' + esc(code.slice(i,j)) + '</span>';
      i = j; continue;
    }
    // Elixir atoms
    if (code[i] === ':' && lang === 'elixir' && i+1 < code.length && /[a-zA-Z_]/.test(code[i+1])) {
      let j = i+1;
      while (j < code.length && /[a-zA-Z0-9_?!]/.test(code[j])) j++;
      out += '<span class="str">' + esc(code.slice(i,j)) + '</span>';
      i = j; continue;
    }
    // Operators
    if (/[+\-*\/<>=!&|$.:@~^\\%]/.test(code[i])) {
      let j = i;
      while (j < code.length && /[+\-*\/<>=!&|$.:@~^\\%]/.test(code[j])) j++;
      out += '<span class="op">' + esc(code.slice(i,j)) + '</span>';
      i = j; continue;
    }
    out += esc(code[i]); i++;
  }
  return out;
}

function esc(s) { const d=document.createElement('div'); d.textContent=s; return d.innerHTML; }

function codeWithLines(code, lang) {
  const h = highlight(code, lang).split('\n');
  return h.map((line,i) => '<span class="ln">'+(i+1)+'</span>'+line).join('\n');
}

// ── Kernel tabs ──────────────────────────────────────────────────────
function renderTabs() {
  const c = document.getElementById('kernelTabs');
  let html = '';
  for (const [k,v] of Object.entries(KERNELS)) {
    const cls = k === activeKernel ? 'ktab active' : 'ktab';
    html += '<div class="'+cls+'" onclick="switchKernel(\''+k+'\')">'
      + v.icon + ' ' + v.name + '</div>';
  }
  c.innerHTML = html;
}

async function switchKernel(name) {
  activeKernel = name;
  lastLen = -1;  // force re-render
  renderTabs();
  updateInputKern();
  await fetch('/kernel/' + name, {method:'POST'});
  poll();
  pollKernelStatus();
}

// ── Save modal ───────────────────────────────────────────────────────
function openSaveModal() {
  const ts = new Date().toISOString().slice(0,16).replace(/[T:]/g,'-');
  document.getElementById('saveName').value = activeKernel + '-' + ts;
  // Set range sliders to match current cell count
  const total = lastLen || 1;
  const fromEl = document.getElementById('saveFrom');
  const toEl = document.getElementById('saveTo');
  fromEl.min = 1; fromEl.max = total; fromEl.value = 1;
  toEl.min = 1; toEl.max = total; toEl.value = total;
  updateRangeLabels();
  document.getElementById('saveModal').classList.add('open');
  setTimeout(() => document.getElementById('saveName').select(), 50);
}
function updateRangeLabels() {
  const fromEl = document.getElementById('saveFrom');
  const toEl = document.getElementById('saveTo');
  let from = parseInt(fromEl.value), to = parseInt(toEl.value);
  // Clamp: from <= to
  if (from > to) { fromEl.value = to; from = to; }
  document.getElementById('saveFromVal').textContent = from;
  document.getElementById('saveToVal').textContent = to;
  const total = parseInt(toEl.max);
  const count = to - from + 1;
  const summary = (from === 1 && to === total)
    ? 'all ' + total + ' cells'
    : count + ' of ' + total + ' cells ('+from+'\u2013'+to+')';
  document.getElementById('rangeSummary').textContent = summary;
}
function closeSaveModal() {
  document.getElementById('saveModal').classList.remove('open');
}
async function doSave() {
  const name = document.getElementById('saveName').value.trim();
  const from_idx = parseInt(document.getElementById('saveFrom').value);
  const to_idx = parseInt(document.getElementById('saveTo').value);
  closeSaveModal();
  try {
    const r = await fetch('/save', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({name, kernel: activeKernel, clear: false, from_idx, to_idx})
    });
    const d = await r.json();
    if (d.saved) {
      const rangeNote = d.range ? ' (cells '+d.range[0]+'\u2013'+d.range[1]+')' : '';
      toast('Saved ' + d.saved + rangeNote);
      lastLen = -1;
      poll();
      if (d.jupyter_url) window.open(d.jupyter_url, '_blank');
    } else {
      toast(d.error || 'Nothing to save');
    }
  } catch(e) { toast('Save failed'); }
}
function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2500);
}

// ── Reset UI (clear log, keep vars) ──────────────────────────────────
async function resetUI() {
  try {
    const r = await fetch('/clear?kernel=' + activeKernel, {method:'POST'});
    const d = await r.json();
    toast('UI cleared — variables preserved');
    lastLen = -1;
    poll();
  } catch(e) { toast('Clear failed'); }
}

// ── Reset Vars (restart kernel, lose everything) ─────────────────────
async function resetVars() {
  if (!confirm('Restart ' + activeKernel + ' kernel? All variables will be lost.')) return;
  try {
    const r = await fetch('/reset?kernel=' + activeKernel, {method:'POST'});
    const d = await r.json();
    toast('Kernel restarted — all variables cleared');
    lastLen = -1;
    poll();
  } catch(e) { toast('Reset failed'); }
}

// ── Kernel status & restart ───────────────────────────────────────────
async function pollKernelStatus() {
  try {
    const r = await fetch('/kernel/status/' + activeKernel);
    const d = await r.json();
    const dot = document.getElementById('kernDot');
    const txt = document.getElementById('kernStatusText');
    dot.className = 'sdot ' + d.status;
    txt.textContent = d.status;
  } catch(e) {
    document.getElementById('kernDot').className = 'sdot stopped';
    document.getElementById('kernStatusText').textContent = 'offline';
  }
}

async function restartKernel() {
  document.getElementById('kernDot').className = 'sdot checking';
  document.getElementById('kernStatusText').textContent = 'restarting...';
  try {
    const r = await fetch('/restart?kernel=' + activeKernel, {method:'POST'});
    const d = await r.json();
    if (d.error) { toast('Restart failed: ' + d.error); }
    else { toast('Kernel restarted \u2014 log preserved'); }
  } catch(e) { toast('Restart failed'); }
  pollKernelStatus();
}

// ── Global keydown: cell navigation + modal ──────────────────────────
document.addEventListener('keydown', e => {
  const modal = document.getElementById('saveModal');
  if (modal.classList.contains('open')) {
    if (e.key === 'Enter') doSave();
    if (e.key === 'Escape') closeSaveModal();
    return;
  }

  // Skip if focused on input bar textarea
  if (document.activeElement === document.getElementById('codeInput')) return;

  const cells = getCells();
  if (!cells.length) return;

  // Shift+Enter: run current cell (in both normal and insert mode)
  if (e.key === 'Enter' && e.shiftKey) {
    e.preventDefault();
    if (selectedIdx >= 0) runCell(selectedIdx);
    return;
  }

  // In insert mode, let the textarea handle everything except Shift+Enter (above) and Escape
  if (insertIdx >= 0) {
    if (e.key === 'Escape') { e.preventDefault(); exitInsert(insertIdx); return; }
    if (e.key === 'Tab') {
      e.preventDefault();
      const ta = cells[insertIdx].querySelector('.code-edit');
      if (ta) {
        const s = ta.selectionStart, end = ta.selectionEnd;
        ta.value = ta.value.substring(0, s) + '  ' + ta.value.substring(end);
        ta.selectionStart = ta.selectionEnd = s + 2;
      }
      return;
    }
    return;  // let textarea handle normal typing
  }

  // Normal mode keys
  if (e.key === 'Enter') {
    e.preventDefault();
    if (selectedIdx >= 0) enterInsert(selectedIdx);
    return;
  }
  if (e.key === 'ArrowDown' || e.key === 'j') {
    e.preventDefault();
    selectCell(selectedIdx < 0 ? 0 : Math.min(selectedIdx + 1, cells.length - 1));
    return;
  }
  if (e.key === 'ArrowUp' || e.key === 'k') {
    e.preventDefault();
    selectCell(selectedIdx < 0 ? cells.length - 1 : Math.max(selectedIdx - 1, 0));
    return;
  }
  if (e.key === 'Escape') {
    // Deselect
    cells.forEach(c => c.classList.remove('selected'));
    selectedIdx = -1;
    return;
  }
});

// ── Input bar ────────────────────────────────────────────────────────
function updateInputKern() {
  const info = KERNELS[activeKernel] || {name:'?',icon:'?',lang:'haskell'};
  document.getElementById('inputDot').className = 'dot ' + info.lang;
  document.getElementById('inputKernLabel').textContent = info.icon + ' ' + info.name.toLowerCase();
}

function cycleKernel() {
  const names = Object.keys(KERNELS);
  const idx = names.indexOf(activeKernel);
  const next = names[(idx + 1) % names.length];
  switchKernel(next);
}

const codeInput = document.getElementById('codeInput');

// Auto-resize textarea
codeInput.addEventListener('input', () => {
  codeInput.style.height = 'auto';
  codeInput.style.height = Math.min(codeInput.scrollHeight, 200) + 'px';
});

// Tab inserts 2 spaces
codeInput.addEventListener('keydown', e => {
  if (e.key === 'Tab') {
    e.preventDefault();
    const s = codeInput.selectionStart, end = codeInput.selectionEnd;
    codeInput.value = codeInput.value.substring(0, s) + '  ' + codeInput.value.substring(end);
    codeInput.selectionStart = codeInput.selectionEnd = s + 2;
    return;
  }
  // Shift+Enter or Cmd+Enter submits
  if (e.key === 'Enter' && (e.shiftKey || e.metaKey)) {
    e.preventDefault();
    submitCode();
    return;
  }
});

function appendCellDOM(entry) {
  const c = document.getElementById('cells');
  const info = KERNELS[activeKernel] || {lang:'haskell',icon:'?'};
  const lang = (KERNELS[entry.kernel]||info).lang;
  const cells = getCells();
  const idx = cells.length;  // new cell index

  // Remove end-rule if present so we can append before it
  const endRule = c.querySelector('.end-rule');

  const cellDiv = document.createElement('div');
  cellDiv.className = 'cell';
  cellDiv.setAttribute('data-idx', idx);
  cellDiv.setAttribute('onclick', 'selectCell('+idx+')');
  cellDiv.setAttribute('ondblclick', 'enterInsert('+idx+')');

  const escaped = entry.code.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  cellDiv.innerHTML = '<span class="cell-num">'+(idx+1)+'</span>'
    + '<div class="margin">'
    + '<span class="st '+(entry.status==='ok'?'ok':'err')+'">'+esc(entry.status)+'</span> '
    + '<span class="dur">'+entry.duration_ms+' ms</span>'
    + '<span class="ts">'+esc(entry.timestamp)+'</span></div>'
    + '<div class="code '+lang+'" data-raw="'+escaped+'" data-kernel="'+esc(entry.kernel)+'">'+codeWithLines(entry.code, lang)+'</div>'
    + '<div class="code-edit-wrap"><textarea class="code-edit" spellcheck="false"></textarea>'
    + '<div class="code-edit-hint">shift+enter run \u00b7 escape cancel</div></div>';

  // Outputs
  if (entry.outputs && entry.outputs.length) {
    entry.outputs.forEach(o => {
      const div = document.createElement('div');
      if (o.type==='stream') { div.className='out stream'; div.textContent=o.text; }
      else if (o.type==='plain') { div.className='out result'; div.textContent=o.text; }
      else if (o.type==='html') {
        div.className='out html-out';
        const shadow = div.attachShadow({mode:'open'});
        shadow.innerHTML = o.html;
      }
      else if (o.type==='error') { div.className='out error'; div.textContent=o.traceback; }
      else { div.className='out stream'; div.textContent=JSON.stringify(o.data); }
      cellDiv.appendChild(div);
    });
  } else {
    const nd = document.createElement('div');
    nd.className = 'no-out'; nd.innerHTML = '&mdash;';
    cellDiv.appendChild(nd);
  }

  // Wire textarea auto-resize
  const ta = cellDiv.querySelector('.code-edit');
  if (ta) ta.addEventListener('input', () => { ta.style.height='auto'; ta.style.height=ta.scrollHeight+'px'; });

  if (endRule) c.insertBefore(cellDiv, endRule);
  else c.appendChild(cellDiv);

  // Add end-rule if it was missing (first cell)
  if (!endRule) { const hr = document.createElement('hr'); hr.className='end-rule'; c.appendChild(hr); }

  // Remove empty state if present
  const empty = c.querySelector('.empty-state');
  if (empty) empty.remove();

  lastLen = idx + 1;
  document.getElementById('count').textContent = lastLen + ' cell' + (lastLen !== 1 ? 's' : '');
  return cellDiv;
}

async function submitCode() {
  const code = codeInput.value;
  if (!code.trim()) return;
  codeInput.value = '';
  codeInput.style.height = 'auto';
  try {
    const r = await fetch('/execute', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code, kernel: activeKernel})
    });
    const d = await r.json();
    if (!r.ok) {
      toast((d && d.error) || 'Execution failed (HTTP ' + r.status + ')');
      return;
    }
    // Append cell in-place
    _skipSSE++;  // suppress SSE re-render for our own action
    appendCellDOM({code, kernel: activeKernel, status: d.status, duration_ms: d.duration_ms,
      timestamp: new Date().toISOString().slice(0,19), outputs: d.outputs});
    // Show pill if not near bottom, else scroll naturally
    const nearBottom = (window.innerHeight + window.scrollY) >= document.body.scrollHeight - 200;
    if (!nearBottom) showNewCellsPill(lastLen);
  } catch(e) { toast('Network error: ' + e.message); }
}

// ── Vim-style cell modes (normal / insert) ───────────────────────────
let selectedIdx = -1;   // -1 = nothing selected
let insertIdx = -1;     // -1 = not in insert mode
let _skipSSE = 0;       // counter: skip next N SSE-triggered re-renders

function getCells() { return document.querySelectorAll('#cells .cell'); }

function selectCell(idx) {
  if (insertIdx >= 0) exitInsert(insertIdx);
  const cells = getCells();
  if (idx < 0 || idx >= cells.length) return;
  // Remove old selection
  cells.forEach(c => c.classList.remove('selected'));
  selectedIdx = idx;
  cells[idx].classList.add('selected');
  cells[idx].scrollIntoView({block:'nearest', behavior:'smooth'});
}

function enterInsert(idx) {
  const cells = getCells();
  if (idx < 0 || idx >= cells.length) return;
  const cell = cells[idx];
  insertIdx = idx;
  cell.classList.add('insert');
  const ta = cell.querySelector('.code-edit');
  if (ta) {
    const raw = cell.querySelector('.code').getAttribute('data-raw');
    ta.value = raw;
    ta.style.height = 'auto';
    ta.style.height = Math.max(ta.scrollHeight, 40) + 'px';
    ta.focus();
    ta.setSelectionRange(ta.value.length, ta.value.length);
  }
}

function exitInsert(idx) {
  const cells = getCells();
  if (idx < 0 || idx >= cells.length) return;
  const cell = cells[idx];
  cell.classList.remove('insert');
  insertIdx = -1;
}

function showCellError(cell, msg) {
  const prev = cell.querySelector('.out.inline-err');
  if (prev) prev.remove();
  const div = document.createElement('div');
  div.className = 'out error inline-err';
  div.textContent = msg;
  cell.appendChild(div);
}

function updateCellInPlace(cell, entry) {
  const info = KERNELS[activeKernel] || {lang:'haskell',icon:'?'};
  const lang = (KERNELS[entry.kernel]||info).lang;

  // Update code div
  const codeDiv = cell.querySelector('.code');
  const escaped = entry.code.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  codeDiv.setAttribute('data-raw', entry.code);
  codeDiv.setAttribute('data-kernel', entry.kernel);
  codeDiv.className = 'code ' + lang;
  codeDiv.innerHTML = codeWithLines(entry.code, lang);

  // Update margin
  const margin = cell.querySelector('.margin');
  if (margin) {
    margin.innerHTML = '<span class="st '+(entry.status==='ok'?'ok':'err')+'">'+esc(entry.status)+'</span> '
      + '<span class="dur">'+entry.duration_ms+' ms</span>'
      + '<span class="ts">'+esc(entry.timestamp)+'</span>';
  }

  // Remove old outputs
  cell.querySelectorAll('.out, .no-out, .inline-err').forEach(el => el.remove());

  // Add new outputs
  if (entry.outputs && entry.outputs.length) {
    entry.outputs.forEach(o => {
      const div = document.createElement('div');
      if (o.type==='stream') { div.className='out stream'; div.textContent=o.text; }
      else if (o.type==='plain') { div.className='out result'; div.textContent=o.text; }
      else if (o.type==='html') {
        div.className='out html-out';
        const shadow = div.attachShadow({mode:'open'});
        shadow.innerHTML = o.html;
      }
      else if (o.type==='error') { div.className='out error'; div.textContent=o.traceback; }
      else { div.className='out stream'; div.textContent=JSON.stringify(o.data); }
      cell.appendChild(div);
    });
  } else {
    const nd = document.createElement('div');
    nd.className = 'no-out';
    nd.innerHTML = '&mdash;';
    cell.appendChild(nd);
  }
}

async function runCell(idx) {
  const cells = getCells();
  if (idx < 0 || idx >= cells.length) return;
  const cell = cells[idx];
  const codeDiv = cell.querySelector('.code');
  const kernel = codeDiv.getAttribute('data-kernel');
  let code;

  // If in insert mode, grab textarea value
  if (insertIdx === idx) {
    const ta = cell.querySelector('.code-edit');
    code = ta ? ta.value : codeDiv.getAttribute('data-raw');
    exitInsert(idx);
  } else {
    code = codeDiv.getAttribute('data-raw');
  }
  if (!code.trim()) return;

  try {
    const r = await fetch('/rerun', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code, kernel, index: idx})
    });
    if (!r.ok) {
      const d = await r.json().catch(() => null);
      showCellError(cell, (d && d.error) || 'Re-run failed (HTTP ' + r.status + ')');
      return;
    }
    const d = await r.json();
    _skipSSE++;  // suppress SSE re-render for our own action
    // Update just this cell in-place
    updateCellInPlace(cell, {code, kernel, status: d.status, duration_ms: d.duration_ms,
      timestamp: new Date().toISOString().slice(0,19), outputs: d.outputs});
    // Move to next cell
    const next = Math.min(idx + 1, cells.length - 1);
    selectCell(next);
  } catch(e) {
    showCellError(cell, 'Network error: ' + e.message);
  }
}

// ── Polling & SSE ────────────────────────────────────────────────────
async function poll() {
  try {
    const r = await fetch('/log?kernel=' + activeKernel);
    const log = await r.json();
    document.getElementById('pulse').className = 'pulse';
    document.getElementById('status').textContent = activeKernel + ' connected';
    document.getElementById('count').textContent = log.length
      ? log.length + ' cell' + (log.length !== 1 ? 's' : '') : '';
    if (log.length !== lastLen) {
      const isNew = log.length > lastLen;
      lastLen = log.length;
      render(log, isNew);
    }
  } catch(e) {
    document.getElementById('pulse').className = 'pulse off';
    document.getElementById('status').textContent = 'disconnected';
  }
}

// SSE: listen for new cells pushed from server
let evtSource = null;
function connectSSE() {
  if (evtSource) { evtSource.close(); }
  evtSource = new EventSource('/stream');
  evtSource.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data);
      if (msg.type === 'connected') return;
      // Cell event — if it's for the active kernel, re-fetch log
      if (msg.kernel === activeKernel) {
        if (_skipSSE > 0) { _skipSSE--; return; }
        lastLen = -1;  // force re-render
        poll();
      }
    } catch(e) {}
  };
  evtSource.onerror = () => {
    document.getElementById('pulse').className = 'pulse off';
    document.getElementById('status').textContent = 'reconnecting...';
  };
}

function render(log, scrollToEnd) {
  const c = document.getElementById('cells');
  const info = KERNELS[activeKernel] || {lang:'haskell',icon:'?'};
  if (!log.length) {
    c.innerHTML = '<div class="empty-state"><p>Awaiting input.</p>'
      + '<code>curl -X POST :5111/execute -d \'{"code":"1+1","kernel":"'+activeKernel+'"}\'</code></div>';
    return;
  }
  let html = '';
  const shadowHtmls = [];  // collect HTML outputs for shadow DOM
  log.forEach((e, i) => {
    const lang = (KERNELS[e.kernel]||info).lang;
    const selClass = i === selectedIdx ? ' selected' : '';
    html += '<div class="cell'+selClass+'" data-idx="'+i+'" onclick="selectCell('+i+')" ondblclick="enterInsert('+i+')">';
    html += '<span class="cell-num">'+(i+1)+'</span>';
    html += '<div class="margin">'
      + '<span class="st '+(e.status==='ok'?'ok':'err')+'">'+esc(e.status)+'</span> '
      + '<span class="dur">'+e.duration_ms+' ms</span>'
      + '<span class="ts">'+esc(e.timestamp)+'</span>'
      + '</div>';
    const escaped = e.code.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    html += '<div class="code '+lang+'" data-raw="'+escaped+'" data-kernel="'+esc(e.kernel)+'">'+codeWithLines(e.code, lang)+'</div>';
    html += '<div class="code-edit-wrap"><textarea class="code-edit" spellcheck="false"></textarea>';
    html += '<div class="code-edit-hint">shift+enter run \u00b7 escape cancel</div></div>';
    if (e.outputs && e.outputs.length) {
      e.outputs.forEach(o => {
        if (o.type==='stream') html += '<div class="out stream">'+esc(o.text)+'</div>';
        else if (o.type==='plain') html += '<div class="out result">'+esc(o.text)+'</div>';
        else if (o.type==='html') {
          html += '<div class="out html-out" data-shadow-html="'+shadowHtmls.length+'"></div>';
          shadowHtmls.push(o.html);
        }
        else if (o.type==='error') html += '<div class="out error">'+esc(o.traceback)+'</div>';
        else html += '<div class="out stream">'+esc(JSON.stringify(o.data))+'</div>';
      });
    } else {
      html += '<div class="no-out">&mdash;</div>';
    }
    html += '</div>';
  });
  html += '<hr class="end-rule">';
  c.innerHTML = html;
  // Attach Shadow DOM for HTML outputs (isolates external CSS)
  c.querySelectorAll('[data-shadow-html]').forEach(el => {
    const idx = parseInt(el.getAttribute('data-shadow-html'));
    const shadow = el.attachShadow({mode:'open'});
    shadow.innerHTML = shadowHtmls[idx];
  });
  // Wire up textarea auto-resize
  c.querySelectorAll('.code-edit').forEach(ta => {
    ta.addEventListener('input', () => { ta.style.height = 'auto'; ta.style.height = ta.scrollHeight + 'px'; });
  });
  if (scrollToEnd) showNewCellsPill(log.length);
}

// ── New cells notification ────────────────────────────────────────────
let _pillTimer = null;

function showNewCellsPill(totalCells) {
  // If user is already near the bottom, don't show — just scroll
  const nearBottom = (window.innerHeight + window.scrollY) >= document.body.scrollHeight - 150;
  if (nearBottom) {
    window.scrollTo({top: document.body.scrollHeight, behavior: 'smooth'});
    return;
  }
  const pill = document.getElementById('newCellsPill');
  pill.textContent = '\u2193 new cell (' + totalCells + ' total)';
  pill.classList.add('show');
  if (_pillTimer) clearTimeout(_pillTimer);
  _pillTimer = setTimeout(() => pill.classList.remove('show'), 5000);
}

function scrollToNewCells() {
  const pill = document.getElementById('newCellsPill');
  pill.classList.remove('show');
  window.scrollTo({top: document.body.scrollHeight, behavior: 'smooth'});
}

// ── Log panel ─────────────────────────────────────────────────────────
let logOpen = false;
let logTimer = null;
let logFilter = 'all';

function toggleLogs() {
  logOpen = !logOpen;
  document.getElementById('logPanel').classList.toggle('open', logOpen);
  if (logOpen) {
    refreshLogs();
    logTimer = setInterval(refreshLogs, 3000);
  } else if (logTimer) {
    clearInterval(logTimer);
    logTimer = null;
  }
}

function setLogFilter(f, el) {
  logFilter = f;
  document.querySelectorAll('.log-filter').forEach(b => b.classList.remove('active'));
  el.classList.add('active');
  applyLogFilter();
}

function applyLogFilter() {
  document.querySelectorAll('#logBody .log-line').forEach(el => {
    if (logFilter === 'all') { el.classList.remove('hidden'); return; }
    const tags = el.dataset.tags || '';
    el.classList.toggle('hidden', !tags.includes(logFilter));
  });
}

function formatLogLine(line) {
  let cls = 'log-line';
  let tags = [];

  const isErr = /\[!\]|error|ERR|500|failed|died|crash/i.test(line);
  const isWarn = /warn|timeout/i.test(line);
  const isKern = /kernel|Starting|ready|Restored|nREPL|restarting|recreat/i.test(line);
  const isReq = /\b(GET|POST|PUT|DELETE)\b/.test(line);

  if (isErr) { cls += ' err'; tags.push('err'); }
  else if (isWarn) { cls += ' warn'; tags.push('err'); }
  if (isKern) { cls += (isErr||isWarn ? '' : ' kern'); tags.push('kern'); }
  if (isReq) tags.push('req');

  // Parse timestamp
  let html = esc(line);
  const tsMatch = line.match(/^\[(\d{2}:\d{2}:\d{2})\]\s*/);
  if (tsMatch) {
    const rest = line.slice(tsMatch[0].length);
    html = '<span class="log-ts">' + tsMatch[1] + '</span>' + formatLogContent(rest);
  }

  return '<div class="'+cls+'" data-tags="'+tags.join(' ')+'">'+html+'</div>';
}

function formatLogContent(text) {
  // Highlight HTTP methods and status codes
  let s = esc(text);
  s = s.replace(/\b(GET|POST|PUT|DELETE)\b/g, (m) => {
    const lc = m.toLowerCase();
    return '<span class="log-method '+lc+'">'+m+'</span>';
  });
  s = s.replace(/\"\s+(\d{3})\s/g, (m, code) => {
    const n = parseInt(code);
    const cls = n < 300 ? 's2xx' : n < 500 ? 's4xx' : 's5xx';
    return '" <span class="log-status '+cls+'">'+code+'</span> ';
  });
  return s;
}

async function refreshLogs() {
  try {
    const r = await fetch('/server/logs?n=200');
    const d = await r.json();
    const body = document.getElementById('logBody');
    const wasAtBottom = body.scrollTop + body.clientHeight >= body.scrollHeight - 20;
    body.innerHTML = d.lines.map(formatLogLine).join('');
    document.getElementById('logCount').textContent = d.count + ' lines';
    applyLogFilter();
    if (wasAtBottom) body.scrollTop = body.scrollHeight;
  } catch(e) {}
}

renderTabs();
updateInputKern();
connectSSE();
pollKernelStatus();
setInterval(poll, 5000);  // slow fallback poll (SSE handles real-time)
setInterval(pollKernelStatus, 10000);  // check kernel health
poll();
</script>
</body>
</html>
"""

# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    start_kernel("haskell")
    print("[*] API server at http://localhost:5111")
    print("[*] HTML view   http://localhost:5111/")
    print("[*] Kernels:    haskell (default), python3.13, ielixir, clojure, clojurescript")
    print("[*] Save:       POST /save {\"name\":\"my-session\"}")
    print("[*] Switch:     POST /kernel/python3.13")
    app.run(host="127.0.0.1", port=5111, debug=False)
