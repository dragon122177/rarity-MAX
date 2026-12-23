"""Offline staging of verified stock finish routing. Never opens a live file for writing.

The current game has five shared material choices, not arbitrary per-card materials.
CardFinishSetting is a serialized array of (cardid, finishid, finishtype) records.
Only unmodified native material bases are eligible; custom recipes remain pending.
"""
from pathlib import Path
import os
import hashlib
import struct
import tempfile
import core

STOCK = ("normal", "glossy", "royal", "manga-glossy", "manga-royal")
FIELDS = ("m_MatNromalStyle", "m_MatShineStyle", "m_MatRoyalStyle", "m_MatShineStyle_Manga", "m_MatRoyalStyle_Manga")
MAX_ROWS = 100_000

class Reader:
    def __init__(self, data):
        self.data=data
        self.pos=0
    def get(self, fmt):
        size=struct.calcsize("<"+fmt)
        if self.pos+size>len(self.data): raise ValueError("Truncated serialized object")
        values=struct.unpack_from("<"+fmt,self.data,self.pos)
        self.pos+=size
        return values[0] if len(values)==1 else values
    def take(self,n):
        if not 0<=n<=len(self.data)-self.pos: raise ValueError("Invalid serialized length")
        v=self.data[self.pos:self.pos+n]; self.pos+=n
        return v
    def string(self):
        n=self.get("i")
        if not 0<=n<=65536: raise ValueError("Invalid Unity string")
        v=self.take(n).decode("utf-8")
        self.take((-self.pos)%4)
        return v

def behaviour_header(raw):
    """Read the standard modern Unity MonoBehaviour base fields, not game offsets."""
    r=Reader(raw)
    r.get("iq") # m_GameObject
    enabled=r.get("B");r.take(3) # serialized bool and alignment
    if enabled not in (0,1): raise ValueError("Invalid behaviour enabled flag")
    script=r.get("iq")
    name=r.string()
    return r,script,name

def decode_rows(raw):
    r,_,name=behaviour_header(raw)
    if name!="CardFinishSetting": raise ValueError("Unexpected setting name")
    start=r.pos
    count=r.get("i")
    if not 0<=count<=MAX_ROWS or len(raw)-r.pos!=12*count:
        raise ValueError("Unsupported CardFinishSetting array schema")
    rows=[r.get("iii") for _ in range(count)]
    seen=set()
    for cid,fid,kind in rows:
        if cid<0 or fid<0 or kind not in range(8) or (cid,fid) in seen:
            raise ValueError("Unsupported or duplicate original finish record")
        seen.add((cid,fid))
    return raw[:start],rows

def encode_rows(prefix,rows):
    if len(rows)>MAX_ROWS: raise ValueError("Finish record limit")
    raw=prefix+struct.pack("<i",len(rows))+b"".join(struct.pack("<iii",*r) for r in rows)
    if decode_rows(raw)[1]!=list(rows): raise ValueError("Finish serialization round trip failed")
    return raw

