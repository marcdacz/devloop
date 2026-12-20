"""Synthetic-only browser evidence: masked stills, never raw video or traces."""
import hashlib
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from .demo_capture import Capture, CaptureError

_KEYS={"ArrowLeft","ArrowRight","ArrowUp","ArrowDown","Enter","Escape","Tab","Home","End","PageUp","PageDown","Backspace"}
_TYPES={"click","fill","assert_text","upload","press"}
_FOCUS_KINDS={"input","action","result"}

class BrowserCapture(Capture):
    def _upload_target(self,raw):
        # Confine upload paths under the workspace root: no symlinks anywhere.
        if not isinstance(raw,str) or not raw:
            raise CaptureError("Invalid upload path")
        parts=Path(raw).parts
        if Path(raw).is_absolute() or ".." in parts:
            raise CaptureError("Invalid upload path")
        root=self.root.resolve()
        candidate=root.joinpath(*parts)
        cursor=root
        for part in parts:
            cursor=cursor/part
            if cursor.is_symlink():
                raise CaptureError("Upload path contains a symlink")
        if not candidate.exists():
            raise CaptureError("Upload path is missing")
        if candidate.is_file():
            return candidate
        if not candidate.is_dir():
            raise CaptureError("Invalid upload path")
        count=total=0
        for dirpath,dirnames,filenames in os.walk(candidate):
            for name in dirnames+filenames:
                if os.path.islink(os.path.join(dirpath,name)):
                    raise CaptureError("Upload tree contains a symlink")
            for name in filenames:
                count+=1
                total+=os.lstat(os.path.join(dirpath,name)).st_size
                if count>500 or total>100*1024*1024:
                    raise CaptureError("Upload tree exceeds limits")
        return candidate

    def capture(self, url, actions, task, scene, *, setup=None, focus=None):
        if not all(isinstance(x,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}",x)
                   for x in (task,scene)):
            raise CaptureError("Invalid task or scene identifier")
        self.policy.url(url)
        origin = urlsplit(url)
        if origin.scheme != "http" or origin.hostname not in {"127.0.0.1","::1"}:
            raise CaptureError("Browser requires numeric HTTP loopback")
        if not isinstance(actions,list) or len(actions)>20:
            raise CaptureError("Invalid browser actions")
        if setup is not None and (not isinstance(setup,list) or len(setup)>20):
            raise CaptureError("Invalid browser setup")
        if focus is not None:
            if not isinstance(focus,dict) or set(focus)-_FOCUS_KINDS:
                raise CaptureError("Invalid browser focus")
            if any(not isinstance(v,str) or not v for v in focus.values()):
                raise CaptureError("Invalid browser focus selector")
            if "action" in focus and not actions:
                raise CaptureError("Focus action requires a recorded action")
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise CaptureError("Install DevLoop browser extra") from None
        frames = []
        blocked = []
        def permitted(target):
            p = urlsplit(target)
            return (p.scheme,p.hostname,p.port)==(origin.scheme,origin.hostname,origin.port) and p.username is None
        def route_request(route):
            if permitted(route.request.url):
                route.continue_()
            else:
                blocked.append(True)
                route.abort()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                try:
                    context = browser.new_context(viewport={"width":1280,"height":720},
                        service_workers="block", accept_downloads=False)
                    context.route("**/*", route_request)
                    context.route_web_socket("**/*", lambda ws: ws.close())
                    page = context.new_page()
                    page.set_default_timeout(5000)
                    response = page.goto(url,wait_until="load",timeout=10000)
                    if response is None or not response.ok:
                        raise CaptureError("Fixture navigation failed")
                    def frame():
                        if blocked or not permitted(page.url) or len(context.pages)!=1 or len(page.frames)!=1:
                            raise CaptureError("Unsupported browser navigation or embedded frame")
                        # Validate as CSS, not Playwright's extended selector syntax.
                        page.evaluate("(selectors) => selectors.forEach(s => document.querySelectorAll(s))",
                                      list(self.policy.browser_selectors))
                        masks = [page.locator("css="+s) for s in self.policy.browser_selectors]
                        data = page.screenshot(mask=masks,mask_color="#000000",
                            animations="disabled",caret="hide",timeout=5000)
                        if blocked or not permitted(page.url) or len(page.frames)!=1 or len(context.pages)!=1:
                            raise CaptureError("Browser changed during capture")
                        frames.append(data)
                    def wait_spec(raw):
                        # Optional post-action waits: mapping or non-empty list of mappings.
                        if raw is None:
                            return []
                        if isinstance(raw,dict):
                            raw=[raw]
                        if not isinstance(raw,list) or not raw:
                            raise CaptureError("Invalid browser wait")
                        specs=[]
                        for w in raw:
                            if not isinstance(w,dict) or set(w)-{"selector","state","timeout"}:
                                raise CaptureError("Invalid browser wait")
                            selector=w.get("selector")
                            if not isinstance(selector,str) or not selector:
                                raise CaptureError("Invalid wait selector")
                            state=w.get("state","visible")
                            if state not in {"visible","hidden","loaded"}:
                                raise CaptureError("Invalid wait state")
                            timeout=w.get("timeout",5000)
                            if isinstance(timeout,bool) or not isinstance(timeout,int) or not 100<=timeout<=30000:
                                raise CaptureError("Invalid wait timeout")
                            # Validate as CSS, not Playwright's extended selector syntax.
                            page.evaluate("s => document.querySelectorAll(s).length",selector)
                            specs.append((selector,state,timeout))
                        return specs
                    def run(action):
                        if not isinstance(action,dict) or action.get("type") not in _TYPES:
                            raise CaptureError("Unsupported browser action")
                        waits=wait_spec(action.get("wait"))
                        kind=action["type"]
                        if kind=="press":
                            key=action.get("key")
                            if not isinstance(key,str) or key not in _KEYS:
                                raise CaptureError("Invalid key press")
                            page.keyboard.press(key)
                        else:
                            selector=action.get("selector")
                            if not isinstance(selector,str) or not selector:
                                raise CaptureError("Invalid action selector")
                            # Validate as CSS, not Playwright's extended selector syntax.
                            page.evaluate("s => document.querySelectorAll(s).length",selector)
                            locator=page.locator("css="+selector)
                            if kind=="click":
                                locator.click()
                            elif kind=="fill":
                                locator.fill(action["value"])
                            elif kind=="assert_text":
                                from playwright.sync_api import expect
                                expect(locator).to_contain_text(action["value"],timeout=5000)
                            else:
                                locator.set_input_files(str(self._upload_target(action.get("path"))))
                        # Waits run after the action, before the frame and focus measurement.
                        for selector,state,timeout in waits:
                            if state=="loaded":
                                # Decoded AND actually presented: viewers may keep loaded
                                # images at opacity 0 (or zero-sized) until a state flip.
                                page.wait_for_function(
                                    "sel => { const els=[...document.querySelectorAll(sel)];"
                                    " return els.length > 0 && els.every(e => e.tagName !== 'IMG'"
                                    " || (e.complete && e.naturalWidth > 0"
                                    " && parseFloat(getComputedStyle(e).opacity || '1') > 0"
                                    " && e.getBoundingClientRect().width > 0"
                                    " && e.getBoundingClientRect().height > 0)); }",
                                    arg=selector,timeout=timeout)
                                # Paint settle: let the browser composite the newly-opaque
                                # image so the immediately-following screenshot includes it.
                                page.evaluate("() => new Promise(resolve => requestAnimationFrame"
                                              "(() => requestAnimationFrame(() => resolve(true))))")
                            else:
                                page.locator("css="+selector).wait_for(state=state,timeout=timeout)
                    def focus_box(selector):
                        # Observed bounds only; never invent missing or clipped geometry.
                        box=page.locator("css="+selector).bounding_box()
                        if box is None or box["width"]<=0 or box["height"]<=0:
                            raise CaptureError("Focus target has no observable bounds")
                        x,y,w,h=box["x"],box["y"],box["width"],box["height"]
                        if x<0 or y<0 or x+w>viewport["width"] or y+h>viewport["height"]:
                            raise CaptureError("Focus target outside viewport")
                        return {"x":round(x,2),"y":round(y,2),"width":round(w,2),"height":round(h,2)}
                    if focus:
                        page.evaluate("(selectors) => selectors.forEach(s => document.querySelectorAll(s))",
                                      list(focus.values()))
                    viewport=page.viewport_size
                    focus_boxes={}
                    for action in setup or []:
                        run(action)
                    frame()
                    if focus and "input" in focus:
                        focus_boxes["input"]=focus_box(focus["input"])
                    for index,action in enumerate(actions):
                        run(action)
                        frame()
                        if index==0 and focus and "action" in focus:
                            focus_boxes["action"]=focus_box(focus["action"])
                    if focus and "result" in focus:
                        focus_boxes["result"]=focus_box(focus["result"])
                    context.close()
                finally:
                    browser.close()
        except CaptureError:
            raise
        except Exception:
            raise CaptureError("Browser action or masking failed") from None
        # Persist only after every action and masking operation succeeds.
        folder=self.root/".devloop"/task/"demo"/"captures"
        for parent in (folder,*folder.parents):
            if parent==self.root:
                break
            if parent.is_symlink():
                raise CaptureError("Unsafe artifact directory")
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        target=folder/scene
        target.mkdir(mode=0o700)
        try:
            evidence=[]
            for i,data in enumerate(frames):
                name=f"frame-{i:03d}.png"
                with (target/name).open("xb") as f:
                    f.write(data)
                evidence.append({"asset":f"{scene}/{name}","sha256":hashlib.sha256(data).hexdigest()})
            extra={}
            if focus is not None:
                extra["focus"]={"viewport":{"width":viewport["width"],"height":viewport["height"]},
                                **focus_boxes}
            record=self.record("browser",passed=True,frames=evidence,actions_count=len(actions),**extra)
            return self.save(record,task,scene)
        except Exception:
            import shutil
            shutil.rmtree(target)
            raise
