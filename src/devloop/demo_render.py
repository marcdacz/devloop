"""Generate a deterministic HyperFrames composition from sanitized evidence."""
import hashlib
import html
import json
import shutil
import subprocess
from pathlib import Path
from .demo_manifest import asset, compile_manifest, camera

def esc(value):
    return html.escape(str(value), quote=True)

def pretty(value):
    return json.dumps(value, indent=2, ensure_ascii=False)

def window(kind, panel, toolbar=""):
    titles={"browser":"Chrome · Browser","api":"API Client · Postman-style",
            "terminal":"Terminal — zsh","diff":"Source Control · Changes"}
    return ('<div class="app-window '+kind+'"><div class="titlebar">'
            '<span class="lights"><i></i><i></i><i></i></span>'
            '<span>'+titles[kind]+'</span></div>'+toolbar+
            '<div class="viewport">'+panel+'</div></div>')

def browser_overlay(rect, phase):
    x,y,w,h=rect
    left=max(3,x-6); top=max(3,y-6)
    right=min(1277,x+w+6); bottom=min(717,y+h+6)
    color="green" if phase=="assertion" else "amber" if phase in ("before_click","before_fill") else "blue"
    cursor=""
    if phase=="before_click":
        cursor=f'<g class="pointer" transform="translate({x+w/2} {y+h/2})"><circle class="ripple" r="19" fill="none" stroke="#fbbf24" stroke-width="4"/><path d="M0 0 L0 26 L7 19 L13 29 L18 26 L12 16 L23 15 Z" fill="white" stroke="#111827" stroke-width="2"/></g>'
    return (f'<svg class="overlay {color}" viewBox="0 0 1280 720">'
            f'<path class="shade" fill-rule="evenodd" d="M0 0H1280V720H0Z M{left} {top}H{right}V{bottom}H{left}Z"/>'
            f'<rect class="outline" x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" rx="7"/>{cursor}</svg>')

