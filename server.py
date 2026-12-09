#!/usr/bin/env python3
"""More Sort: watch a folder's videos in a grid; keep, trash or reveal each one.

Kept videos move to <folder>/keep/, which is skipped when listing.

Run:  python3 server.py [folder]   or open "More Sort.app".
Opens the browser. Quits by itself ~2 min after the last tab closes, or via the Quit button.
"""
import json, os, re, secrets, shutil, subprocess, sys, threading, time, urllib.request, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

PORT = 47823  # fixed, so the browser remembers settings (layout) between runs
IDLE_LIMIT = 120  # seconds without a check-in from any open tab before the server quits
last_seen = time.monotonic()
MIME = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
        ".mkv": "video/x-matroska", ".avi": "video/x-msvideo", ".ogv": "video/ogg"}
KEEP = "keep"  # subfolder of the chosen folder that kept videos move into
TOKEN = secrets.token_urlsafe(16)
folder = None  # the chosen folder (absolute path)
LAST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "last_folder.txt")


def set_folder(path):
    """Use this folder now and remember it for the next start."""
    global folder
    folder = os.path.realpath(path)
    try:
        with open(LAST_FILE, "w") as f:
            f.write(folder)
    except OSError:
        pass  # remembering is a convenience; never block reviewing over it


def last_folder():
    """The folder chosen last time, if it still exists."""
    try:
        p = open(LAST_FILE).read().strip()
    except OSError:
        return None
    return p if p and os.path.isdir(p) else None


def osa(script, *args):
    return subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True)


def list_videos():
    """Videos in the chosen folder and all its subfolders, as paths relative to it (e.g. 'Trip/clip.mp4')."""
    if not folder:
        return []
    out = []
    for root, dirs, files in os.walk(folder):
        # skip hidden folders, and the top-level keep folder (already reviewed)
        dirs[:] = [d for d in dirs if not d.startswith(".") and not (root == folder and d == KEEP)]
        out += [os.path.relpath(os.path.join(root, f), folder) for f in files
                if not f.startswith(".") and os.path.splitext(f)[1].lower() in MIME]
    return sorted(out, key=str.lower)


def free_path(dest_dir, name):
    """dest_dir/name, or 'name (2).ext', 'name (3).ext'... so we never overwrite an existing file."""
    stem, ext = os.path.splitext(name)
    p, n = os.path.join(dest_dir, name), 2
    while os.path.exists(p):
        p, n = os.path.join(dest_dir, f"{stem} ({n}){ext}"), n + 1
    return p


