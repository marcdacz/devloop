"""Synthetic-only browser evidence: masked stills, never raw video or traces."""
import hashlib
import re
from urllib.parse import urlsplit
from .demo_capture import Capture, CaptureError

class BrowserCapture(Capture):
    def capture(self, url, actions, task, scene):
        if not all(isinstance(x,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}",x)
                   for x in (task,scene)):
            raise CaptureError("Invalid task or scene identifier")
        self.policy.url(url)
        origin = urlsplit(url)
        if origin.scheme != "http" or origin.hostname not in {"127.0.0.1","::1"}:
            raise CaptureError("Browser requires numeric HTTP loopback")
        if not isinstance(actions,list) or len(actions)>20:
            raise CaptureError("Invalid browser actions")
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
                    def frame(focus_selector=None, phase=None):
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
                        focus = None
                        if focus_selector is not None:
                            rect = page.locator("css="+focus_selector).bounding_box()
                            if rect is None:
                                raise CaptureError("Focus target not visible")
                            x,y = max(0,rect["x"]),max(0,rect["y"])
                            right,bottom = min(1280,rect["x"]+rect["width"]),min(720,rect["y"]+rect["height"])
                            if right<=x or bottom<=y:
                                raise CaptureError("Focus target outside viewport")
                            focus = [x,y,right-x,bottom-y]
                        frames.append((data,focus,phase))
                    frame()
                    for action in actions:
                        if not isinstance(action,dict) or action.get("type") not in {"click","fill","assert_text"}:
                            raise CaptureError("Unsupported browser action")
                        selector=action.get("selector")
                        if not isinstance(selector,str) or not selector:
                            raise CaptureError("Invalid action selector")
                        page.evaluate("s => document.querySelectorAll(s).length",selector)
                        locator=page.locator("css="+selector)
                        if action["type"] in {"click","fill"}:
                            locator.scroll_into_view_if_needed()
                            frame(selector, "before_"+action["type"])
                        if action["type"]=="click":
                            locator.click()
                        elif action["type"]=="fill":
                            locator.fill(action["value"])
                        else:
                            from playwright.sync_api import expect
                            expect(locator).to_contain_text(action["value"],timeout=5000)
                        frame(action.get("focus_selector", selector), "assertion" if action["type"]=="assert_text" else "after_action")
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
            for i,(data,focus,phase) in enumerate(frames):
                name=f"frame-{i:03d}.png"
                with (target/name).open("xb") as f:
                    f.write(data)
                evidence.append({"asset":f"{scene}/{name}","sha256":hashlib.sha256(data).hexdigest()})
                if focus is not None:
                    evidence[-1]["focus"]=focus
                    evidence[-1]["phase"]=phase
            record=self.record("browser",passed=True,frames=evidence,actions_count=len(actions),url=self.policy.url(url))
            return self.save(record,task,scene)
        except Exception:
            import shutil
            shutil.rmtree(target)
            raise
