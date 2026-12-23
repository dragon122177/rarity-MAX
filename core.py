"""Data-only finish profiles and a staged Unity composer. Never writes live game files."""
import base64
import copy
import hashlib
import io
import json
import math
import os
import re
import tempfile
import uuid
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageOps

VERSION = 1  # local staging plan / editable profile
MODULE_VERSION = 3
LEGACY_SLOTS = ("normal", "glossy", "royal", "millennium")
STYLE_NAMES = {"normal": ("NormalStyle",), "glossy": ("ShineStyle",), "royal": ("RoyalStyle", "SecretStyle"),
               "millennium": ("MilleniumStyle", "MillenniumStyle"),
               "manga-glossy": ("MangaShineStyle",), "manga-royal": ("MangaRoyalStyle",)}
ORIGINAL_RARITIES = (*STYLE_NAMES, "all-native")
LEGACY_RARITIES = (*LEGACY_SLOTS, "all")
def expand_original(selector):
    # 'all' retains its historic meaning even when an older module is re-exported.
    return LEGACY_SLOTS if selector == "all" else tuple(STYLE_NAMES) if selector == "all-native" else (selector,)

GHOST = {"_HighlightAmp": 2, "_HighlightRotation": -45, "_HoloBrightness": 1,
         "_IllustBrightness": 0, "_IllustContrast": -2, "_IllustHoloPower": 3}
PRESETS = {
    "native-normal": {"name":"Normal (native)", "native":"normal"},
    "native-glossy": {"name":"Glossy (native)", "native":"glossy"},
    "native-royal": {"name":"Royal (native)", "native":"royal"},
    "native-manga-glossy": {"name":"Manga Glossy (native)", "native":"manga-glossy"},
    "native-manga-royal": {"name":"Manga Royal (native)", "native":"manga-royal"},
    "millennium-visual": {"name":"Millennium-inspired (static)", "native":"millennium", "pattern":"diamond",
                          "colors":["#a88327","#f7dc85","#fff9d3"], "strength":0.42},
    "native-millennium": {"name":"Millennium (native)", "native":"millennium"},
    "royal-visual": {"name":"Royal-inspired (static)", "native":"royal", "pattern":"rainbow",
                     "colors":["#ffe792","#b3e9ed","#dcb6ff","#ffffff"], "strength":0.38},
    "ghost": {"name":"Ghost", "native":"glossy", "floats":GHOST,
              "pattern":"rainbow", "colors":["#e4e8f5","#a7b7d4","#ffffff"], "strength":0.50},
    "vcvh-ghost-material": {"name":"VCVH Ghost (native property experiment)", "native":"glossy", "floats":copy.deepcopy(GHOST)},
    "diamond": {"name":"Diamond", "native":"royal", "pattern":"diamond",
                "colors":["#a0d8ed","#ffffff","#7383ad"], "strength":0.44},
    "ruby": {"name":"Ruby", "native":"royal", "pattern":"diamond",
             "colors":["#59162a","#ed647c","#ffe1e8"], "strength":0.42},
    "platinum": {"name":"Platinum", "native":"glossy", "pattern":"lines",
                 "colors":["#767c8a","#ffffff","#b6c5d5"], "strength":0.38},
}
PATTERNS = ("none", "diamond", "rhombus", "rainbow", "lines", "stars")
MAX_IMAGE = 8 * 1024 * 1024
MAX_PIXELS = 16_777_216

def initial_profile():
    return {"format":"VCVH.RarityProfile", "version":VERSION,
            "presets":copy.deepcopy(PRESETS), "assignments":[], "global":[]}

def read_json(path):
    p = Path(path)
    if p.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("JSON exceeds 64 MiB")
    return json.loads(p.read_text(encoding="utf-8-sig"))

def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")

def require_id(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value):
        raise ValueError(f"Invalid identifier: {value!r}")
    return value

def finite(x):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or abs(x)>1e6:
        raise ValueError("Expected finite numeric property")
    return float(x)

