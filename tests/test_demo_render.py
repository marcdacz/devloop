import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from devloop.demo_render import compose, render

class RenderTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        (self.root/"captures").mkdir()
        self.gsap=self.root/"gsap.js"
        self.gsap.write_text("// test fixture only")
        record={"type":"terminal","policy_revision":"policy",
            "redaction":"applied_not_verified","passed":True,
            "output":"first\n<script>alert(1)</script>\nlast","exit_code":0}
        (self.root/"captures/terminal.json").write_text(json.dumps(record))
        self.manifest={"version":1,"task_id":"42","title":"Example <safe>",
            "revision":"abc","criteria":["AC-1"],"scenes":[
              {"id":"terminal","type":"terminal","caption":"Actual output",
               "criteria":["AC-1"],"asset":"captures/terminal.json",
               "focus":[{"target":"lines:2-3","effect":"zoom"}]}]}

    def test_composition_escaping_and_timeline(self):
        folder,duration=compose(self.root,self.manifest,"policy",self.gsap)
        html=(folder/"index.html").read_text()
        self.assertEqual(duration,22)
        self.assertIn("Example &lt;safe&gt;",html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;",html)
        self.assertNotIn("<script>alert(1)</script>",html)
        self.assertIn('data-width="1920"',html)
        self.assertIn('window.__timelines["root"]',html)
        self.assertIn("<h1>Thanks</h1>",html)
        self.assertNotIn("EVIDENCE SUMMARY",html)
        self.assertIn("app-window terminal",html)
        self.assertIn("[command not recorded]",html)
        self.assertEqual(json.loads((folder/"review.json").read_text())["publication_status"],"blocked_pending_review")
        self.assertEqual((folder/"gsap.min.js").read_bytes(),self.gsap.read_bytes())

    def test_browser_overlay_and_stationary_window(self):
        raw=b"synthetic image"
        (self.root/"captures/frame.png").write_bytes(raw)
        record={"type":"browser","policy_revision":"policy",
                "redaction":"applied_not_verified","passed":True,
                "url":"http://127.0.0.1:8080/",
                "frames":[{"asset":"frame.png","sha256":hashlib.sha256(raw).hexdigest(),
                           "focus":[100,120,200,50],"phase":"before_click"}]}
        (self.root/"captures/browser.json").write_text(json.dumps(record))
        scene=self.manifest["scenes"][0]
        scene.update(type="browser",asset="captures/browser.json",
                     focus=[{"target":"frame:0","effect":"zoom"}])
        folder,_=compose(self.root,self.manifest,"policy",self.gsap)
        html=(folder/"index.html").read_text()
        self.assertIn('class="overlay amber"',html)
        self.assertIn('class="outline"',html)
        self.assertIn('class="ripple"',html)
        self.assertIn('class="app-window browser"',html)
        self.assertIn('class="address"',html)
        self.assertIn('#scene2 .camera',html)
        self.assertNotIn('tl.to("#scene2 .app-window"',html)

    def test_render_contract(self):
        info={"streams":[{"codec_type":"video","width":1920,"height":1080,
             "codec_name":"h264","avg_frame_rate":"30/1"}],"format":{"duration":"22"}}
        with patch("devloop.demo_render.subprocess.run") as run, patch(
             "devloop.demo_render.subprocess.check_output",return_value=json.dumps(info).encode()):
            self.assertEqual(render(self.root,self.root/"demo.mp4"),info)
            self.assertIn("--fps",run.call_args.args[0])
            info["streams"][0]["height"]=720
        with patch("devloop.demo_render.subprocess.run"),patch(
             "devloop.demo_render.subprocess.check_output",return_value=json.dumps(info).encode()):
            with self.assertRaises(ValueError): render(self.root,self.root/"demo.mp4")