def compose(root, manifest, policy_revision, gsap_path):
    root=Path(root).resolve()
    plan=compile_manifest(root,manifest,policy_revision)
    folder=root/"composition"
    folder.mkdir(mode=0o700)
    shutil.copyfile(gsap_path,folder/"gsap.min.js")
    clips=[]; animations=[]; clock=0
    def clip(body,duration):
        nonlocal clock
        i=len(clips)
        clips.append(f'<section id="scene{i}" class="clip" data-start="{clock}" data-duration="{duration}" data-track-index="1">{body}</section>')
        clock+=duration
        return i
    clip(f'<div class="intro"><small>DEVLOOP / DEMO</small><h1>{esc(plan["title"])}</h1><p>Task {esc(plan["task_id"])} · {esc(plan["revision"])}</p></div>',4)
    clip('<div class="intro"><small>AGENDA</small>'+''.join(f'<p>{i+1:02d} · {esc(s["caption"])}</p>' for i,s in enumerate(plan["scenes"]))+'</div>',6)
    for chapter,scene in enumerate(plan["scenes"],1):
        raw=asset(root,scene["asset"]).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=scene["sha256"]:
            raise ValueError("Capture changed")
        record=json.loads(raw)
        for step in scene["focus"]:
            target=step["target"]; geometry=step["geometry"]
            if scene["type"]=="browser":
                frame=record["frames"][int(target.split(":")[1])]
                source=asset(root,"captures/"+frame["asset"])
                data=source.read_bytes()
                if hashlib.sha256(data).hexdigest()!=frame["sha256"]:
                    raise ValueError("Browser frame changed")
                name=f'frame-{len(clips)}.png'
                (folder/name).write_bytes(data)
                phase=frame.get("phase")
                panel=f'<div class="camera"><img src="{name}" width="1280" height="720">{browser_overlay(frame["focus"],phase)}</div>'
                toolbar='<div class="tabs"><span>◉  Task search  ×</span> ＋</div><div class="address">‹　›　⟳　<span>'+esc(record.get("url","Local fixture"))+'</span></div>'
                transform=camera(frame["focus"],zoom=1.5)
                panel=window("browser",panel,toolbar)
            else:
                toolbar=""
                if scene["type"]=="api":
                    method=esc(record.get("method",""))
                    url=esc(record.get("url",""))
                    status=esc(record.get("status",""))
                    toolbar=f'<div class="tabs"><span>＋ Request</span></div><div class="requestbar"><b>{method}</b><span class="{"focus" if target=="request.url" else ""}">{url}</span><strong>Send</strong></div>'
                    panel='<div class="camera api-layout">'
                    panel+=f'<article class="{"focus" if target=="request.body" else ""}"><div class="pane-tabs">Params　 Authorization　 Headers　 <b>Body</b></div><div class="subtab">raw　 JSON</div><pre>{esc(pretty(record.get("request_body")))}</pre></article>'
                    panel+=f'<article class="{"focus" if target=="response.body" else ""}"><div class="pane-tabs">Body　 Cookies　 Headers <b class="status {"focus" if target=="response.status" else ""}">{status} {"OK" if record.get("status")==200 else ""}</b></div><div class="subtab">Pretty　 JSON</div><pre>{esc(pretty(record.get("response_body")))}</pre></article></div>'
                elif scene["type"]=="terminal":
                    lines=record["output"].splitlines()
                    a,b=geometry.get("start",0),geometry.get("end",0)
                    start=max(0,a-3) if a else max(0,len(lines)-10)
                    shown=lines[start:start+12]
                    if a and b>start+12:
                        raise ValueError("Terminal focus exceeds visible range; split scene")
                    label=record.get("command_label")
                    prompt='<div class="prompt">devloop@fixture ~ % '+esc(label if label else "[command not recorded]")+'</div>'
                    panel='<div class="camera code terminal-code">'+prompt+''.join(f'<div class="{"focus" if a<=n<=b else ""}">{esc(line)}</div>' for n,line in enumerate(shown,start+1))+f'<div class="{"focus" if target=="result" else ""}">Exit code: {esc(record.get("exit_code"))}</div><div class="prompt">devloop@fixture ~ % <span class="cursor">▌</span></div></div>'
                else:
                    hunks=[]
                    for patch in record["patches"]:
                        current=None
                        filename="Changed file"
                        for line in patch.splitlines():
                            if line.startswith("+++ "): filename=line[4:]
                            if line.startswith("@@ "):
                                current=[]
                                hunks.append((filename,current))
                            if current is not None: current.append(line)
                    filename,lines=hunks[geometry["index"]-1]
                    if len(lines)>16:
                        raise ValueError("Diff hunk exceeds visible range; split capture")
                    toolbar='<div class="tabs"><span>'+esc(filename)+'　 M</span></div>'
                    panel='<div class="camera code diff-code">'+''.join(f'<div class="{"added focus" if line.startswith("+") else "removed" if line.startswith("-") else ""}"><span class="line-number">{n:02d}</span>{esc(line)}</div>' for n,line in enumerate(lines,1))+'</div>'
                transform={"scale":1,"x":0,"y":0}
                panel=window(scene["type"],panel,toolbar)
            begin=clock
            duration=step["hold_seconds"]+2
            i=clip(f'<header>DEVLOOP / {chapter:02d} / {esc(scene["type"].upper())}</header><div class="panel">{panel}</div><footer>{esc(scene["caption"])}</footer>',duration)
            if scene["type"]=="browser":
                animations.append(f'tl.fromTo("#scene{i} .overlay",{{opacity:0}},{{opacity:1,duration:0.3}},{begin+0.2});')
                if phase=="before_click":
                    animations.append(f'tl.fromTo("#scene{i} .ripple",{{opacity:0,scale:0.5,transformOrigin:"center"}},{{opacity:1,scale:1.5,duration:0.35}},{begin+duration-1.2});')
            else:
                animations.append(f'tl.fromTo("#scene{i} .focus",{{opacity:0.65}},{{opacity:1,duration:0.4}},{begin+0.2});')
            if step["effect"]=="zoom" and scene["type"]=="browser":
                animations.append(f'tl.to("#scene{i} .camera",{{...{json.dumps(transform)},duration:0.8,ease:"power2.inOut"}},{begin+0.4});')
                animations.append(f'tl.to("#scene{i} .camera",{{scale:1,x:0,y:0,duration:0.6}},{begin+duration-0.6});')
    clip('<div class="intro thanks"><h1>Thanks</h1></div>',7)
    # Keep review evidence out of the presentation, not out of the review workflow.
    (folder/"review.json").write_text(json.dumps(plan,indent=2),encoding="utf-8")
    css="""
*{box-sizing:border-box}body{margin:0;background:#0e1726;color:#e2e8f0;font-family:Arial,sans-serif}
#root,.clip{width:1920px;height:1080px;position:absolute;inset:0;overflow:hidden;background:#0e1726}
header{position:absolute;top:45px;left:100px;color:#5eead4;font-size:32px;font-weight:bold;letter-spacing:3px}
.panel{position:absolute;left:240px;top:105px;width:1440px;height:850px}
.app-window{width:1280px;margin:auto;border:2px solid #526176;border-radius:15px;overflow:hidden;background:#202936;box-shadow:0 18px 42px #0008}
.titlebar{height:44px;display:flex;align-items:center;justify-content:center;position:relative;background:#303946;color:#dce4ed;font-size:23px;font-weight:bold}
.lights{position:absolute;left:18px;display:flex;gap:11px}.lights i{width:15px;height:15px;border-radius:50%;background:#ff5f57}.lights i:nth-child(2){background:#febc2e}.lights i:nth-child(3){background:#28c840}
.tabs{height:38px;background:#202833;padding:4px 20px;font-size:20px;color:#9caebf}.tabs span{display:inline-block;background:#394553;padding:5px 20px;border-radius:7px 7px 0 0;color:#fff}
.address,.requestbar{height:48px;display:flex;align-items:center;gap:16px;padding:5px 20px;background:#394553;font-size:24px}
.address span,.requestbar span{flex:1;min-width:0;overflow-wrap:anywhere;border-radius:8px;background:#17212e;padding:7px 16px;color:#e6edf5;font-size:22px}
.requestbar b{color:#f6a34a}.requestbar strong{background:#f16b32;color:white;padding:6px 20px;border-radius:6px}
.viewport{position:relative;width:1280px;height:720px;overflow:hidden;background:#182437}
.camera{position:relative}.camera img{display:block}.overlay{position:absolute;inset:0;width:1280px;height:720px;pointer-events:none}.shade{fill:#000;opacity:.42}.outline{fill:none;stroke:#60a5fa;stroke-width:5}.amber .outline{stroke:#fbbf24}.green .outline{stroke:#4ade80}.ripple{opacity:0}
.api .viewport{height:660px}.api-layout{display:flex;flex-direction:column;height:660px!important;background:#1c232c;padding:12px;gap:12px}.api-layout article{flex:1;min-height:0;padding:12px 20px;background:#222b36}.pane-tabs{font-size:22px;color:#acb8c7;border-bottom:1px solid #526176;padding-bottom:8px}.pane-tabs b{color:#ff9b65}.status{float:right;color:#86efac!important}.subtab{font-size:19px;color:#9caebf;margin-top:6px}.api-layout pre{font-size:24px;margin:8px 0;line-height:1.25}
.terminal .viewport{background:#10141b}.terminal-code{background:#10141b;padding:45px!important;font-size:34px!important;line-height:1.6!important}.prompt{color:#91cafa}.cursor{color:#dbeafe}
.diff-code{font-size:32px!important;line-height:1.55!important;background:#151d28}.line-number{display:inline-block;color:#8290a3;width:65px;user-select:none}.diff-code .added{background:#143c2c}.diff-code .removed{background:#48232a}
.thanks{height:100%;display:flex;align-items:center;justify-content:center}.thanks h1{font-size:110px}

.camera{width:1280px;height:720px;transform-origin:0 0;object-fit:contain}
footer{position:absolute;left:100px;right:100px;bottom:35px;text-align:center;font-size:36px;line-height:1.3}
.intro{padding:130px 160px}.intro h1{font-size:88px;margin:55px 0}.intro p{font-size:40px;margin:22px 0}small{color:#5eead4;font-size:26px;letter-spacing:2px}
.grid{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:18px;padding:22px}
article{background:#243449;padding:22px;overflow:hidden;border:2px solid #475569;border-radius:10px}
pre,.code{font:25px/1.45 monospace;white-space:pre-wrap;overflow-wrap:anywhere}.code{padding:24px;overflow:hidden}
.focus{background:#164e49!important;outline:3px solid #5eead4;outline-offset:-3px}.added{color:#86efac}.removed{color:#fca5a5}
"""
    document=f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style><script src="gsap.min.js"></script></head><body><div id="root" data-composition-id="root" data-start="0" data-duration="{clock}" data-width="1920" data-height="1080">{"".join(clips)}</div><script>window.__timelines=window.__timelines||{{}};const tl=gsap.timeline({{paused:true}});{"".join(animations)}window.__timelines["root"]=tl;</script></body></html>'
    (folder/"index.html").write_text(document,encoding="utf-8")
    return folder,clock

def render(folder, output, executable="hyperframes"):
    folder=Path(folder).resolve()
    output=Path(output).resolve()
    subprocess.run([executable,"render",str(folder),"--output",str(output),"--fps","30","--quality","standard"],cwd=folder,check=True,timeout=1800)
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(output)],timeout=30))
    videos=[s for s in info["streams"] if s["codec_type"]=="video"]
    if len(videos)!=1 or videos[0]["width"]!=1920 or videos[0]["height"]!=1080 or videos[0]["codec_name"]!="h264" or videos[0]["avg_frame_rate"]!="30/1":
        raise ValueError("Unexpected video format")
    return info
