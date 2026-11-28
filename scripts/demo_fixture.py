"""Produce a synthetic four-mode DevLoop demo; never use project/customer data."""
import argparse
import json
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from devloop.demo_browser import BrowserCapture
from devloop.demo_capture import Capture
from devloop.demo_render import compose, render

HTML=b"""<!doctype html><html><head><style>
body{background:#172436;color:#edf6ff;font:28px Arial;padding:70px}
button,input{font:26px Arial;padding:16px;border-radius:8px}
button{background:#0d9488;color:white}li{margin:18px}#results{padding:30px;background:#25384d;margin-top:30px;max-width:900px;line-height:1.6}
</style></head><body><h1>Task search</h1><input id="query" value="search">
<button id="search">Search</button><div id="results">Ready to search</div>
<script>document.querySelector('#search').onclick=async()=>{const r=await fetch('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:document.querySelector('#query').value})});const d=await r.json();document.querySelector('#results').textContent=d.count+' matching tasks: '+d.tasks.join(' | ')}</script></body></html>"""
TASKS=["Implement search endpoint","Add search validation","Update documentation"]

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        if self.path!="/":
            self.send_error(404);return
        self.send_response(200);self.send_header("Content-Type","text/html");self.end_headers();self.wfile.write(HTML)
    def do_POST(self):
        if self.path!="/api/search":
            self.send_error(404);return
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        tasks=[x for x in TASKS if body["query"].lower() in x.lower()]
        payload=json.dumps({"count":len(tasks),"tasks":tasks}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(payload)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--gsap",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--hyperframes",default="hyperframes")
    args=p.parse_args()
    output=args.output.resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        def git(*a):
            return subprocess.check_output(["git",*a],cwd=root,stderr=subprocess.DEVNULL).decode().strip()
        git("init","-q");git("config","user.name","Fixture");git("config","user.email","fixture@example.invalid")
        (root/".gitignore").write_text(".devloop/\n__pycache__/\n")
        (root/"search.py").write_text("def search(tasks, query):\n    return tasks\n")
        git("add",".");git("commit","-qm","Synthetic baseline")
        (root/"search.py").write_text("def search(tasks, query):\n    return [task for task in tasks\n            if query.lower() in task.lower()]\n")
        cap=Capture(root,synthetic=True)
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f"http://127.0.0.1:{server.server_port}"
        try:
            browser=BrowserCapture(root,synthetic=True)
            browser.capture(url,[{"type":"click","selector":"#search"},
                {"type":"assert_text","selector":"#results","value":"2 matching tasks"}],"preview","browser")
            api=cap.api("POST",url+"/api/search",body={"query":"search"})
            assert api["status"]==200 and api["response_body"]["count"]==2
            cap.save(api,"preview","api")
        finally:
            server.shutdown();server.server_close();thread.join()
        (root/"verify_search.py").write_text("from search import search\nassert search([\"Search API\",\"Docs\"],\"search\") == [\"Search API\"]\nprint(\"PASS: filters matching tasks\")\nprint(\"Validation complete\")\n")
        terminal=cap.command([sys.executable,"verify_search.py"])
        # Explicit safe display label for this fixed synthetic command, not raw argv.
        terminal["command_label"]="python verify_search.py"
        assert terminal["passed"]
        cap.save(terminal,"preview","terminal")
        diff=cap.diff()
        assert diff["patches"]
        cap.save(diff,"preview","diff")
        scenes=[]
        for kind,caption,targets in [
            ("browser","Search returns two matching tasks",["frame:1","frame:3"]),
            ("api","Inspect the query and JSON response",["request.body","response.body"]),
            ("terminal","The real search assertion passes",["lines:1-2","result"]),
            ("diff","Filter tasks by case-insensitive query",["hunk:1"])]:
            scenes.append({"id":kind,"type":kind,"criteria":["AC-"+str(len(scenes)+1)],
                "caption":caption,"asset":f"captures/{kind}.json",
                "focus":[{"target":t,"effect":"zoom","hold_seconds":4} for t in targets]})
        manifest={"version":1,"task_id":"preview","title":"Task search | DevLoop",
            "revision":git("rev-parse","--short","HEAD"),"criteria":["AC-1","AC-2","AC-3","AC-4"],"scenes":scenes}
        folder,duration=compose(root/".devloop/preview/demo",manifest,cap.policy.revision,args.gsap.resolve())
        info=render(folder,output,args.hyperframes)
        if abs(float(info["format"]["duration"])-duration)>1:
            raise ValueError("Rendered duration mismatch")
        print(f"Rendered synthetic fixture: {duration}s")
if __name__=="__main__": main()
