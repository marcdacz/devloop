import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from devloop.demo_capture import Capture, CaptureError

class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "https://example.invalid")
            self.end_headers()
            return
        payload = json.dumps({"result":"ok","password":"SENTINEL"}).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Set-Cookie","SENTINEL")
        self.end_headers()
        self.wfile.write(payload)

class CaptureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.capture = Capture(self.root, synthetic=True)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def test_requires_synthetic(self):
        with self.assertRaises(CaptureError):
            Capture(self.root)

    def test_terminal_real_command(self):
        result = self.capture.command([sys.executable,"-c",
            "print('hello'); print('API_KEY=SENTINEL')"])
        self.assertTrue(result["passed"])
        self.assertIn("hello",result["output"])
        self.assertNotIn("SENTINEL",json.dumps(result))
        path = self.capture.save(result,"42","terminal")
        self.assertNotIn("SENTINEL",path.read_text())
        self.assertEqual(json.loads(path.read_text()),result)

    def test_tracked_capture_rejects_changed_source(self):
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.root / "app.py").write_text("print('ok')\n")
        self.git("add", "app.py")
        self.git("commit", "-qm", "fixture")
        tracked = Capture(self.root, synthetic=True, track_revision=True)
        record = tracked.command([sys.executable, "app.py"])
        self.assertEqual(len(record["source_revision"]), 64)
        (self.root / "app.py").write_text("print('changed')\n")
        with self.assertRaises(CaptureError):
            tracked.command([sys.executable, "app.py"])

    def test_terminal_failure(self):
        result = self.capture.command([sys.executable,"-c","raise SystemExit(3)"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["exit_code"],3)

    def test_save_no_overwrite_or_traversal(self):
        result = self.capture.command([sys.executable,"-c","print('ok')"])
        self.capture.save(result,"42","scene")
        with self.assertRaises(FileExistsError):
            self.capture.save(result,"42","scene")
        with self.assertRaises(CaptureError):
            self.capture.save(result,"../bad","scene")

    def test_diff_real_git(self):
        self.git("init","-q")
        self.git("config","user.name","Fixture")
        self.git("config","user.email","fixture@example.invalid")
        (self.root/"app.py").write_text("old = 1\n")
        (self.root/"key.pem").write_text("old\n")
        self.git("add",".")
        self.git("commit","-qm","fixture")
        (self.root/"app.py").write_text("new = 2\nAPI_KEY=SENTINEL\n")
        (self.root/"key.pem").write_text("SENTINEL\n")
        (self.root/"untracked").write_text("untracked")
        result = self.capture.diff()
        self.assertEqual(result["excluded_count"],1)
        self.assertEqual(result["untracked_count"],1)
        self.assertIn("+new = 2",result["patches"][0])
        self.assertNotIn("SENTINEL",json.dumps(result))
        self.assertNotIn("key.pem",json.dumps(result))

    def test_api_real_local_request(self):
        server = HTTPServer(("127.0.0.1",0),Fixture)
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        result = self.capture.api("GET",url+"/?token=SENTINEL",
                                  headers={"Authorization":"SENTINEL"})
        self.assertEqual(result["status"],200)
        self.assertEqual(result["response_body"]["result"],"ok")
        self.assertNotIn("SENTINEL",json.dumps(result))
        self.assertNotIn("SENTINEL",self.capture.save(result,"42","api").read_text())
        with self.assertRaises(CaptureError):
            self.capture.api("GET",url+"/redirect")

    def test_external_http_rejected(self):
        with self.assertRaises(ValueError):
            self.capture.api("GET","https://example.invalid")
