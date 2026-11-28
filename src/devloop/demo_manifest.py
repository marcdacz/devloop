"""Validated scene manifests and focus geometry for deterministic demo rendering."""
import hashlib
import json
import math
import re
from pathlib import Path

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")
KINDS = {"browser", "api", "terminal", "diff"}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def text(value):
    return isinstance(value,str) and bool(value.strip()) and len(value)<=500

def asset(root, relative):
    require(isinstance(relative,str) and not "\\" in relative, "Invalid asset")
    parts=relative.split("/")
    require(parts[0]=="captures" and all(p not in ("",".","..") for p in parts), "Unsafe asset path")
    path=root
    for part in parts:
        path=path/part
        require(not path.is_symlink(), "Symlink asset")
    require(path.is_file() and path.resolve().is_relative_to(root), "Missing asset")
    require(path.stat().st_size<=16*1024*1024, "Asset too large")
    return path

def camera(rect, width=1280, height=720, zoom=1.5):
    require(isinstance(rect,(list,tuple)) and len(rect)==4 and all(type(x) in (int,float) and math.isfinite(x) for x in rect), "Invalid focus rectangle")
    x,y,w,h=rect
    require(w>0 and h>0 and x>=0 and y>=0 and x+w<=width and y+h<=height, "Focus outside panel")
    require(type(zoom) in (int,float) and 1<=zoom<=2, "Invalid zoom")
    # Keep the full target visible and the camera inside the capture.
    z=min(zoom,width/w,height/h)
    cx=min(max(x+w/2,width/(2*z)),width-width/(2*z))
    cy=min(max(y+h/2,height/(2*z)),height-height/(2*z))
    return {"scale":z,"x":width/2-cx*z,"y":height/2-cy*z}

def focus_target(record, target):
    kind=record["type"]
    require(isinstance(target,str), "Invalid focus target")
    if kind=="browser":
        m=re.fullmatch(r"frame:(\d+)",target)
        require(m is not None,"Browser focus requires a frame")
        i=int(m[1]); frames=record["frames"]
        require(i<len(frames) and "focus" in frames[i],"Missing browser focus geometry")
        return camera(frames[i]["focus"])
    if kind=="terminal":
        if target=="result":
            return {"section":"result"}
        m=re.fullmatch(r"lines:(\d+)-(\d+)",target)
        require(m is not None,"Invalid terminal focus")
        a,b=map(int,m.groups())
        require(1<=a<=b<=len(record["output"].splitlines()),"Terminal range outside output")
        return {"section":"output","start":a,"end":b}
    if kind=="api":
        allowed={"request.body":"request_body","response.body":"response_body","response.status":"status","request.url":"url"}
        require(target in allowed and record.get(allowed[target]) is not None,"Missing API focus target")
        return {"section":target}
    if kind=="diff":
        m=re.fullmatch(r"hunk:(\d+)",target)
        require(m is not None,"Invalid diff focus")
        count=sum(1 for p in record["patches"] for line in p.splitlines() if line.startswith("@@ "))
        require(1<=int(m[1])<=count,"Unknown diff hunk")
        return {"section":"hunk","index":int(m[1])}
    raise ValueError("Unsupported scene type")

def compile_manifest(root, manifest, policy_revision):
    root=Path(root).resolve()
    require(isinstance(manifest,dict) and manifest.get("version")==1,"Unsupported manifest")
    require(isinstance(manifest.get("task_id"),str) and ID.fullmatch(manifest["task_id"]),"Invalid task ID")
    require(text(manifest.get("title")) and text(manifest.get("revision")),"Missing title or revision")
    criteria=manifest.get("criteria")
    require(isinstance(criteria,list) and criteria and all(isinstance(c,str) and ID.fullmatch(c) for c in criteria),"Missing acceptance criteria")
    require(len(set(criteria))==len(criteria),"Duplicate criteria")
    scenes=manifest.get("scenes")
    require(isinstance(scenes,list) and 1<=len(scenes)<=30,"Invalid scene count")
    result=[]; seen=set(); mapped=set()
    for scene in scenes:
        require(isinstance(scene,dict),"Invalid scene")
        sid=scene.get("id")
        require(isinstance(sid,str) and ID.fullmatch(sid) and sid not in seen,"Invalid or duplicate scene ID")
        seen.add(sid)
        kind=scene.get("type")
        require(kind in KINDS and text(scene.get("caption")),"Invalid scene type or caption")
        cs=scene.get("criteria")
        require(isinstance(cs,list) and cs and all(isinstance(c,str) and c in criteria for c in cs),"Unknown scene criterion")
        path=asset(root,scene.get("asset"))
        require(path.suffix==".json","Expected capture record")
        raw=path.read_bytes()
        record=json.loads(raw)
        require(record.get("type")==kind and record.get("policy_revision")==policy_revision,"Evidence mismatch")
        require(record.get("redaction")=="applied_not_verified","Missing redaction metadata")
        if kind=="browser":
            require(isinstance(record.get("frames"),list) and record["frames"],"Missing browser frames")
            for frame in record["frames"]:
                image=asset(root,"captures/"+frame["asset"])
                require(image.suffix==".png" and hashlib.sha256(image.read_bytes()).hexdigest()==frame["sha256"],"Browser asset integrity failure")
        focus=scene.get("focus",[])
        require(isinstance(focus,list) and 1<=len(focus)<=8,"Focus steps required")
        steps=[]
        for step in focus:
            require(isinstance(step,dict) and step.get("effect") in {"zoom","spotlight"},"Invalid focus effect")
            hold=step.get("hold_seconds",3)
            require(type(hold) in (int,float) and math.isfinite(hold) and 1<=hold<=10,"Invalid hold duration")
            steps.append({"target":step.get("target"),"effect":step["effect"],"hold_seconds":hold,
                          "geometry":focus_target(record,step.get("target"))})
        mapped.update(cs)
        result.append({"id":sid,"type":kind,"caption":scene["caption"],"criteria":cs,
                       "asset":scene["asset"],"sha256":hashlib.sha256(raw).hexdigest(),
                       "focus":steps,"capture_passed":record.get("passed") is True})
    return {"version":1,"title":manifest["title"],"task_id":manifest["task_id"],
            "revision":manifest["revision"],"policy_revision":policy_revision,
            "width":1920,"height":1080,"fps":30,"scenes":result,
            "unmapped_criteria":sorted(set(criteria)-mapped),
            "publication_status":"blocked_pending_review",
            "privacy_verified":False}
