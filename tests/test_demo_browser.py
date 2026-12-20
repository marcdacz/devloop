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

HTML2 = b"""<!doctype html><html><head><style>html,body{overflow:hidden}</style></head><body style="margin:0;background:white">
<h1 id="title" style="position:absolute;left:20px;top:20px;font-size:24px">First</h1>
<button id="open" style="position:absolute;top:100px">Open</button>
<button id="load" style="position:absolute;top:100px;left:100px">Load</button>
<input id="dir" type="file" webkitdirectory style="position:absolute;top:200px;width:300px;height:30px">
<div id="summary" style="position:absolute;top:260px;font-size:20px"></div>
<div id="toast" style="position:absolute;top:340px;display:none">Saved</div>
<img id="thumb" style="position:absolute;top:400px;width:40px;height:40px;display:none;opacity:0">
<img id="ghost" src="/thumb.png" style="position:absolute;top:460px;width:20px;height:20px;opacity:0">
<div id="zero" style="position:absolute;left:20px;top:500px;width:0;height:0"></div>
<div id="offscreen" style="position:absolute;left:2000px;top:600px;width:50px;height:20px"></div>
<script>
document.querySelector('#dir').addEventListener('change',e=>{document.querySelector('#summary').textContent=e.target.files.length+' files';});
document.querySelector('#open').addEventListener('click',()=>{const t=document.querySelector('#toast');t.style.display=t.style.display==='none'?'block':'none';});
document.querySelector('#load').addEventListener('click',()=>{const i=document.querySelector('#thumb');i.style.display='block';i.src='/thumb.png';i.onload=()=>{i.style.opacity='1';document.querySelector('#summary').textContent='loaded';};});
document.addEventListener('keydown',e=>{if(e.key==='ArrowRight'){document.querySelector('#title').textContent='Second';}});
</script>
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
        if self.path=="/upload":
            data=HTML2
        if self.path=="/thumb.png":
            import io
            from PIL import Image
            buf=io.BytesIO()
            Image.new("RGB",(2,2),(255,0,0)).save(buf,"PNG")
            data=buf.getvalue()
            self.send_response(200)
            self.send_header("Content-Type","image/png")
            self.end_headers()
            self.wfile.write(data)
            return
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
        self.assertEqual(len(record["frames"]),4)
        self.assertEqual(record["redaction"],"applied_not_verified")
        for index,frame in enumerate(record["frames"]):
            with Image.open(path.parent/frame["asset"]) as im:
                self.assertEqual(im.convert("RGB").getpixel((50,50)),(0,0,0))
                if index>0:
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

    def test_setup_upload_press_and_focus(self):
        from PIL import Image
        upload=self.root/"assets"
        upload.mkdir()
        (upload/"a.txt").write_text("alpha")
        (upload/"b.txt").write_text("beta")
        path=self.browser.capture(self.url+"/upload",[
            {"type":"press","key":"ArrowRight"},
            {"type":"assert_text","selector":"#summary","value":"2 files"},
            {"type":"assert_text","selector":"#title","value":"Second"},
        ],"43","browser",
        setup=[{"type":"upload","selector":"#dir","path":"assets"}],
        focus={"input":"#title","action":"#title","result":"#summary"})
        record=json.loads(path.read_text())
        # Setup ran but is not recorded as a frame nor counted as an action.
        self.assertEqual(record["actions_count"],3)
        self.assertEqual(len(record["frames"]),4)
        focus=record["focus"]
        self.assertEqual(focus["viewport"],{"width":1280,"height":720})
        for kind in ("input","action","result"):
            rect=focus[kind]
            self.assertEqual(sorted(rect),["height","width","x","y"])
            self.assertGreaterEqual(rect["x"],0)
            self.assertGreaterEqual(rect["y"],0)
            self.assertGreater(rect["width"],0)
            self.assertGreater(rect["height"],0)
            self.assertLessEqual(rect["x"]+rect["width"],1280)
            self.assertLessEqual(rect["y"]+rect["height"],720)
        with Image.open(path.parent/record["frames"][0]["asset"]) as im:
            self.assertEqual(im.size,(1280,720))

    def test_focus_subset_records_only_requested_kinds(self):
        path=self.browser.capture(self.url+"/upload",[],"43","plain",focus={"input":"#title"})
        record=json.loads(path.read_text())
        self.assertEqual(set(record["focus"]),{"viewport","input"})
        self.assertEqual(record["actions_count"],0)
        self.assertEqual(len(record["frames"]),1)

    def test_no_focus_omitted(self):
        path=self.browser.capture(self.url+"/upload",[],"43","plain")
        record=json.loads(path.read_text())
        self.assertNotIn("focus",record)
        self.assertEqual(len(record["frames"]),1)

    def test_upload_rejects_bad_paths_no_evidence(self):
        (self.root/"assets").mkdir()
        (self.root/"assets"/"a.txt").write_text("a")
        (self.root/"link").symlink_to(self.root/"assets",target_is_directory=True)
        for bad in ["/etc/hosts","../escape","link","assets/../assets","missing",5,""]:
            with self.assertRaises(CaptureError):
                self.browser.capture(self.url+"/upload",[],"43","bad",
                    setup=[{"type":"upload","selector":"#dir","path":bad}])
        self.assertFalse((self.root/".devloop").exists())

    def test_press_rejects_unknown_key(self):
        with self.assertRaises(CaptureError):
            self.browser.capture(self.url+"/upload",[{"type":"press","key":"F5"}],"43","bad")
        self.assertFalse((self.root/".devloop").exists())

    def test_focus_rejects_bad_selectors_no_evidence(self):
        cases=[{"input":"div["},{"input":"#missing"},{"input":"#title","bogus":"#dir"},
               {"input":5},{"input":""},{"action":"#title"},{"result":"#zero"},
               {"result":"#offscreen"}]
        for focus in cases:
            with self.assertRaises(CaptureError):
                self.browser.capture(self.url+"/upload",[],"43","bad",focus=focus)
        self.assertFalse((self.root/".devloop").exists())

    def test_action_wait_visible_hidden_loaded(self):
        from PIL import Image
        path=self.browser.capture(self.url+"/upload",[
            {"type":"click","selector":"#load","wait":{"selector":"#thumb","state":"loaded","timeout":10000}},
            {"type":"assert_text","selector":"#summary","value":"loaded"},
            {"type":"click","selector":"#open","wait":[{"selector":"#toast","state":"visible"},{"selector":"#title","state":"visible"}]},
            {"type":"assert_text","selector":"#toast","value":"Saved"},
            {"type":"click","selector":"#open","wait":{"selector":"#toast","state":"hidden"}},
            {"type":"press","key":"Escape","wait":{"selector":"#absent","state":"hidden"}},
        ],"44","browser",
        setup=[{"type":"press","key":"ArrowRight","wait":{"selector":"#title","state":"visible"}}])
        record=json.loads(path.read_text())
        # Waits do not add frames or actions; the setup wait is not counted either.
        self.assertEqual(record["actions_count"],6)
        self.assertEqual(len(record["frames"]),7)
        # Frame 1 is taken right after the loaded wait returns: the image must
        # already be presented (onload flipped opacity to 1), not decoded-only.
        with Image.open(path.parent/record["frames"][1]["asset"]) as im:
            self.assertEqual(im.convert("RGB").getpixel((10,410)),(255,0,0))
        with Image.open(path.parent/record["frames"][-1]["asset"]) as im:
            self.assertEqual(im.convert("RGB").getpixel((10,410)),(255,0,0))

    def test_loaded_wait_requires_presented_image_no_evidence(self):
        # #ghost decodes but stays at opacity 0, so the loaded wait must not complete.
        with self.assertRaises(CaptureError):
            self.browser.capture(self.url+"/upload",[
                {"type":"press","key":"Enter","wait":{"selector":"#ghost","state":"loaded","timeout":500}},
            ],"44","bad")
        self.assertFalse((self.root/".devloop").exists())

    def test_invalid_wait_no_evidence(self):
        cases=[{"selector":"#title","state":"bogus"},{"selector":"#title","timeout":50},
               {"selector":"#title","timeout":30001},{"selector":"#title","timeout":"500"},
               {"selector":"#title","timeout":True},{"selector":"","state":"visible"},
               {"state":"visible"},{"selector":"#title","bogus":1},{"selector":"div["},
               {"selector":"#title","state":5},"nope",[],True]
        for w in cases:
            with self.assertRaises(CaptureError):
                self.browser.capture(self.url+"/upload",[{"type":"press","key":"Enter","wait":w}],"44","bad")
        self.assertFalse((self.root/".devloop").exists())
