"""VCVH Custom Rarity Engine: bounded experimental material routing.

The verified renderer has only five dispatch entries. This candidate borrows
otherwise unused Manga routes; it does NOT register new FinishTypes. It never
writes the game, replaces artwork, edits shared textures, or installs a mod.
"""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import core
import native_route as route

# Version gate for a behavior-dependent experiment, not a resource address.
# Offline dispatch evidence is valid for this exact original executable/metadata.
VERIFIED_ASSEMBLY = "9248d99205f6a35a53b53076d53e06fa4c353e07052fd41277cab18f370740f6"
VERIFIED_METADATA = "c37184421db43dbc2086845ab3cfed3aa68ad82c2244970e18245acfdeb7836b"
SPARE = ("manga-glossy", "manga-royal")
BASES = ("normal", "glossy", "royal")
MAX_BATCH = 64 * 1024 * 1024

def property_recipe(preset):
    """Only native editable property variants; never mutate a shared texture."""
    return (preset["native"] in BASES and bool(preset.get("floats") or preset.get("materialColors"))
            and not preset.get("image") and preset.get("pattern","none") == "none"
            and not preset.get("textureProperty"))

def recipe_key(preset):
    # Visual payload, not display name or local preset ID. Identical designs can
    # share a route across packages. Different designs must never collide.
    payload = {k: preset.get(k, {}) for k in ("native","floats","materialColors")}
    return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def winners(profiles):
    result = {}
    for index,p in enumerate(profiles):
        core.validate_profile(p)
        if p.get("scope") != "cards" or p["version"] < 2:
            raise ValueError("Custom stage requires explicit native card modules; no global or legacy fallback")
        local = {}
        for a in p["assignments"]:
            for slot in core.expand_original(a["originalRarity"]):
                local[(int(a["cardId"]),slot)] = (index,a["preset"])
        for key,value in local.items():
            result.setdefault(key,value)
    return result

def plan(profiles, rows, ids, manga_empty):
    """Allocate verified-free routing entries to winning property recipes.

    Proof is conditional on the known renderer and empty Manga classification.
    Original explicit routes and selected stock requests reserve their slots.
    Excess/unsupported winners are never approximated by a lower-priority mod.
    """
    resolved = winners(profiles)
    designs = {}
    used = {route.STOCK[kind] for _,_,kind in rows if kind in (3,4)}
    for (cid,slot),(i,key) in resolved.items():
        p = profiles[i]["presets"][key]
        if cid not in ids or slot not in BASES:
            continue
        if route.pure_stock(p) and p["native"] in SPARE:
            used.add(p["native"])
        elif property_recipe(p):
            designs.setdefault(recipe_key(p),p)
    if designs and not manga_empty:
        raise ValueError("Manga classification is not verified empty; custom routes cannot be isolated")
    free = [s for s in SPARE if s not in used]
    if len(designs) > len(free):
        raise ValueError(f"{len(designs)} distinct winning custom designs require {len(designs)} routes; only {len(free)} candidate routes free. No output staged.")
    allocation = dict(zip(designs,free))
    # Use the verified table composer, substituting only accepted native property
    # designs with their reserved route; no change to module files or artwork.
    adapted=copy.deepcopy(profiles)
    for p in adapted:
        for key,recipe in p["presets"].items():
            if property_recipe(recipe) and recipe_key(recipe) in allocation:
                p["presets"][key]={"name":recipe["name"],"native":allocation[recipe_key(recipe)]}
    out, requests = route.plan(adapted,rows,ids,manga_empty)
    by_slot={slot:key for key,slot in allocation.items()}
    for request in requests:
        if request.get("target") in by_slot and request["state"] in ("staged-stock-route","already-stock-route"):
            request["state"]="experimental-custom-route"
            request["designId"]=by_slot[request["target"]]
    return out,requests,{slot:(key,designs[key]) for key,slot in allocation.items()}

def read_batch(path):
    """Read exact source bytes exported by Manager, never paths or code."""
    path=Path(path)
    if path.stat().st_size > 90*1024*1024:
        raise ValueError("Rarity batch exceeds size limit")
    batch=json.loads(path.read_text(encoding="utf-8-sig"))
    if set(batch)!={"format","version","modules"} or batch["format"]!="VCVH.RarityBatch" or batch["version"]!=1:
        raise ValueError("Unsupported rarity batch")
    if not isinstance(batch["modules"],list) or not 1<=len(batch["modules"])<=256:
        raise ValueError("Invalid rarity batch module count")
    seen=set(); results=[]; total=0
    for entry in batch["modules"]:
        if set(entry)!={"owner","sha256","bytes"} or not re.fullmatch("[0-9a-f]{32}",entry["owner"]) or entry["owner"] in seen:
            raise ValueError("Invalid or duplicate batch package identifier")
        seen.add(entry["owner"])
        raw=base64.b64decode(entry["bytes"],validate=True)
        total+=len(raw)
        if total>MAX_BATCH or not raw or hashlib.sha256(raw).hexdigest()!=entry["sha256"].lower():
            raise ValueError("Rarity batch content changed or exceeds limit")
        p=json.loads(raw.decode("utf-8-sig"))
        core.validate_profile(p)
        results.append((entry["owner"],raw))
    return results

def stage_batch(source,batch,destination,metadata=None,assembly=None):
    before=core.hash_file(batch)
    entries=read_batch(batch)
    if core.hash_file(batch)!=before: raise ValueError("Batch changed during loading")
    with tempfile.TemporaryDirectory(prefix="vcvh-rarity-batch-") as temp:
        paths=[]
        for owner,raw in entries:
            path=Path(temp)/(owner+".vcvhrare")
            path.write_bytes(raw);paths.append(path)
        return stage(source,paths,destination,metadata,assembly,
                     batch_guard=(batch,before),owner_ids=[owner for owner,_ in entries])

