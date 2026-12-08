"""Self-check: listing, range streaming, auth, and path-escape blocking. Run: python3 test_server.py"""
import json, os, tempfile, threading, time, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
import server
server.LAST_FILE = os.path.join(tempfile.mkdtemp(), "last_folder.txt")  # don't touch the real one

d = tempfile.mkdtemp()
for n in ["b.mp4", "A.mov", "notes.txt", ".hidden.mp4"]:
    open(os.path.join(d, n), "wb").write(b"0123456789")
os.makedirs(os.path.join(d, "sub", "deep"))
os.makedirs(os.path.join(d, ".git"))
open(os.path.join(d, "sub", "deep", "c.webm"), "wb").write(b"abc")
open(os.path.join(d, ".git", "x.mp4"), "wb").write(b"x")
open(os.path.join(os.path.dirname(d), "outside.mp4"), "wb").write(b"secret")
server.folder = os.path.realpath(d)

srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"

def get(path, headers=None, token=True):
    h = {"X-Token": server.TOKEN} if token else {}
    try:
        r = urllib.request.urlopen(urllib.request.Request(base + path, headers={**h, **(headers or {})}))
        return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

assert get("/api/list", token=False)[0] == 403
assert json.loads(get("/api/list")[1])["videos"] == ["A.mov", "b.mp4", "sub/deep/c.webm"]
assert get("/video?name=sub/deep/c.webm") == (200, b"abc")
assert get("/video?name=sub/../../outside.mp4")[0] == 404
assert get("/video?name=" + os.path.join(os.path.dirname(d), "outside.mp4"))[0] == 404
assert get("/video?name=b.mp4", {"Range": "bytes=2-4"}) == (206, b"234")
assert get("/video?name=b.mp4", {"Range": "bytes=-3"}) == (206, b"789")
assert get("/video?name=b.mp4") == (200, b"0123456789")
assert get("/video?name=../outside.mp4")[0] == 404
assert get("/video?name=notes.txt")[0] == 404
assert b"__TOKEN__" not in get("/", token=False)[1]

def post(path, body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"X-Token": server.TOKEN, "Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(req).status
    except urllib.error.HTTPError as e:
        return e.code

# Keep: moves into <folder>/keep, never overwrites, and kept videos drop out of the list.
os.makedirs(os.path.join(d, "keep"))
open(os.path.join(d, "keep", "b.mp4"), "wb").write(b"already kept")
os.makedirs(os.path.join(d, "sub", "keep"))
open(os.path.join(d, "sub", "keep", "n.mp4"), "wb").write(b"n")  # nested 'keep' is NOT special
assert post("/api/keep", {"name": "b.mp4"}) == 200
assert post("/api/keep", {"name": "sub/deep/c.webm"}) == 200
assert post("/api/keep", {"name": "../outside.mp4"}) == 404
assert sorted(os.listdir(os.path.join(d, "keep"))) == ["b (2).mp4", "b.mp4", "c.webm"]
assert open(os.path.join(d, "keep", "b.mp4"), "rb").read() == b"already kept"
assert json.loads(get("/api/list")[1])["videos"] == ["A.mov", "sub/keep/n.mp4"]
# Keep & Rename: new name, original extension kept, no escaping the keep folder.
open(os.path.join(d, "r.mp4"), "wb").write(b"r")
for bad in ["", "  ", "../x", "a/b", ".hidden", 5]:
    assert post("/api/keep", {"name": "r.mp4", "rename": bad}) == 400, bad
assert post("/api/keep", {"name": "r.mp4", "rename": " Beach day "}) == 200
assert os.path.exists(os.path.join(d, "keep", "Beach day.mp4"))
open(os.path.join(d, "s.mp4"), "wb").write(b"s")
assert post("/api/keep", {"name": "s.mp4", "rename": "Beach day.MP4"}) == 200  # ext not doubled; no overwrite
assert os.path.exists(os.path.join(d, "keep", "Beach day (2).MP4"))
# Remembered folder: offered when none is chosen, and /api/use-last reopens it.
server.set_folder(d)
server.folder = None
assert json.loads(get("/api/list")[1])["last"] == os.path.realpath(d)
assert post("/api/use-last", {}) == 200 and server.folder == os.path.realpath(d)
assert json.loads(get("/api/list")[1])["last"] is None  # folder in use -> no prompt
open(server.LAST_FILE, "w").write("/no/such/folder")
server.folder = None
assert json.loads(get("/api/list")[1])["last"] is None
assert post("/api/use-last", {}) == 404
# Ping/whoami answer; quit stops the server.
assert get("/whoami", token=False) == (200, b"video-sorter")
assert post("/api/ping", {}) == 200
assert post("/api/quit", {}) == 200
time.sleep(0.5)
try:
    urllib.request.urlopen(base + "/whoami", timeout=1)
    raise AssertionError("server still running after quit")
except OSError:
    pass
print("ok")