def embedded_image(data):
    if not isinstance(data,str) or len(data)>MAX_IMAGE*2:
        raise ValueError("Embedded image exceeds limit")
    raw=base64.b64decode(data,validate=True)
    if len(raw)>MAX_IMAGE: raise ValueError("Embedded image exceeds limit")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("PNG","JPEG","WEBP"): raise ValueError("Embedded foil must be PNG, JPEG or WebP")
        if im.width*im.height>MAX_PIXELS: raise ValueError("Embedded image exceeds pixel limit")
        return im.convert("RGBA")

def validate_profile(p):
    if p.get("format")!="VCVH.RarityProfile" or p.get("version") not in (VERSION, 2, MODULE_VERSION):
        raise ValueError("Unsupported rarity profile")
    if "moduleId" in p and (p["version"]!=MODULE_VERSION or not isinstance(p["moduleId"],str) or not re.fullmatch(r"[0-9a-f]{32}",p["moduleId"])):
        raise ValueError("Invalid rarity module identifier")
    if p["version"] >= 2 and p.get("scope") not in ("cards","global"):
        raise ValueError("Native module requires an explicit module scope")
    if p.get("scope")=="global" and (p["version"]<2 or p["assignments"] or not p["global"]):
        raise ValueError("Global module requires only explicitly selected shared slots")
    allowed_slots=LEGACY_SLOTS if p["version"]==2 else STYLE_NAMES
    allowed_selectors=LEGACY_RARITIES if p["version"]==2 else (*ORIGINAL_RARITIES, "all")
    presets=p["presets"]
    if p["version"] >= 2 and (not 1<=len(presets)<=512 or not 1<=len(p["assignments"])+len(p["global"])<=4096):
        raise ValueError("Native module exceeds preset or assignment limits")
    for key,v in presets.items():
        require_id(key)
        if p["version"] >= 2:
            if not isinstance(v.get("name"),str) or not v["name"].strip() or len(v["name"])>160 or any(ord(c)<32 for c in v["name"]):
                raise ValueError("Invalid preset name")
            if len(v.get("floats",{}))>512 or len(v.get("materialColors",{}))>512:
                raise ValueError("Too many material properties")
        if v["native"] not in allowed_slots: raise ValueError("Unknown native style")
        if v.get("pattern","none") not in PATTERNS: raise ValueError("Unknown pattern")
        colors=v.get("colors",["#ffffff"])
        if not 1<=len(colors)<=16: raise ValueError("Expected 1-16 colors")
        for color in colors: ImageColor.getrgb(color)
        if not 0<=finite(v.get("strength",.4))<=1: raise ValueError("Strength must be 0-1")
        for k,x in v.get("floats",{}).items():
            require_id(k); finite(x)
        for k,x in v.get("materialColors",{}).items():
            require_id(k)
            if not isinstance(x,list) or len(x)!=4: raise ValueError("Material color is RGBA")
            for c in x: finite(c)
        if "textureProperty" in v: require_id(v["textureProperty"])
        if v.get("image"): embedded_image(v["image"])
    for a in p["assignments"]:
        require_id(a["cardId"])
        if a.get("bundle") and not re.fullmatch(r"[0-9a-fA-F]{8}",a["bundle"]): raise ValueError("Expected exact eight-hex bundle code")
        if a.get("overframeBundle") and not re.fullmatch(r"[0-9a-fA-F]{8}",a["overframeBundle"]): raise ValueError("Expected exact eight-hex Overframe bundle code")
        if a.get("mode","static") not in ("static","native"): raise ValueError("Unknown assignment mode")
        if "originalRarity" in a and a["originalRarity"] not in allowed_selectors:
            raise ValueError("Unknown original rarity")
        if p["version"] >= 2:
            if a.get("mode") != "native" or a.get("originalRarity") not in allowed_selectors:
                raise ValueError("Native module requires an explicit original rarity")
            if not re.fullmatch(r"[1-9][0-9]{0,9}",a["cardId"]):
                raise ValueError("Expected the numeric catalog art ID")
            if a.get("modId"):
                raise ValueError("Native modules must be independent of artwork mods")
        if p.get("scope")=="cards" and not a.get("bundle"): raise ValueError("Exported card mods require verified catalog bundle identity")
        if a.get("modId"): require_id(a["modId"])
        if a["preset"] not in presets: raise ValueError("Unknown preset")
    if p.get("scope")=="cards" and p["global"]: raise ValueError("Card-only mod cannot edit global materials")
    if p.get("scope")=="global" and len({a["slot"] for a in p["global"]})!=len(p["global"]):
        raise ValueError("Duplicate global slot")
    for a in p["global"]:
        if a["slot"] not in allowed_slots or a["preset"] not in presets:
            raise ValueError("Unknown global slot or preset")
    return p