def object_key(obj):
    return (core.asset_name(obj),obj.path_id)

def inventory(env):
    result={}
    for obj in env.objects:
        key=object_key(obj)
        if key in result: raise ValueError("Ambiguous serialized object identity")
        result[key]=(obj.type.name,hashlib.sha256(obj.get_raw_data()).hexdigest())
    return result

def edited_materials(env, allocation):
    """Keep existing dispatch references and shader assets; serialize independent
    material variants into reserved objects. Do not edit any texture object."""
    slots=core.native_slots(env)
    changes={}
    for slot,(design,preset) in allocation.items():
        target=slots[slot]; source=slots[preset["native"]]
        if target.assets_file is not source.assets_file:
            raise ValueError("Material basis requires a different serialized file")
        target_tree=target.read_typetree(); source_tree=source.read_typetree()
        tree=copy.deepcopy(source_tree)
        tree["m_Name"]=target_tree["m_Name"]
        original=copy.deepcopy(tree)
        core.update_properties(tree,preset)
        if tree==original:
            raise ValueError("Custom design changes no shader properties: "+design)
        target.save_typetree(tree)
        if target.data is None:
            raise ValueError("Material serialization produced no bytes")
        changes[object_key(target)]=("Material",target.data)
    return changes

def stage(source,profile_paths,destination,metadata=None,assembly=None,batch_guard=None,owner_ids=None):
    """Experimental local staging. Current shared-file installation remains disabled."""
    dest=Path(destination).resolve()
    if dest.exists(): raise ValueError("Output directory must not exist")
    source=Path(source)
    metadata=Path(metadata) if metadata else source.parent/"il2cpp_data"/"Metadata"/"global-metadata.dat"
    assembly=Path(assembly) if assembly else source.parent.parent/"GameAssembly.dll"
    revisions=[core.hash_file(p) for p in profile_paths]
    profiles=[core.read_json(p) for p in profile_paths]
    if revisions!=[core.hash_file(p) for p in profile_paths]: raise ValueError("Modules changed during loading")
    # Validate behavior and assets independently. A different executable requires
    # re-review of its dispatch, never extrapolation from metadata declarations.
    metadata_hash=route.verify_metadata(metadata)
    if metadata_hash!=VERIFIED_METADATA or core.hash_file(assembly)!=VERIFIED_ASSEMBLY:
        raise ValueError("Unreviewed renderer revision; custom slots blocked pending offline compatibility review")
    before=core.hash_file(source)
    env,root=core.bundle(source)
    setting,raw=route.locate(env)
    prefix,rows=route.decode_rows(raw)
    ids=route.card_ids(env)
    manga_empty=not route.text_asset_bytes(env,"mg_card_asset")
    output_rows,requests,allocation=plan(profiles,rows,ids,manga_empty)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".vcvh-custom-",dir=dest.parent) as tmp:
        out=Path(tmp)/"out";out.mkdir()
        receipt={"version":1,"engine":"VCVH Custom Rarity Engine","sourceSha256":before,
                 "metadataSha256":metadata_hash,"assemblySha256":VERIFIED_ASSEMBLY,
                 "modules":[{"owner":owner_ids[i] if owner_ids else None,"moduleId":profiles[i].get("moduleId"),"sha256":h} for i,h in enumerate(revisions)],
                 "requests":requests,"designs":[{"id":key,"slot":slot,"name":p["name"],"basis":p["native"]} for slot,(key,p) in allocation.items()],
                 "outputs":[],"notice":"Experimental reserved-slot staging only; no live install or game rendering verification. Maximum two candidate routes, no additional FinishTypes."}
        if output_rows!=rows or allocation:
            baseline=inventory(env)
            changed=edited_materials(env,allocation)
            if output_rows!=rows:
                payload=route.encode_rows(prefix,output_rows)
                setting.set_raw_data(payload)
                changed[object_key(setting)]=("MonoBehaviour",payload)
            target=out/"data.unity3d"
            target.write_bytes(root.save(packer="lz4"))
            check,_=core.bundle(target)
            reopened,actual=route.locate(check)
            if route.decode_rows(actual)[1]!=output_rows:
                raise ValueError("Reopened finish records differ")
            expected=baseline.copy()
            for key,(kind,data) in changed.items():
                if key not in expected or expected[key][0]!=kind: raise ValueError("Unexpected changed object")
                expected[key]=(kind,hashlib.sha256(data).hexdigest())
            if inventory(check)!=expected:
                raise ValueError("Reopened serialized objects differ from the exact composed plan")
            receipt["outputs"].append({"name":target.name,"sha256":core.hash_file(target),
                                       "changedObjects":[{"asset":k[0],"pathId":k[1],"type":v[0]} for k,v in changed.items()]})
        if (core.hash_file(source)!=before or core.hash_file(metadata)!=metadata_hash or
            core.hash_file(assembly)!=VERIFIED_ASSEMBLY or revisions!=[core.hash_file(p) for p in profile_paths] or
            batch_guard and core.hash_file(batch_guard[0])!=batch_guard[1]):
            raise ValueError("Source revision changed during staging")
        core.write_json(out/"receipt.json",receipt)
        if dest.exists(): raise ValueError("Destination appeared during staging")
        os.rename(out,dest)
    return receipt
