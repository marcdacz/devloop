import importlib.util
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from devloop.demo_browser import BrowserCapture
from devloop.demo_capture import CaptureError

HTML = b"""<!doctype html><html><body style="margin:0;background:white">
<div data-sensitive style="position:absolute;left:20px;top:20px;width:200px;height:80px;background:red">SYNTHETIC SECRET</div>
<button id="add" style="position:absolute;top:150px" onclick="document.querySelector('#result').innerHTML='<div data-sensitive style=\\'position:absolute;left:20px;top:220px;width:200px;height:80px;background:red\\'>DYNAMIC SECRET</div><span>Created</span>'">Add</button>
<div id="result"></div>
<input id="query" style="position:absolute;top:400px">
</body></html>"""

class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_GET(self):
        data=HTML
        if self.path=="/external":
            data=b'<html><img src="https://example.invalid/image.png"></html>'
        if self.path=="/iframe":
            data=b'<html><iframe src="/"></iframe></html>'
        self.send_response(200)
        self.send_header("Content-Type","text/html")
        self.end_headers()
        self.wfile.write(data)

@unittest.skipUnless(importlib.util.find_spec("playwright"),"Browser extra not installed")
class BrowserTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        server=HTTPServer(("127.0.0.1",0),Fixture)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(server.shutdown)
        self.url=f"http://127.0.0.1:{server.server_port}"
        self.browser=BrowserCapture(self.root,synthetic=True)

    def test_real_interactions_and_dynamic_mask_pixels(self):
        from PIL import Image
        path=self.browser.capture(self.url,[
            {"type":"click","selector":"#add"},
            {"type":"assert_text","selector":"#result","value":"Created"},
            {"type":"fill","selector":"#query","value":"sample"},
        ],"42","browser")
        record=json.loads(path.read_text())
        self.assertEqual(len(record["frames"]),6)
        self.assertEqual(record["frames"][1]["phase"],"before_click")
        self.assertEqual(record["frames"][3]["phase"],"assertion")
        self.assertEqual(record["frames"][4]["phase"],"before_fill")
        self.assertGreater(record["frames"][1]["focus"][2],0)
        self.assertEqual(record["redaction"],"applied_not_verified")
        for index,frame in enumerate(record["frames"]):
            with Image.open(path.parent/frame["asset"]) as im:
                self.assertEqual(im.convert("RGB").getpixel((50,50)),(0,0,0))
                if index>=2:
                    self.assertEqual(im.convert("RGB").getpixel((50,250)),(0,0,0))

    def test_invalid_selector_no_evidence(self):
        (self.root/".demoignore").write_text("[browser]\ndiv[\n")
        browser=BrowserCapture(self.root,synthetic=True)
        with self.assertRaises(CaptureError):
            browser.capture(self.url,[],"42","bad")
        self.assertFalse((self.root/".devloop").exists())

    def test_external_request_no_evidence(self):
        with self.assertRaises(CaptureError):
            self.browser.capture(self.url+"/external",[],"42","bad")
        self.assertFalse((self.root/".devloop").exists())

    def test_embedded_frame_no_evidence(self):
        with self.assertRaises(CaptureError):
            self.browser.capture(self.url+"/iframe",[],"42","bad")
        self.assertFalse((self.root/".devloop").exists())

    def test_failed_assertion_no_evidence(self):
        with self.assertRaises(CaptureError):
            self.browser.capture(self.url,[{"type":"assert_text","selector":"#result","value":"missing"}],"42","bad")
        self.assertFalse((self.root/".devloop").exists())
