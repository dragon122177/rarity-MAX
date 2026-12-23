"""Read-only inventory of current Unity objects and material references.

Object names, current PPtrs, and component types are observations, not proof
of a card-specific rendering assignment. No texture/shader payload is exported.
"""
from collections import Counter
from pathlib import Path
import core

KINDS = {"Material", "Shader", "GameObject", "MonoBehaviour", "MonoScript",
         "MeshRenderer", "SkinnedMeshRenderer", "SpriteRenderer", "Texture2D",
         "TextAsset", "AssetBundle"}
TREE_KINDS = KINDS - {"Texture2D", "Shader", "TextAsset", "MonoScript"}


def pointers(value, prefix="", depth=0):
    if depth > 40:
        return
    if isinstance(value, dict):
        if "m_FileID" in value and "m_PathID" in value:
            if value["m_PathID"]:
                yield {"field": prefix, "fileId": value["m_FileID"], "pathId": str(value["m_PathID"])}
            return
        for key, item in value.items():
            yield from pointers(item, prefix + "." + str(key), depth + 1)
    elif isinstance(value, (list, tuple)):
        for i, item in enumerate(value):
            yield from pointers(item, prefix + "[" + str(i) + "]", depth + 1)


def inspect_sources(sources):
    """Inspect each explicitly chosen file once and return local evidence."""
    reports = []
    seen = set()
    for path in sources:
        path = Path(path).resolve(strict=True)
        if path in seen:
            continue
        seen.add(path)
        before = core.hash_file(path)
        report = {"file": path.name, "sha256": before, "objects": [], "errors": []}
        try:
            import UnityPy
            env = UnityPy.load(str(path))
            counts = Counter(o.type.name for o in env.objects)
            report["counts"] = dict(counts)
            assets = {}
            for obj in env.objects:
                name = core.asset_name(obj)
                if name not in assets:
                    assets[name] = [{"fileId": i+1, "name": str(getattr(ext, "path", "") or getattr(ext, "name", ""))}
                                    for i, ext in enumerate(getattr(obj.assets_file, "externals", []))]
            report["serializedFiles"] = assets
            for obj in env.objects:
                kind = obj.type.name
                if kind not in KINDS:
                    continue
                row = {"asset": core.asset_name(obj), "pathId": str(obj.path_id), "type": kind}
                try:
                    row["name"] = obj.peek_name() or ""
                except Exception:
                    row["name"] = ""
                if kind in TREE_KINDS:
                    try:
                        tree = obj.read_typetree()
                        row["references"] = list(pointers(tree))
                        if kind == "Material":
                            props = tree.get("m_SavedProperties", {})
                            row["properties"] = {key: [pair[0] for pair in props.get(key, [])]
                                                 for key in ("m_Floats", "m_Colors", "m_TexEnvs", "m_Ints")}
                    except Exception as exc:
                        row["treeError"] = type(exc).__name__
                report["objects"].append(row)
        except Exception as exc:
            report["errors"].append(type(exc).__name__)
        if core.hash_file(path) != before:
            raise ValueError("Source changed during inspection: " + path.name)
        reports.append(report)
    return {"format": "VCVH.NativeEvidence", "version": 1,
            "notice": "Read-only object inventory; no card/material relationship is inferred.", "files": reports}