def verify_metadata(path):
    """Check the *current* metadata's declared record and enum schema.

    v39 is the observed IL2CPP metadata format, not a game/Unity release number.
    An unknown metadata format must be reviewed before its data can be staged.
    """
    if Path(path).stat().st_size>128*1024*1024:raise ValueError("Metadata size limit")
    data=Path(path).read_bytes()
    if len(data)<380 or struct.unpack_from("<II",data)!=(0xFAB11BAF,39):
        raise ValueError("Unsupported IL2CPP metadata format; verify current schema")
    tables=[struct.unpack_from("<III",data,8+i*12) for i in range(31)]
    for offset,length,count in tables:
        if offset<380 or offset+length>len(data):raise ValueError("Invalid metadata table range")
    def row(table,index,width):
        offset,length,count=tables[table]
        if not 0<=index<count or count*width!=length:raise ValueError("Unsupported metadata record width")
        return data[offset+index*width:offset+(index+1)*width]
    def name(index):
        offset,length,_=tables[2]
        if not 0<=index<length:raise ValueError("Metadata string range")
        end=data.find(b"\0",offset+index,offset+length)
        if end<0:raise ValueError("Unterminated metadata string")
        return data[offset+index:end].decode("utf-8")
    def field(j):return name(struct.unpack_from("<I",row(11,j,10))[0])
    classes={}
    for i in range(tables[19][2]):
        r=row(19,i,76)
        ni,ns=struct.unpack_from("<II",r)
        nm=name(ni)
        if nm not in ("CardFinishSetting","CardFinishData","CardPictureSetting","FinishType"):continue
        namespace=name(ns)
        if nm=="FinishType" and namespace!="YgomGame.Card":continue
        if nm=="CardFinishSetting" and namespace!="YgomGame.Card":continue
        if nm=="CardPictureSetting" and namespace!="YgomGame":continue
        if nm in classes:raise ValueError("Ambiguous metadata schema")
        fs,ms=struct.unpack_from("<ii",r,20)
        mc,_,fc=struct.unpack_from("<HHH",r,52)
        classes[nm]=(fs,tuple(field(j) for j in range(fs,fs+fc)),ms,mc)
    expected={"CardFinishSetting":("m_Instance","PATH","cardFinishData"),
              "CardFinishData":("cardid","finishid","finishtype"),
              "FinishType":("value__","Normal","Shine","Royal","Shine_Manga","Royal_Manga","SP1","SP2","SP3")}
    if any(k not in classes or classes[k][1]!=v for k,v in expected.items()):
        raise ValueError("Card finish record declarations changed")
    if "CardPictureSetting" not in classes or classes["CardPictureSetting"][1][2:7]!=FIELDS:
        raise ValueError("Card material field declarations changed")
    enum_start=classes["FinishType"][0]
    defaults={}
    for i in range(tables[7][2]):
        r=row(7,i,10)
        index=struct.unpack_from("<i",r)[0]
        if enum_start<index<=enum_start+8:
            value_pos=struct.unpack_from("<i",r,6)[0]
            offset,length,_=tables[8]
            if not 0<=value_pos<length:raise ValueError("Invalid finish enum default")
            defaults[index-enum_start-1]=data[offset+value_pos]
    # Observed metadata compressed signed Int32 encoding: small nonnegative values are value*2.
    if defaults!={i:i*2 for i in range(8)}:raise ValueError("Native finish enum values changed")
    for cls,method,params in (("CardFinishSetting","GetCardFinishData",("cardid","finishid")),
                              ("CardPictureSetting","GetCardMaterial",("finishType",))):
        _,_,ms,mc=classes[cls];matches=[]
        for j in range(ms,ms+mc):
            r=row(5,j,30)
            if name(struct.unpack_from("<I",r)[0])!=method:continue
            start=struct.unpack_from("<i",r,12)[0];count=struct.unpack_from("<H",r,28)[0]
            matches.append(tuple(name(struct.unpack_from("<I",row(10,k,10))[0]) for k in range(start,start+count)))
        if matches!=[params]:raise ValueError("Native finish method declaration changed")
    return hashlib.sha256(data).hexdigest()

def script_identity(obj):
    # MonoScript is a Unity engine type; prefer its named tree rather than raw offsets.
    t=obj.read_typetree()
    return (t["m_ClassName"],t["m_Namespace"],t["m_AssemblyName"].removesuffix(".dll"))