def hash_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def bundle(path):
    import UnityPy
    env=UnityPy.load(str(path))
    roots=list(env.files.values())
    if len(roots)!=1 or type(roots[0]).__name__!="BundleFile" or roots[0].signature!="UnityFS":
        raise ValueError("Expected a single UnityFS bundle")
    return env,roots[0]

def asset_name(o):
    return Path(o.assets_file.name).name

def objects(env, type_name, name=None, asset=None):
    for o in env.objects:
        if o.type.name!=type_name or (asset and asset_name(o)!=asset): continue
        try:
            # peek_name avoids decoding texture pixel data and unrelated material trees.
            n=o.peek_name() or o.read().m_Name
        except Exception:
            n=o.read().m_Name
        if name is None or n==name: yield o,n

def one(env, type_name, name, asset=None):
    found=list(objects(env,type_name,name,asset))
    if len(found)!=1: raise ValueError(f"{type_name} {name!r}: {len(found)} matches; expected exactly one")
    return found[0][0]

def native_slots(env):
    # Index named materials once, irrespective of number of selected slots.
    names={name:[] for aliases in STYLE_NAMES.values() for name in aliases}
    for obj,name in objects(env,"Material",asset="resources.assets"):
        if name in names: names[name].append(obj)
    found={}
    for slot,aliases in STYLE_NAMES.items():
        hits=[obj for alias in aliases for obj in names[alias]]
        if len(hits)==1: found[slot]=hits[0]
    return found

def inventory(path):
    env,_=bundle(path)
    slots=native_slots(env)
    native={}
    unresolved={}
    for slot,o in slots.items():
        try:
            tree=o.read_typetree()
            props=tree["m_SavedProperties"]
            native[slot]={"name":tree["m_Name"], "floats":dict(props["m_Floats"]),
                          "materialColors":{k:[v[c] for c in ("r","g","b","a")] for k,v in props["m_Colors"]},
                          "textureProperties":[k for k,_ in props.get("m_TexEnvs",[])]}
        except Exception as exc:
            unresolved[slot]=type(exc).__name__
    return {"native":native, "unavailable":[s for s in STYLE_NAMES if s not in native],
            "unreadable":unresolved,
            "textures":[{"name":n,"asset":asset_name(o)} for o,n in objects(env,"Texture2D")]}


def native_library(data):
    """Editable native bases, made from local material properties only (no Unity assets)."""
    if not data["native"]: raise ValueError("No readable, unambiguous native finish materials")
    p={"format":"VCVH.RarityProfile","version":VERSION,"presets":{},"assignments":[],"global":[]}
    for slot,v in data["native"].items():
        p["presets"]["source-"+slot]={"name":v["name"],"native":slot,
                                     "floats":v["floats"],"materialColors":v["materialColors"]}
    return validate_profile(p)

def color_map(n, colors):
    palette=[ImageColor.getrgb(x)[:3] for x in colors]
    if len(palette)==1: return palette* n
    result=[]
    for i in range(n):
        t=i/max(n-1,1)*(len(palette)-1); j=min(int(t),len(palette)-2); f=t-j
        result.append(tuple(round(a+(b-a)*f) for a,b in zip(palette[j],palette[j+1])))
    return result

