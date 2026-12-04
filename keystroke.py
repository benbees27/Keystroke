"""Keystroke: a typing trainer that uses real code from your own projects and maps the keys you miss.

python keystroke.py [folder]       collect snippets from folder (default: Programming Stuff), open http://127.0.0.1:8704
python keystroke.py --selfcheck
Your sessions and per-key misses are saved in stats.json.
"""
import argparse
import json
import os
import random
import re
import textwrap
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).parent
PORT = 8704
STATS = ROOT / "stats.json"
LANGS = {".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
         ".rs": "Rust", ".go": "Go", ".gd": "GDScript", ".lua": "Lua", ".cs": "C#"}
SKIP = {"node_modules", ".git", ".venv", "venv", "__pycache__", "target", "dist", "build", "rea", "vendor", "site-packages"}
START = re.compile(r"^\s*(async\s+)?(def|class|function|fn|pub fn|func|local function|export function|const \w+ = \()\b")


def blocks(text):
    """Yield code blocks that start at a def/function line and end where the indentation returns."""
    lines = [l.rstrip().replace("\t", "    ") for l in text.splitlines()]
    for i, line in enumerate(lines):
        if not START.match(line):
            continue
        indent = len(line) - len(line.lstrip())
        block = [line]
        for nxt in lines[i + 1:i + 16]:
            if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                if nxt.strip() in ("}", "};", "end", "})", "});"):
                    block.append(nxt)
                break
            block.append(nxt)
        while block and not block[-1].strip():
            block.pop()
        yield textwrap.dedent("\n".join(block))


def good(code):
    lines = code.split("\n")
    return (4 <= len(lines) <= 14 and 100 <= len(code) <= 620 and code.isascii() and all(len(l) <= 88 for l in lines)
            and "\n\n\n" not in code and not re.search(r"[A-Za-z0-9+/]{40,}", code))  # skip base64 blobs and keys


def harvest(folder, max_files=4000):
    out, seen = [], 0
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        for n in names:
            p = Path(dirpath, n)
            lang = LANGS.get(p.suffix.lower())
            if not lang or p.stat().st_size > 200_000 or ".min." in n:
                continue
            seen += 1
            if seen > max_files:
                return out
            try:
                text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            rel = p.relative_to(folder).as_posix()
            out += [{"code": c, "file": rel, "lang": lang} for c in blocks(text) if good(c)]
    return out


def load_stats():
    return json.loads(STATS.read_text()) if STATS.exists() else {"sessions": [], "keys": {}}


def record(stats, r):
    """Add one finished run: {wpm, acc, file, lang, chars, keys: {key: [typed, missed]}}."""
    stats["sessions"].append({"t": int(time.time()), **{k: r[k] for k in ("wpm", "acc", "file", "lang", "chars")}})
    stats["sessions"] = stats["sessions"][-500:]
    for k, (typed, missed) in r["keys"].items():
        if len(k) > 6:
            continue  # only real key names
        cur = stats["keys"].setdefault(k, [0, 0])
        cur[0] += int(typed)
        cur[1] += int(missed)
    return stats


SNIPPETS, FOLDER = [], ""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def allowed(self):
        port = self.server.server_port
        if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.send(403, {"error": "unexpected host"})  # blocks DNS-rebinding pages from reading your code

    def do_GET(self):
        if not self.allowed():
            return
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            return self.send(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/snippet":
            pool = [s for s in SNIPPETS if q.get("lang", "All") in ("All", s["lang"])] or SNIPPETS
            if not pool:
                return self.send(404, {"error": f"No snippets found in {FOLDER}"})
            return self.send(200, random.choice(pool))
        if u.path == "/api/stats":
            langs = sorted({s["lang"] for s in SNIPPETS}, key=lambda l: -sum(s["lang"] == l for s in SNIPPETS))
            return self.send(200, {**load_stats(), "langs": langs, "snippets": len(SNIPPETS), "folder": FOLDER})
        self.send(404, {"error": "Not found"})

    def do_POST(self):
        if not self.allowed():
            return
        if self.path != "/api/result" or self.headers.get("Content-Type") != "application/json":
            return self.send(400, {"error": "Bad request"})
        r = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        stats = record(load_stats(), r)
        STATS.write_text(json.dumps(stats))
        self.send(200, stats)


def selfcheck():
    src = '''import os

def add(a, b):
    """Add two numbers."""
    total = a + b
    if total < 0:
        return 0
    return total

x = 1
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y
'''
    got = list(blocks(src))
    assert got[0].startswith("def add(a, b):") and got[0].endswith("return total") and "x = 1" not in got[0], got[0]
    assert any(b.startswith("class Point:") and b.endswith("self.y = y") for b in got)
    js = "function hello(name) {\n  const msg = `hi ${name}`;\n  console.log(msg);\n  return msg.length;\n}\nhello('a');"
    assert list(blocks(js))[0].endswith("}"), list(blocks(js))
    assert good(got[0]) and not good("def f():\n    pass") and not good("def f():\n    k = '" + "A" * 50 + "'\n    return k\n    # x\n")
    s = record({"sessions": [], "keys": {}}, {"wpm": 50, "acc": 0.9, "file": "a.py", "lang": "Python", "chars": 200,
                                             "keys": {"a": [10, 2], "Enter": [3, 0], "x" * 40: [1, 1]}})
    s = record(s, {"wpm": 60, "acc": 1, "file": "b.py", "lang": "Python", "chars": 100, "keys": {"a": [5, 1]}})
    assert s["keys"] == {"a": [15, 3], "Enter": [3, 0]} and len(s["sessions"]) == 2, s
    print("selfcheck passed")


def main():
    global SNIPPETS, FOLDER
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default=str(ROOT.parent))
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        return selfcheck()
    FOLDER = str(Path(a.folder).resolve())
    SNIPPETS = harvest(FOLDER)
    url = f"http://127.0.0.1:{a.port}"
    print(f"{len(SNIPPETS)} snippets from {FOLDER}. Keystroke on {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
