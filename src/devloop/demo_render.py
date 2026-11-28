"""Generate a deterministic HyperFrames composition from sanitized evidence."""
import hashlib
import html
import json
import shutil
import subprocess
from pathlib import Path
from .demo_manifest import asset, compile_manifest

def esc(value):
    return html.escape(str(value), quote=True)

def pretty(value):
    return json.dumps(value, indent=2, ensure_ascii=False)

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
                panel=f'<img class="camera" src="{name}" width="1280" height="720">'
                transform={"scale":geometry["scale"],"x":geometry["x"],"y":geometry["y"]}
            else:
                if scene["type"]=="api":
                    fields=[("request.url",record.get("url")),("request.body",record.get("request_body")),("response.status",record.get("status")),("response.body",record.get("response_body"))]
                    panel='<div class="camera grid">'+''.join(f'<article class="{"focus" if key==target else ""}"><small>{esc(key)}</small><pre>{esc(pretty(value))}</pre></article>' for key,value in fields)+'</div>'
                elif scene["type"]=="terminal":
                    lines=record["output"].splitlines()
                    a,b=geometry.get("start",0),geometry.get("end",0)
                    # Keep the requested lines visible, without inventing output.
                    start=max(0,a-4) if a else max(0,len(lines)-12)
                    panel='<div class="camera code">'+''.join(f'<div class="{"focus" if a<=n<=b else ""}">{n:03d}  {esc(line)}</div>' for n,line in enumerate(lines[start:start+16],start+1))+f'<div class="{"focus" if target=="result" else ""}">Exit code: {esc(record.get("exit_code"))}</div></div>'
                else:
                    hunks=[]
                    for patch in record["patches"]:
                        current=None
                        for line in patch.splitlines():
                            if line.startswith("@@ "):
                                current=[]
                                hunks.append(current)
                            if current is not None: current.append(line)
                    panel='<div class="camera code">'+''.join(f'<div class="{"added" if line.startswith("+") else "removed" if line.startswith("-") else ""}">{esc(line)}</div>' for line in hunks[geometry["index"]-1][:16])+'</div>'
                transform={"scale":1.12,"x":-70,"y":-40}
            begin=clock
            duration=step["hold_seconds"]+2
            i=clip(f'<header>DEVLOOP / {chapter:02d} / {esc(scene["type"].upper())}</header><div class="panel">{panel}</div><footer>{esc(scene["caption"])}</footer>',duration)
            if step["effect"]=="zoom":
                animations.append(f'tl.to("#scene{i} .camera",{{...{json.dumps(transform)},duration:0.8,ease:"power2.inOut"}},{begin+0.4});')
                animations.append(f'tl.to("#scene{i} .camera",{{scale:1,x:0,y:0,duration:0.6}},{begin+duration-0.6});')
    clip('<div class="intro"><small>EVIDENCE SUMMARY</small><h1>Capture results</h1>'+''.join(f'<p>{esc(s["id"])} · {"captured" if s["capture_passed"] else "not passed / unverified"}</p>' for s in plan["scenes"])+f'<p>Unmapped criteria: {esc(", ".join(plan["unmapped_criteria"]) or "none")}</p><small>Privacy and publication review pending</small></div>',7)
    css="""
*{box-sizing:border-box}body{margin:0;background:#0e1726;color:#e2e8f0;font-family:Arial,sans-serif}
#root,.clip{width:1920px;height:1080px;position:absolute;inset:0;overflow:hidden;background:#0e1726}
header{position:absolute;top:45px;left:100px;color:#5eead4;font-size:32px;font-weight:bold;letter-spacing:3px}
.panel{position:absolute;left:320px;top:130px;width:1280px;height:720px;overflow:hidden;border-radius:12px;background:#182437}
.camera{width:1280px;height:720px;transform-origin:0 0;object-fit:contain}
footer{position:absolute;left:100px;right:100px;bottom:70px;text-align:center;font-size:36px;line-height:1.3}
.intro{padding:130px 160px}.intro h1{font-size:88px;margin:55px 0}.intro p{font-size:40px;margin:22px 0}small{color:#5eead4;font-size:26px;letter-spacing:2px}
.grid{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:18px;padding:22px}
article{background:#243449;padding:22px;overflow:hidden;border:2px solid #475569;border-radius:10px}
pre,.code{font:25px/1.45 monospace;white-space:pre-wrap;overflow-wrap:anywhere}.code{padding:24px;overflow:hidden}
.focus{background:#164e49!important;outline:2px solid #5eead4}.added{color:#86efac}.removed{color:#fca5a5}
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
