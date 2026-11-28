import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from devloop.demo_manifest import compile_manifest, camera

class ManifestTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/"captures").mkdir()
        self.record={"type":"terminal","policy_revision":"policy",
                     "redaction":"applied_not_verified","passed":True,"output":"one\ntwo\nthree"}
        self.manifest={"version":1,"task_id":"42","title":"Demo","revision":"abc",
            "criteria":["AC-1","AC-2"],"scenes":[{"id":"terminal","type":"terminal",
                "criteria":["AC-1"],"caption":"Test output","asset":"captures/terminal.json",
                "focus":[{"target":"lines:2-3","effect":"zoom"}]}]}
        self.write()

    def write(self):
        (self.root/"captures/terminal.json").write_text(json.dumps(self.record))

    def compile(self):
        return compile_manifest(self.root,self.manifest,"policy")

    def test_valid_and_unmapped(self):
        result=self.compile()
        self.assertEqual(result["unmapped_criteria"],["AC-2"])
        self.assertEqual(result["scenes"][0]["focus"][0]["geometry"]["start"],2)
        self.assertFalse(result["privacy_verified"])
        self.assertEqual(result["publication_status"],"blocked_pending_review")

    def test_out_of_range(self):
        self.manifest["scenes"][0]["focus"][0]["target"]="lines:2-9"
        with self.assertRaises(ValueError): self.compile()

    def test_unsafe_asset(self):
        self.manifest["scenes"][0]["asset"]="captures/../terminal.json"
        with self.assertRaises(ValueError): self.compile()

    def test_wrong_policy(self):
        self.record["policy_revision"]="old"
        self.write()
        with self.assertRaises(ValueError): self.compile()

    def test_duplicate_scene(self):
        self.manifest["scenes"]*=2
        with self.assertRaises(ValueError): self.compile()

    def test_camera_clamp(self):
        c=camera([0,0,50,50])
        self.assertEqual(c,{"scale":1.5,"x":0.0,"y":0.0})
        c=camera([1000,500,280,220])
        self.assertAlmostEqual(c["x"],-640)
        self.assertAlmostEqual(c["y"],-360)
        with self.assertRaises(ValueError): camera([1200,0,200,50])

    def test_api_and_diff_targets(self):
        for kind,target,data in [("api","response.status",{"status":200}),
                ("diff","hunk:1",{"patches":["@@ -1 +1 @@\n-old\n+new"]})]:
            self.record.update(type=kind,**data)
            self.write()
            scene=self.manifest["scenes"][0]
            scene["type"]=kind
            scene["focus"][0]["target"]=target
            self.assertTrue(self.compile()["scenes"][0]["focus"])

    def test_browser_integrity_and_focus(self):
        raw=b"fixture"
        (self.root/"captures/frame.png").write_bytes(raw)
        self.record.update(type="browser",frames=[{"asset":"frame.png",
            "sha256":hashlib.sha256(raw).hexdigest(),"focus":[100,100,80,40]}])
        self.write()
        scene=self.manifest["scenes"][0]
        scene["type"]="browser"
        scene["focus"][0]["target"]="frame:0"
        self.assertEqual(self.compile()["scenes"][0]["focus"][0]["geometry"]["scale"],1.5)
        (self.root/"captures/frame.png").write_bytes(b"changed")
        with self.assertRaises(ValueError): self.compile()