def locate(env):
    objects=list(env.objects)
    scripts={}
    for obj in objects:
        if obj.type.name=="MonoScript":
            try:
                name=obj.peek_name()
                if name not in ("CardFinishSetting","CardPictureSetting"): continue
                identity=script_identity(obj)
            except Exception:
                continue
            scripts[(core.asset_name(obj).lower(),obj.path_id)]=identity
    def ref(obj,pptr):
        fid,pid=pptr
        if fid==0:return core.asset_name(obj).lower(),pid
        if not 1<=fid<=len(obj.assets_file.externals):raise ValueError("Invalid external reference")
        name=Path(obj.assets_file.externals[fid-1].path.replace("\\","/")).name.lower()
        return name,pid
    expected={"CardFinishSetting":("CardFinishSetting","YgomGame.Card","Assembly-CSharp"),
              "CardPictureSetting":("CardPictureSetting","YgomGame","Assembly-CSharp")}
    hits={k:[] for k in expected}
    # One pass over setting candidates. Read only the serialized prefix via object reader.
    for obj in objects:
        if obj.type.name!="MonoBehaviour" or core.asset_name(obj)!="resources.assets":continue
        try:
            raw=obj.get_raw_data()
            r,script,name=behaviour_header(raw)
            if name not in expected:continue
            if scripts.get(ref(obj,script))!=expected[name]:
                raise ValueError("Setting script identity unavailable: "+name)
            hits[name].append((obj,raw,r.pos))
        except (UnicodeError,struct.error):
            continue
        except ValueError as exc:
            if "Setting script identity" in str(exc):raise
            continue
    if any(len(v)!=1 for v in hits.values()):raise ValueError("Missing or ambiguous native settings")
    obj,raw,_=hits["CardFinishSetting"][0]
    picture,pic,offset=hits["CardPictureSetting"][0]
    slots=core.native_slots(env)
    if not set(STOCK).issubset(slots):raise ValueError("Native material choices absent or ambiguous")
    # Confirm all current references against the actual material layout. No fixed Path IDs.
    for i,slot in enumerate(STOCK):
        material=slots[slot]
        if ref(picture,struct.unpack_from("<iq",pic,offset+12*i))!=(core.asset_name(material).lower(),material.path_id):
            raise ValueError("Current CardPictureSetting material order differs")
    return obj,raw

def text_asset_bytes(env,name):
    obj=core.one(env,"TextAsset",name,"resources.assets")
    reader=Reader(obj.get_raw_data())
    if reader.string()!=name:raise ValueError("TextAsset identity mismatch")
    payload=reader.take(reader.get("i"))
    return payload

def card_ids(env):
    # Read identities only; never modify collection rarity data.
    data=text_asset_bytes(env,"card_rarity_asset")
    if not data or len(data)%4:raise ValueError("Card identity table schema changed")
    ids=[cid for cid,_ in struct.iter_unpack("<HH",data)]
    if 0 in ids or len(set(ids))!=len(ids):raise ValueError("Ambiguous card identity table")
    return set(ids)

def pure_stock(preset):
    return (preset["native"] in STOCK and not preset.get("floats") and not preset.get("materialColors")
            and not preset.get("image") and preset.get("pattern","none")=="none"
            and not preset.get("textureProperty"))

def plan(profiles,rows,ids,manga_empty):
    """First profile wins, including unsupported recipes, per exact card+original slot.
    The normal route covers default 0 and Basic 1; Shine/Royal are 2/3.
    If the Manga registry is not verified empty, do not infer a card's category.
    """
    wanted={}
    report=[]
    for profile in profiles:
        core.validate_profile(profile)
        if profile.get("scope")!="cards" or profile["version"]<2:
            raise ValueError("Stock routing accepts explicit native card modules only")
        local={}
        for a in profile["assignments"]:
            for slot in core.expand_original(a["originalRarity"]):
                local[(int(a["cardId"]),slot)]=(profile["name"],a["preset"],profile["presets"][a["preset"]])
        for key,value in local.items():
            if key in wanted:
                report.append({"cardId":key[0],"slot":key[1],"mod":value[0],"state":"shadowed","winner":wanted[key][0]})
            else:wanted[key]=value
    existing={(cid,fid):kind for cid,fid,kind in rows}
    changes={}
    def note(cid,slot,value,state,**extra):
        report.append({"cardId":cid,"slot":slot,"mod":value[0],"preset":value[1],"state":state,**extra})
    by_card={}
    for (cid,slot),value in wanted.items():
        by_card.setdefault(cid,{})[slot]=value
    for cid,desires in sorted(by_card.items()):
        report_start=len(report)
        if cid not in ids:
            for slot,value in desires.items():note(cid,slot,value,"unknown-card-id")
            continue
        for fid,possible in ((0,("normal",)),(1,("normal",)),(2,("glossy","manga-glossy")),(3,("royal","manga-royal"))):
            key=(cid,fid)
            previous=existing.get(key)
            # The original account finish ID is independent of a pre-existing cosmetic route.
            original=possible[:1] if manga_empty else possible
            chosen=[(slot,desires[slot]) for slot in original if slot in desires]
            if not chosen:continue
            if len(chosen)!=len(original) or any(not pure_stock(v[2]) for _,v in chosen) or len({v[2]["native"] for _,v in chosen})!=1:
                for slot,value in chosen:
                    note(cid,slot,value,"custom-recipe-pending" if not pure_stock(value[2]) else "ambiguous-manga-route",finishId=fid)
                continue
            target=STOCK.index(chosen[0][1][2]["native"])
            default=STOCK.index(original[0]) if len(original)==1 else None
            changed=target!=(previous if previous is not None else default)
            if changed:changes[key]=target
            for slot,value in chosen:note(cid,slot,value,"staged-stock-route" if changed else "already-stock-route",finishId=fid,target=STOCK[target])
        for slot,value in desires.items():
            if not any(r["cardId"]==cid and r["slot"]==slot and r["mod"]==value[0] and r["state"]!="shadowed" for r in report[report_start:]):
                note(cid,slot,value,"unavailable-original-slot")
    out=[(cid,fid,changes.pop((cid,fid),kind)) for cid,fid,kind in rows]
    out.extend((cid,fid,kind) for (cid,fid),kind in sorted(changes.items()))
    return out,report