def resolve(name):
    """Absolute path of a video somewhere under the chosen folder, or None. Blocks ../ escapes and non-videos."""
    if not folder or not isinstance(name, str) or not name or os.path.isabs(name):
        return None
    p = os.path.normpath(os.path.join(folder, name))
    if not p.startswith(folder + os.sep):
        return None
    return p if os.path.splitext(p)[1].lower() in MIME and os.path.isfile(p) else None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body=b"", ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # Loopback Host check stops DNS-rebinding; the token stops other websites from calling the API.
    def host_ok(self):
        port = self.server.server_port
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def authed(self, q):
        tok = self.headers.get("X-Token") or q.get("t", [""])[0]
        return self.host_ok() and secrets.compare_digest(tok, TOKEN)

    def do_GET(self):
        u, q = urlparse(self.path), parse_qs(urlparse(self.path).query)
        if u.path == "/" and self.host_ok():
            return self.send(200, PAGE.replace("__TOKEN__", TOKEN), "text/html; charset=utf-8")
        if u.path == "/favicon.png" and self.host_ok():
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon", "icon_1024.png"), "rb") as f:
                return self.send(200, f.read(), "image/png")
        if u.path == "/whoami" and self.host_ok():  # lets a second launch find this one
            return self.send(200, "video-sorter", "text/plain")
        if not self.authed(q):
            return self.send(403, {"error": "forbidden"})
        if u.path == "/api/list":
            return self.send(200, {"folder": folder, "videos": list_videos(),
                                   "last": None if folder else last_folder()})
        if u.path == "/video":
            return self.stream(resolve(q.get("name", [""])[0]))
        self.send(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path)
        global last_seen
        if not self.authed({}):
            return self.send(403, {"error": "forbidden"})
        last_seen = time.monotonic()
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad json"})

        if u.path == "/api/ping":  # an open tab checking in
            return self.send(200, {"ok": True})
        if u.path == "/api/quit":
            self.send(200, {"ok": True})
            threading.Thread(target=self.server.shutdown).start()
            return
        if u.path == "/api/pick":
            r = osa('tell application "System Events"\nactivate\n'
                    'set f to choose folder with prompt "Pick a folder of videos"\nend tell\nPOSIX path of f')
            if r.returncode != 0:
                return self.send(200, {"cancelled": True})
            set_folder(r.stdout.strip())
            return self.send(200, {"folder": folder, "videos": list_videos()})
        if u.path == "/api/use-last":  # server-side path only; the page can't name an arbitrary folder
            last = last_folder()
            if not last:
                return self.send(404, {"error": "last folder no longer exists"})
            set_folder(last)
            return self.send(200, {"folder": folder, "videos": list_videos()})

        p = resolve(data.get("name"))
        if not p:
            return self.send(404, {"error": "video not found"})
        if u.path == "/api/delete":
            # Move to the Trash via Finder (recoverable, supports "Put Back") rather than unlinking.
            r = osa('on run argv\nset f to POSIX file (item 1 of argv)\n'
                    'tell application "Finder" to delete f\nend run', p)
            return self.send(200, {"ok": True}) if r.returncode == 0 else self.send(500, {"error": r.stderr.strip()})
        if u.path == "/api/keep":
            keep_dir, name = os.path.join(folder, KEEP), os.path.basename(p)
            new = data.get("rename")  # optional new name; always keeps the original extension
            if new is not None:
                new = new.strip() if isinstance(new, str) else ""
                if not new or new.startswith(".") or any(c in new for c in "/\0"):
                    return self.send(400, {"error": "invalid name"})
                ext = os.path.splitext(name)[1]
                name = new if os.path.splitext(new)[1].lower() == ext.lower() else new + ext
            try:
                os.makedirs(keep_dir, exist_ok=True)
                shutil.move(p, free_path(keep_dir, name))
            except OSError as e:
                return self.send(500, {"error": str(e)})
            return self.send(200, {"ok": True})
        if u.path == "/api/reveal":
            subprocess.run(["open", "-R", p])
            return self.send(200, {"ok": True})
        self.send(404, {"error": "not found"})

    def stream(self, p):
        """Serve a file with HTTP Range support so the player can seek."""
        if not p:
            return self.send(404, {"error": "not found"})
        size = os.path.getsize(p)
        start, end = 0, size - 1
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
        if m and (m[1] or m[2]):
            if m[1]:
                start, end = int(m[1]), min(int(m[2]) if m[2] else end, size - 1)
            else:
                start = max(0, size - int(m[2]))
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", MIME[os.path.splitext(p)[1].lower()])
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(p, "rb") as f:
            f.seek(start)
            left = end - start + 1
            try:
                while left > 0 and (chunk := f.read(min(1 << 20, left))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass  # player closed / seeked elsewhere


PAGE = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>More Sort</title><link rel="icon" href="/favicon.png">
<style>
*{box-sizing:border-box}
body{margin:0;font:14px system-ui,sans-serif;background:#111;color:#eee;height:100vh;display:flex;flex-direction:column}
header{display:flex;gap:12px;align-items:center;padding:10px 14px;border-bottom:1px solid #333}
#folder{flex:1;color:#aaa;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
button{font:inherit;padding:6px 12px;border-radius:6px;border:1px solid #444;background:#222;color:#eee;cursor:pointer}
select{font:inherit;padding:6px 8px;border-radius:6px;border:1px solid #444;background:#222;color:#eee}
button:disabled{opacity:.4;cursor:default}
main{flex:1;display:grid;gap:10px;padding:10px;min-height:0}
.tile{display:flex;flex-direction:column;gap:6px;min-height:0;background:#1a1a1a;border-radius:8px;padding:8px}
.tile.done{position:relative;opacity:.35;filter:grayscale(1);pointer-events:none;user-select:none}
.tile.done::after{content:attr(data-status);position:absolute;inset:0;display:grid;place-items:center;font-size:22px;font-weight:600}
.tile video{flex:1;min-height:0;width:100%;background:#000;border-radius:4px}
.bar{display:flex;gap:8px;align-items:center}
.name{flex:1;text-align:left;background:none;border:none;color:#7ab7ff;padding:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.name:hover{text-decoration:underline}
.del{border-color:#a33;color:#f88}
.keep{border-color:#2a7a3a;color:#7de39a}
dialog{background:#1a1a1a;color:#eee;border:1px solid #444;border-radius:10px;padding:20px;max-width:560px}
dialog::backdrop{background:#000a}
dialog p{margin:0 0 6px}
#lastpath{color:#7ab7ff;word-break:break-all;margin-bottom:16px}
dialog .row{display:flex;gap:8px;justify-content:flex-end}
.focus{padding:6px 9px}
.tile.focused{grid-column:1}
main.focusing .tile:not(.focused) .bar{flex-wrap:wrap}
main.focusing .tile:not(.focused) .name{flex-basis:100%}
main.bigview .tile.focused .focus{display:none}
#empty{grid-column:1/-1;grid-row:1/-1;place-self:center;color:#888}
</style></head><body>
<header>
  <button id="pick">Choose folder…</button>
  <span id="folder">No folder chosen</span>
  <span id="count"></span>
  <select id="layout" title="Layout">
    <option value="2x2">2 × 2</option><option value="2x3">2 × 3</option><option value="3x3">3 × 3</option>
    <option value="3x4">3 × 4</option><option value="3x5">3 × 5</option>
    <option value="1+6">1 big + 6</option>
  </select>
  <button id="playall">⏯ Play / pause all</button>
  <button id="prev">◀ Previous</button>
  <button id="next">Next ▶</button>
  <button id="quit" title="Stop More Sort">Quit</button>
</header>
<main id="grid"></main>
<dialog id="again">
  <p>Do you want to use this folder again or select a new folder?</p>
  <p id="lastpath"></p>
  <div class="row">
    <button id="newfolder">Select new folder</button>
    <button id="usefolder" class="keep" autofocus>Use this folder</button>
  </div>
</dialog>
<script>
const TOKEN = "__TOKEN__";
// Layout is "rows x cols", or "1+6" (one big video plus 6 small ones); remembered between visits.
let rows, cols, PER, bigView;
function setLayout(v) {
  bigView = v === "1+6";
  [rows, cols] = bigView ? [1, 7] : v.split("x").map(Number);
  PER = rows * cols;
}
setLayout(localStorage.layout || "1+6");
let videos = [], page = 0, folder = null, focused = null;  // focused: name of the big video, or null
let done = new Map();  // name -> "Kept" / "Deleted"; grayed out in place until the folder is reloaded
const $ = id => document.getElementById(id);
const el = (tag, props) => Object.assign(document.createElement(tag), props);

async function api(path, body) {
  const r = await fetch(path, {method: body ? "POST" : "GET", body: body && JSON.stringify(body),
                               headers: {"X-Token": TOKEN, "Content-Type": "application/json"}});
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || r.status);
  return d;
}

function load(d) {
  if (d.cancelled) return;
  videos = d.videos; folder = d.folder; done = new Map();
  $("folder").textContent = folder || "No folder chosen";
  $("folder").title = folder || "";
  render();
}

function render() {
  page = Math.max(0, Math.min(page, Math.ceil(videos.length / PER) - 1));
  const items = videos.slice(page * PER, page * PER + PER), grid = $("grid");
  grid.replaceChildren();
  $("count").textContent = videos.length ? `${page * PER + 1}–${page * PER + items.length} of ${videos.length}` : "";
  $("prev").disabled = page === 0;
  $("next").disabled = (page + 1) * PER >= videos.length;
  if (!items.length) {
    grid.append(el("div", {id: "empty", textContent: folder ? "No videos in this folder." : "Choose a folder to start."}));
    return arrange();
  }
  for (const name of items) {
    const tile = el("div", {className: "tile"});
    tile.dataset.name = name;
    if (done.has(name)) {  // already kept/deleted: show a grayed placeholder, file isn't there anymore
      tile.classList.add("done");
      tile.dataset.status = done.get(name);
      tile.append(el("video"), el("div", {className: "bar", textContent: name}));
      grid.append(tile);
      continue;
    }
    const video = el("video", {controls: true, preload: "metadata",
                               volume: 0.5, src: `/video?name=${encodeURIComponent(name)}&t=${TOKEN}`});
    const link = el("button", {className: "name", textContent: name, title: "Show in Finder",
                               onclick: () => api("/api/reveal", {name}).catch(e => alert(e.message))});
    const keep = el("button", {className: "keep", textContent: "Keep", title: "Move to the keep folder"});
    const ren = el("button", {className: "keep", textContent: "Keep & Rename", title: "Rename, then move to the keep folder"});
    const del = el("button", {className: "del", textContent: "Delete", title: "Move to Trash"});
    const act = (action, label, status, ask) => async () => {
      let extra = {};
      if (ask) {
        const base = name.split("/").pop(), stem = base.replace(/\.[^.]+$/, "");
        const rename = prompt(`Rename "${base}" to:`, stem);
        if (rename === null || !rename.trim()) return;  // cancelled
        extra = {rename};
      }
      keep.disabled = ren.disabled = del.disabled = true;
      video.pause();
      try {
        await api(action, {name, ...extra});
        done.set(name, status);  // gray it out in place; the grid doesn't reshuffle
        tile.classList.add("done");
        tile.dataset.status = status;
        video.removeAttribute("src"); video.load();
      } catch (e) { alert(label + " failed: " + e.message); keep.disabled = ren.disabled = del.disabled = false; }
    };
    keep.onclick = act("/api/keep", "Keep", "Kept");
    ren.onclick = act("/api/keep", "Keep & Rename", "Kept", true);
    del.onclick = act("/api/delete", "Delete", "Deleted");
    const bar = el("div", {className: "bar"});
    const focus = el("button", {className: "focus", textContent: "⤢", title: "Focus: make this one big (click again to go back)",
                                onclick: () => { focused = focused === name ? null : name; arrange(); }});
    bar.append(link, focus, keep, ren, del);
    tile.append(video, bar);
    grid.append(tile);
  }
  arrange();
}

// Lays out the tiles without rebuilding them, so every video keeps playing.
// Focus mode (and the "1+6" layout, where it's always on): the focused tile fills the left, the rest stack in 1–2 columns on the right.
function arrange() {
  const grid = $("grid"), tiles = [...grid.querySelectorAll(".tile")];
  const big = tiles.find(t => t.dataset.name === focused) || (bigView && tiles[0]);
  tiles.forEach(t => { t.classList.toggle("focused", t === big); t.style.gridRow = ""; });
  grid.classList.toggle("focusing", !!big);
  grid.classList.toggle("bigview", bigView);
  if (!big || tiles.length < 2) {
    grid.style.gridTemplate = `repeat(${rows}, minmax(0, 1fr)) / repeat(${cols}, minmax(0, 1fr))`;
    return;
  }
  const side = tiles.length - 1, sideCols = bigView || side > 6 ? 2 : 1, sideRows = Math.ceil(side / sideCols);
  grid.style.gridTemplate = `repeat(${sideRows}, minmax(0, 1fr)) / ${sideCols === 1 ? 3 : 4}fr repeat(${sideCols}, minmax(0, 1fr))`;
  big.style.gridRow = `1 / span ${sideRows}`;
}
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && focused && !document.querySelector("dialog[open]")) { focused = null; arrange(); }
});

// Plays the videos on screen; if they're all already playing, pauses them instead.
$("playall").onclick = () => {
  const vids = [...document.querySelectorAll(".tile:not(.done) video")];
  const allPlaying = vids.length && vids.every(v => !v.paused);
  vids.forEach(v => allPlaying ? v.pause() : v.play().catch(() => {}));
};
$("layout").value = localStorage.layout || "1+6";
$("layout").onchange = e => {
  const first = page * PER;  // keep the first visible video on screen
  localStorage.layout = e.target.value;
  setLayout(e.target.value);
  page = Math.floor(first / PER);
  render();
};
$("prev").onclick = () => { page--; render(); };
$("next").onclick = () => { page++; render(); };
$("pick").onclick = async () => {
  $("pick").disabled = true;
  try { const d = await api("/api/pick", {}); if (!d.cancelled) { page = 0; load(d); } }
  catch (e) { alert(e.message); }
  finally { $("pick").disabled = false; }
};
$("usefolder").onclick = async () => {
  $("again").close();
  try { load(await api("/api/use-last", {})); } catch (e) { alert(e.message); }
};
$("newfolder").onclick = () => { $("again").close(); $("pick").click(); };

// Check in so the server knows a tab is open; it quits ~2 min after the last one closes.
function stopped(msg) {
  clearInterval(pinger);
  document.body.innerHTML = "";
  document.body.append(el("div", {id: "empty", style: "margin:auto;font-size:18px", textContent: msg}));
}
const pinger = setInterval(() => api("/api/ping", {}).catch(() =>
  stopped("More Sort has stopped. Open the app again to continue.")), 10000);
$("quit").onclick = () => api("/api/quit", {}).finally(() => stopped("More Sort stopped. You can close this tab."));

api("/api/list").then(d => {
  load(d);
  if (!d.folder && d.last) { $("lastpath").textContent = d.last; $("again").showModal(); }
});
</script>
</body></html>"""

def already_running():
    try:
        return urllib.request.urlopen(f"http://127.0.0.1:{PORT}/whoami", timeout=1).read() == b"video-sorter"
    except OSError:
        return False


def watchdog(server):
    while time.monotonic() - last_seen < IDLE_LIMIT:
        time.sleep(5)
    print("No open tabs for a while, stopping.")
    server.shutdown()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        set_folder(os.path.expanduser(sys.argv[1]))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        if already_running():  # second launch: just bring up the page of the running one
            webbrowser.open(f"http://127.0.0.1:{PORT}")
            sys.exit(0)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # port taken by something else
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"More Sort running at {url}  (Ctrl+C to stop)", flush=True)
    threading.Thread(target=watchdog, args=(server,), daemon=True).start()
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
