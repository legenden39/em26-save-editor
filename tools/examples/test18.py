"""App window lifecycle + save folder detection.
Use: python test18.py <folder with editor.py>  (makes its files in the current folder)."""
import os, sys, threading, time, json, urllib.request
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e

# 1. Save folder detection on Linux / Steam Deck (simulated Proton prefix in a fake home folder)
home = os.path.abspath("fakehome")
save = os.path.join(home, ".local/share/Steam", "steamapps", "compatdata", "3456780", "pfx", "drive_c", "users",
                    "steamuser", "AppData", "LocalLow", "NeuronaGames", "EsportsManager", "Save")
os.makedirs(save, exist_ok=True)
real_name, real_expand = e.os.name, e.os.path.expanduser
e.os.name, e.os.path.expanduser = "posix", lambda p: p.replace("~", home)
try:
    found = e.find_save_root()
finally:
    e.os.name, e.os.path.expanduser = real_name, real_expand
assert os.path.normcase(found) == os.path.normcase(save), found
os.environ["EM26_SAVE_DIR"] = home
assert e.find_save_root() == home
del os.environ["EM26_SAVE_DIR"]
print("OK save folder found under Proton and EM26_SAVE_DIR wins")
print("browsers found here:", [os.path.basename(p) for p in e.app_browsers()])

# 2. Window lifecycle: reload keeps it running, closing the last window stops it
e.CLOSE_GRACE_SECONDS = 1.5
server = e.make_server(e.Store(home), 0)
server.auto_close = True
t = threading.Thread(target=server.serve_forever)
t.start()
call = lambda path: urllib.request.urlopen(urllib.request.Request(
    f"http://127.0.0.1:{server.server_port}/api/{path}", data=b"{}", headers={"X-Token": e.TOKEN})).status
assert call("ping") == 200
call("bye")
time.sleep(0.3)
call("ping")  # a reload pings right away
time.sleep(2.0)
assert t.is_alive(), "stopped although the page came back"
print("OK reload keeps the editor running")
try:
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{server.server_port}/api/bye", data=b"{}"))
    raise AssertionError("bye without token accepted")
except urllib.error.HTTPError as ex:
    assert ex.code == 403
call("bye")
t.join(5)
assert not t.is_alive(), "still running after the last window closed"
server.server_close()
print("OK stops after the last window closes; bye needs the token")
print("ALL APP-WINDOW TESTS PASSED")