def object_inventory(env,except_object):
    """Compare serialized object bytes across the repack; the source is never modified."""
    skip=(core.asset_name(except_object),except_object.path_id)
    result={}
    for obj in env.objects:
        key=(core.asset_name(obj),obj.path_id)
        if key==skip:continue
        if key in result:raise ValueError("Ambiguous serialized object identity")
        result[key]=(obj.type.name,hashlib.sha256(obj.get_raw_data()).digest())
    return result

def stage(source,profile_paths,destination,metadata=None):
    """Write a local staged bundle and receipt; never replaces source or manages installation."""
    dest=Path(destination).resolve()
    if dest.exists():raise ValueError("Output directory must not exist")
    revisions=[core.hash_file(p) for p in profile_paths]
    profiles=[core.read_json(p) for p in profile_paths]
    if revisions!=[core.hash_file(p) for p in profile_paths]:raise ValueError("Module source changed")
    metadata=Path(metadata) if metadata else Path(source).parent/"il2cpp_data"/"Metadata"/"global-metadata.dat"
    metadata_hash=verify_metadata(metadata)
    before=core.hash_file(source)
    env,root=core.bundle(source)
    obj,raw=locate(env);prefix,rows=decode_rows(raw)
    ids=card_ids(env)
    try:manga_empty=not text_asset_bytes(env,"mg_card_asset")
    except (ValueError,KeyError):manga_empty=False
    output_rows,requests=plan(profiles,rows,ids,manga_empty)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rarity-route-",dir=dest.parent) as tmp:
        out=Path(tmp)/"out";out.mkdir()
        receipt={"version":1,"sourceSha256":before,"metadataSha256":metadata_hash,"requests":requests,"outputs":[],"notice":"Stock routing only; no live installation or rendering verification."}
        if output_rows!=rows:
            payload=encode_rows(prefix,output_rows)
            unchanged=object_inventory(env,obj)
            obj.set_raw_data(payload)
            target=out/"data.unity3d"
            target.write_bytes(root.save(packer="lz4"))
            check,_=core.bundle(target)
            reopened,actual=locate(check)
            if actual!=payload or decode_rows(actual)[1]!=output_rows:raise ValueError("Reopened finish table differs")
            if object_inventory(check,reopened)!=unchanged:raise ValueError("Unrelated serialized objects changed during repack")
            receipt["outputs"].append({"name":target.name,"sha256":core.hash_file(target),"changed":"CardFinishSetting"})
        if core.hash_file(source)!=before or core.hash_file(metadata)!=metadata_hash or revisions!=[core.hash_file(p) for p in profile_paths]:raise ValueError("Inputs changed during staging")
        core.write_json(out/"receipt.json",receipt)
        if dest.exists():raise ValueError("Destination appeared during staging")
        os.rename(out,dest)
    return receipt