def pattern(size, preset):
    w,h=size
    if w*h>MAX_PIXELS: raise ValueError("Texture exceeds pixel limit")
    if preset.get("image"):
        return embedded_image(preset["image"]).resize(size,Image.Resampling.LANCZOS)
    kind=preset.get("pattern","none")
    colors=preset.get("colors",["#ffffff"])
    img=Image.new("RGBA",size,(0,0,0,0))
    d=ImageDraw.Draw(img)
    if kind=="none": return img
    step=max(12,min(w,h)//10)
    lookup=color_map(256,colors)
    if kind=="rainbow":
        for x in range(-h,w):
            color=lookup[int(((x+h)%max(w,1))/max(w,1)*255)]
            d.line((x,0,x+h,h),fill=(*color,255),width=2)
    elif kind in ("diamond","rhombus"):
        for y in range(-step,h+step,step):
            for x in range(-step,w+step,step):
                xx=x+(step//2 if (y//step)%2 else 0)
                half_w=step//3 if kind=="rhombus" else step//2
                pts=[(xx,y-step//2),(xx+half_w,y),(xx,y+step//2),(xx-half_w,y)]
                c=lookup[((x+y)*11)%256]
                d.polygon(pts,fill=(*c,100),outline=(*lookup[255],190))
                d.line((xx,y-step//2,xx,y+step//2),fill=(*lookup[0],150))
    elif kind=="lines":
        for x in range(-h,w,step):
            d.line((x,0,x+h,h),fill=(*lookup[(x*7)%256],220),width=max(1,step//8))
    elif kind=="stars":
        for y in range(step//2,h,step):
            for x in range(step//2,w,step):
                xx=x+(step//3 if (y//step)%2 else 0)
                r=max(2,step//5); c=lookup[(x+y)%256]
                d.polygon([(xx,y-r),(xx+1,y-1),(xx+r,y),(xx+1,y+1),(xx,y+r),(xx-1,y+1),(xx-r,y),(xx-1,y-1)],fill=(*c,210))
    return img

def bake(image,preset):
    original=image.convert("RGBA")
    if preset.get("pattern","none")=="none" and not preset.get("image"):
        raise ValueError("Native finish needs a verified material route; no static pattern is defined")
    if preset.get("name","").casefold()=="ghost":
        rgb=ImageEnhance.Color(original.convert("RGB")).enhance(.20).convert("RGBA")
        rgb.putalpha(original.getchannel("A"))
    else: rgb=original.copy()
    overlay=pattern(rgb.size,preset)
    overlay.putalpha(overlay.getchannel("A").point(lambda a:round(a*preset.get("strength",.4))))
    result=Image.alpha_composite(rgb,overlay)
    result.putalpha(original.getchannel("A"))
    return result

def update_properties(tree,preset):
    sheet=tree["m_SavedProperties"]
    for group,requested in (("m_Floats",preset.get("floats",{})),("m_Colors",preset.get("materialColors",{}))):
        pairs=sheet[group]
        names=[k for k,_ in pairs]
        missing=[k for k in requested if names.count(k)!=1]
        if missing: raise ValueError("Missing/ambiguous shader properties: "+", ".join(missing))
        sheet[group]=[(k, (dict(zip(("r","g","b","a"),requested[k])) if group=="m_Colors" else finite(requested[k])) if k in requested else v) for k,v in pairs]
    return tree

def texture_update(o,image):
    t=o.read()
    if image.size!=(t.m_Width,t.m_Height): raise ValueError("Texture dimensions must remain unchanged")
    t.set_image(image,target_format=t.m_TextureFormat,mipmap_count=t.m_MipCount or 1)
    t.save()

def apply_global(env, edits):
    slots=native_slots(env)
    required={s for slot,p in edits for s in (slot,p["native"])}
    if not required.issubset(slots): raise ValueError("Native materials absent or ambiguous; use the current clean Unity bundle")
    if len({s for s,_ in edits})!=len(edits): raise ValueError("Conflicting global slots")
    source={k:o.read_typetree() for k,o in slots.items()}
    pending=[]; textures={}
    for slot,p in edits:
        o=slots[slot]; tree=copy.deepcopy(source[p["native"]])
        tree["m_Name"]=source[slot]["m_Name"]
        update_properties(tree,p)
        pending.append((o,tree))
        if p.get("image") or p.get("pattern","none")!="none":
            property_name=p.get("textureProperty","_HoloTex")
            matches=[v for k,v in tree["m_SavedProperties"]["m_TexEnvs"] if k==property_name]
            if len(matches)!=1:raise ValueError("Missing or ambiguous texture property: "+property_name)
            ref=matches[0].get("m_Texture",{})
            if ref.get("m_FileID")!=0: raise ValueError("External hologram texture is not supported")
            hits=[x for x in env.objects if x.assets_file is o.assets_file and x.type.name=="Texture2D" and x.path_id==ref.get("m_PathID")]
            if len(hits)!=1: raise ValueError("Unable to resolve hologram texture")
            target=hits[0]; key=(asset_name(target),target.path_id)
            if key in textures and textures[key][1]!=p: raise ValueError("Conflicting shared hologram textures")
            # A changed texture can also be referenced outside these materials; global scope is explicit.
            textures[key]=(target,p)
    for o,t in pending: o.save_typetree(t)
    for o,p in textures.values():
        t=o.read(); texture_update(o,pattern((t.m_Width,t.m_Height),p))
    return [(asset_name(o),o.path_id,"Material") for o,_ in pending]+[(asset_name(o),o.path_id,"Texture2D") for o,_ in textures.values()]

def export_card_mod(profile, name, indices=None):
    """Return a standalone data-only module containing exactly the chosen cards and recipes."""
    validate_profile(profile)
    if not isinstance(name,str) or not name.strip() or len(name)>160: raise ValueError("Enter a mod name (1-160 characters)")
    selected=profile["assignments"] if indices is None else [profile["assignments"][i] for i in indices]
    if not selected: raise ValueError("Select at least one card")
    for a in selected:
        preset=profile["presets"][a["preset"]]
        if a.get("mode","static")=="static" and preset.get("pattern","none")=="none" and not preset.get("image"):
            raise ValueError("Static recipe has no pattern: "+a["cardId"])
    modes={a.get("mode","static") for a in selected}
    if len(modes)!=1:
        raise ValueError("Export native and legacy static assignments separately")
    native=modes=={"native"}
    assignment_keys=("cardId","artId","displayName","bundle","overframeBundle","preset","mode","originalRarity","modId")
    preset_keys=("name","native","pattern","colors","strength","floats","materialColors","image","textureProperty")
    def only(value, keys):
        return {k:copy.deepcopy(value[k]) for k in keys if k in value}
    out={"format":"VCVH.RarityProfile","version":MODULE_VERSION if native else VERSION,"scope":"cards","name":name.strip(),
         "assignments":[only(a,assignment_keys) for a in selected],"global":[],
         "presets":{a["preset"]:only(profile["presets"][a["preset"]],preset_keys) for a in selected}}
    if native:out["moduleId"]=uuid.uuid4().hex
    validate_profile(out)
    if len((json.dumps(out,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode("utf-8"))>64*1024*1024:
        raise ValueError("Module exceeds 64 MiB")
    return out

def export_global_mod(profile, name, indices=None):
    """Export explicit shared-finish recipes, independent of card art and installed mods."""
    validate_profile(profile)
    if not isinstance(name,str) or not name.strip() or len(name)>160 or any(ord(c)<32 for c in name):
        raise ValueError("Enter a mod name (1-160 characters)")
    selected=profile["global"] if indices is None else [profile["global"][i] for i in indices]
    if not selected: raise ValueError("Select at least one shared finish")
    keys=("name","native","pattern","colors","strength","floats","materialColors","image","textureProperty")
    out={"format":"VCVH.RarityProfile","version":MODULE_VERSION,"scope":"global","name":name.strip(),
         "assignments":[],"global":[{"slot":a["slot"],"preset":a["preset"]} for a in selected],
         "presets":{a["preset"]:{k:copy.deepcopy(profile["presets"][a["preset"]][k]) for k in keys
                                    if k in profile["presets"][a["preset"]]} for a in selected}}
    out["moduleId"]=uuid.uuid4().hex
    validate_profile(out)
    if len((json.dumps(out,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode("utf-8"))>64*1024*1024:
        raise ValueError("Module exceeds 64 MiB")
    return out


def global_manager_plan(profiles, source):
    """Stage explicitly global modules in Manager order: first enabled package wins.

    Do not treat card-specific requests as global, even if they use the same shader.
    The trusted caller must provide the clean current Unity file; no live writes.
    """
    revisions=[hash_file(p) for p in profiles]
    parsed=[validate_profile(read_json(p)) for p in profiles]
    if [hash_file(p) for p in profiles]!=revisions: raise ValueError("A module changed during resolution")
    if not parsed or any(p.get("scope")!="global" for p in parsed):
        raise ValueError("Global staging accepts only explicit global modules")
    # Legacy compose resolves later profiles first. Reverse manager priority once.
    return {"version":VERSION,"profiles":list(reversed(profiles)),"profileSha256":list(reversed(revisions)),
            "activeMods":[],"cards":[],"unity":{"source":str(source),"output":"data.unity3d"}}


def resolve_assignments(profiles, active_mods):
    """Legacy artwork/global resolver only. Native requests cannot enter this path."""
    cards={}; global_edits={}
    for profile in profiles:
        validate_profile(profile)
        for a in profile["assignments"]:
            if a.get("modId") and a["modId"] not in active_mods: continue
            if a.get("mode")=="native":raise ValueError("Native per-card shader binding is not established for "+a["cardId"])
            cards[a["cardId"]]=(a,profile["presets"][a["preset"]])
        for a in profile["global"]:
            global_edits[a["slot"]]=profile["presets"][a["preset"]]
    return cards,global_edits

def resolve(profiles,active_mods):
    cards,globals_=resolve_assignments(profiles,active_mods)
    return {cid:p for cid,(_,p) in cards.items()},globals_

def manager_plan(profiles, active_mods, winners):
    """Build a staging plan from manager-provided current winning artwork mappings.
    Profiles never supply source paths or dictate which region/overframe wins.
    """
    revisions=[hash_file(p) for p in profiles]
    pp=[read_json(p) for p in profiles]
    if [hash_file(p) for p in profiles]!=revisions: raise ValueError("A profile changed during resolution")
    for profile in pp:
        validate_profile(profile)
        for a in profile["assignments"]:
            if a.get("mode")=="native" and (not a.get("modId") or a["modId"] in active_mods):
                raise ValueError("Native per-card shader binding is not established for "+a["cardId"]+"; no global edit performed")
    selections,global_edits=resolve_assignments(pp,set(active_mods))
    if global_edits: raise ValueError("Card module staging does not accept global edits")
    by_id={}
    for w in winners:
        cid=require_id(w["cardId"])
        if cid in by_id: raise ValueError("Duplicate manager winner: "+cid)
        by_id[cid]=w
    mapped=[]
    for cid,(a,p) in selections.items():
        if a.get("mode","static")=="native":
            raise ValueError("Native per-card shader binding is not established for "+cid+"; no global edit performed")
        if not p.get("image") and p.get("pattern","none")=="none":
            raise ValueError("Static assignment requires a custom pattern: "+cid)
        if cid not in by_id: raise ValueError("Missing current manager winner for "+cid)
        w=by_id[cid]
        code=w["bundle"].lower()
        if not re.fullmatch(r"[0-9a-f]{8}",code): raise ValueError("Invalid manager bundle coordinate")
        if a.get("bundle") and code not in (a["bundle"].lower(),a.get("overframeBundle","").lower()):
            # Changed game coordinate/region must be verified against the updated catalog by the manager.
            if w.get("verifiedCurrentIdentity") is not True:
                raise ValueError("Current bundle does not match catalog hint: "+cid)
        mapped.append({"cardId":cid,"source":w["source"],"output":code,"texture":w["texture"],**({"asset":w["asset"]} if w.get("asset") else {})})
    return {"version":VERSION,"profiles":profiles,"profileSha256":revisions,"activeMods":active_mods,"cards":mapped}

def compose(plan, destination):
    """Plan is trusted manager input; imported profiles contain no filesystem paths."""
    if plan.get("version")!=VERSION: raise ValueError("Unsupported plan version")
    dest=Path(destination).resolve()
    if dest.exists(): raise ValueError("Output directory must not exist")
    revisions=plan.get("profileSha256")
    if revisions is not None and [hash_file(p) for p in plan["profiles"]]!=revisions: raise ValueError("A selected mod changed after resolution")
    profiles=[read_json(p) for p in plan["profiles"]]
    if revisions is not None and [hash_file(p) for p in plan["profiles"]]!=revisions: raise ValueError("A selected mod changed during loading")
    active=set(plan.get("activeMods",[]))
    for profile in profiles:
        validate_profile(profile)
        for a in profile["assignments"]:
            if a.get("mode")=="native" and (not a.get("modId") or a["modId"] in active):
                raise ValueError("Native per-card shader binding is not established for "+a["cardId"]+"; no global edit performed")
    selections,globals_=resolve_assignments(profiles,active)
    cards={cid:p for cid,(a,p) in selections.items()}
    native=[cid for cid,(a,p) in selections.items() if a.get("mode","static")=="native"]
    if native: raise ValueError("Native per-card shader binding is not established: "+", ".join(native)+"; no global edit performed")
    jobs={}; unmatched=set(cards)
    def add(source,output,kind,value):
        source=Path(source).resolve()
        if not source.is_file(): raise ValueError(f"Missing source: {source}")
        # Flat staged outputs, mapped to canonical destinations only by manager.
        require_id(output)
        if ":" in output or output in (".","..") or output.lower()=="receipt.json" or output.endswith(".") or output.split(".")[0].upper() in {"CON","PRN","AUX","NUL",*[f"COM{i}" for i in range(1,10)],*[f"LPT{i}" for i in range(1,10)]}: raise ValueError("Invalid output name")
        if any(o.casefold()==output.casefold() and o!=output for o in jobs): raise ValueError("Case-insensitive output collision")
        if output in jobs and jobs[output]["source"]!=source: raise ValueError("Output name collision")
        j=jobs.setdefault(output,{"source":source,"global":[],"cards":[]})
        j[kind].append(value)
    if globals_:
        entry=plan.get("unity")
        if not entry: raise ValueError("Global edits need a current clean Unity source")
        for slot,p in globals_.items(): add(entry["source"],entry["output"],"global",(slot,p))
    for a in plan.get("cards",[]):
        cid=a["cardId"]
        if cid not in cards: continue
        if cid not in unmatched: raise ValueError("Duplicate selected card mapping: "+cid)
        unmatched.remove(cid)
        add(a["source"],a["output"],"cards",(a,cards[cid]))
    if unmatched: raise ValueError("No exact source mapping for: "+", ".join(sorted(unmatched)))
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rarity-",dir=dest.parent) as tmp:
        staging=Path(tmp)/"outputs"; staging.mkdir()
        receipt={"version":VERSION,"outputs":[]}
        for output,j in jobs.items():
            source=j["source"]; before=hash_file(source)
            env,root=bundle(source); changed=[]; seen=set()
            if j["global"]: changed+=apply_global(env,j["global"])
            for a,p in j["cards"]:
                if j["global"]: raise ValueError("Card textures and global styles must use separate sources")
                o=one(env,"Texture2D",a["texture"],a.get("asset"))
                key=(asset_name(o),o.path_id)
                if key in seen: raise ValueError("Two cards target the same texture")
                seen.add(key)
                t=o.read(); texture_update(o,bake(t.image,p))
                changed.append((*key,"Texture2D"))
            out=staging/output
            out.write_bytes(root.save(packer="lz4"))
            check,_=bundle(out)
            for asset,pid,kind in changed:
                hits=[o for o in check.objects if asset_name(o)==asset and o.path_id==pid and o.type.name==kind]
                if len(hits)!=1: raise ValueError("Reopen verification failed")
                original=[o for o in env.objects if asset_name(o)==asset and o.path_id==pid and o.type.name==kind][0]
                if original.data is None or hits[0].get_raw_data()!=original.data: raise ValueError("Serialized object verification failed")
            if hash_file(source)!=before: raise ValueError("Source changed during composition")
            receipt["outputs"].append({"name":output,"sourceSha256":before,"sha256":hash_file(out),"objects":changed,
                "cardIds":[a["cardId"] for a,_ in j["cards"]],"globalSlots":[s for s,_ in j["global"]]})
        write_json(staging/"receipt.json",receipt)
        if dest.exists(): raise ValueError("Output directory appeared during composition")
        os.rename(staging,dest)
    return receipt
