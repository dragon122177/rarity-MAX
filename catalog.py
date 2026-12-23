"""Read the owner's existing Artistic Studio catalog without migrations or writes."""
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

HEX = re.compile(r"^[0-9a-f]{8}$",re.I)
FRAGMENT = re.compile(r"^[0-9a-f]{3,8}$",re.I)

@dataclass(frozen=True)
class Card:
    card_id: str
    name: str
    description: str
    bundle: str
    modded_name: str=""
    modded_description: str=""
    favorite: bool=False
    overframe: bool=False
    art_id: str=""
    overframe_bundle: str=""

def _connect(path):
    p=Path(path).resolve(strict=True)
    db=sqlite3.connect(p.as_uri()+"?mode=ro",uri=True)
    db.execute("PRAGMA query_only=ON")
    return db

def _cols(db,table):
    return {x[1] for x in db.execute(f"PRAGMA table_info({table})")}

class Catalog:
    def __init__(self,master,user=None):
        with closing(_connect(master)) as db:
            cols=_cols(db,"card")
            required={"id","name","description","bundle"}
            if not required.issubset(cols):
                raise ValueError("Select Artistic Studio master database.db, not user.db")
            rows=db.execute("SELECT id,name,description,bundle FROM card").fetchall()
        state={}
        if user:
            with closing(_connect(user)) as db:
                cols=_cols(db,"card_state")
                if "id" not in cols: raise ValueError("Selected user database has no card_state")
                optional=("modded_name","modded_description","favorite","is_overframe","art_id","overframe_bundle")
                select=",".join(k if k in cols else "NULL" for k in optional)
                state={str(r[0]):r[1:] for r in db.execute("SELECT id,"+select+" FROM card_state")}
        self.cards=[]
        for card_id,name,desc,bundle in rows:
            cid=str(card_id)
            if not cid.isdecimal() or int(cid)<=0: continue
            b=str(bundle or "").lower()
            n,d,f,o,aid,ob=state.get(cid,(None,)*6)
            ob=str(ob or "").lower()
            self.cards.append(Card(cid,str(name or cid),str(desc or ""),b if HEX.fullmatch(b) else "",
                str(n or ""),str(d or ""),bool(f),bool(o),str(aid or ""),ob if HEX.fullmatch(ob) else ""))
        self.cards.sort(key=lambda c:(c.name.casefold(),int(c.card_id)))

    def search(self,query="",description=False,favorites=False,overframes=False,limit=500):
        q=query.strip().casefold()
        code=re.split(r"[/\\]",q)[-1]
        is_bundle=bool(FRAGMENT.fullmatch(code))
        out=[]
        for c in self.cards:
            if favorites and not c.favorite or overframes and not c.overframe:continue
            bundle_matches=any((code==b if len(code)==8 else code in b) for b in (c.bundle,c.overframe_bundle) if b) if is_bundle else False
            if q and not (q==c.card_id or q==c.art_id or bundle_matches or q in c.name.casefold() or q in c.modded_name.casefold()
                          or description and (q in c.description.casefold() or q in c.modded_description.casefold())):continue
            out.append(c)
            if len(out)>=limit:break
        return out
