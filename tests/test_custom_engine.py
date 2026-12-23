import base64
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import core
import custom_engine as engine
from test_native_route import module

def custom(name,card,slot,amp):
    p=core.initial_profile()
    p["presets"]["custom"]={"name":name,"native":"glossy","floats":{"_HighlightAmp":amp}}
    p["assignments"]=[dict(cardId=str(card),bundle="abcdef12",mode="native",originalRarity=slot,preset="custom")]
    return core.export_card_mod(p,name)

class CustomEngine(unittest.TestCase):
    def test_two_designs_exact_cards(self):
        original=[(0,0,0),(300,1,2)]
        a=custom("A",100,"normal",2)
        b=custom("B",200,"royal",3)
        rows,report,allocation=engine.plan([a,b],original,{100,200,300},True)
        self.assertEqual(rows,original+[(100,0,3),(100,1,3),(200,3,4)])
        self.assertEqual(set(allocation),{"manga-glossy","manga-royal"})
        self.assertEqual({r["state"] for r in report},{"experimental-custom-route"})
        self.assertEqual(a["presets"]["custom"]["native"],"glossy")
    def test_priority_and_disable(self):
        a=custom("A",100,"normal",2)
        b=custom("B",100,"normal",3)
        rows,report,allocation=engine.plan([a,b],[],{100},True)
        self.assertEqual(len(allocation),1)
        self.assertIn("shadowed",{r["state"] for r in report})
        _,_,after=engine.plan([b],[],{100},True)
        self.assertNotEqual(next(iter(allocation.values()))[0],next(iter(after.values()))[0])
    def test_identical_recipes_share_slot(self):
        rows,_,alloc=engine.plan([custom("A",100,"normal",2),custom("B",200,"royal",2)],[],{100,200},True)
        self.assertEqual(len(alloc),1)
        self.assertTrue(all(r[2]==3 for r in rows))
    def test_capacity_and_existing_routes(self):
        a=custom("A",100,"normal",2);b=custom("B",200,"royal",3);c=custom("C",300,"glossy",4)
        with self.assertRaisesRegex(ValueError,"candidate routes free"):engine.plan([a,b,c],[],{100,200,300},True)
        with self.assertRaisesRegex(ValueError,"candidate routes free"):engine.plan([a,b],[(900,3,3)],{100,200,900},True)
        rows,_,alloc=engine.plan([a],[(900,3,3)],{100,900},True)
        self.assertEqual(set(alloc),{"manga-royal"})
        self.assertIn((900,3,3),rows)
        with self.assertRaisesRegex(ValueError,"not verified empty"):engine.plan([a],[],{100},False)
    def test_stock_request_reserves_slot(self):
        a=custom("A",100,"normal",2)
        b=module("Stock",200,"normal","native-manga-glossy")
        rows,_,alloc=engine.plan([a,b],[],{100,200},True)
        self.assertEqual(set(alloc),{"manga-royal"})
        self.assertIn((200,1,3),rows)
    def test_pattern_never_replaced_or_falls_back(self):
        high=module("Pattern",100,"normal","diamond")
        low=custom("Low",100,"normal",2)
        rows,report,allocation=engine.plan([high,low],[],{100},True)
        self.assertEqual((rows,allocation),([] ,{}))
        self.assertIn("custom-recipe-pending",{r["state"] for r in report})
    def test_unique_export_ids(self):
        a=custom("Same",100,"normal",2);b=custom("Same",100,"normal",2)
        self.assertNotEqual(a["moduleId"],b["moduleId"])
        a["moduleId"]="invalid"
        with self.assertRaises(ValueError):core.validate_profile(a)
    def test_batch_revisions_and_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"mods.vcvhrare-batch"
            entries=[]
            for i,p in enumerate([custom("A",100,"normal",2),custom("B",100,"normal",3)]):
                raw=json.dumps(p).encode()
                entries.append({"owner":f"{i:032x}","sha256":hashlib.sha256(raw).hexdigest(),"bytes":base64.b64encode(raw).decode()})
            batch={"format":"VCVH.RarityBatch","version":1,"modules":entries}
            path.write_text(json.dumps(batch))
            self.assertEqual([r[0] for r in engine.read_batch(path)],[e["owner"] for e in entries])
            entries[0]["sha256"]="0"*64;path.write_text(json.dumps(batch))
            with self.assertRaisesRegex(ValueError,"content changed"):engine.read_batch(path)
    def test_real_material_tree_edit_is_scoped(self):
        # Serializer boundary fixture; changes actual material tree properties,
        # preserving named target and every source field, including texture refs.
        class FakeMaterial:
            def __init__(self,name):
                self.assets_file=asset;self.path_id=len(objects)+1;self.data=None
                self.tree={"m_Name":name,"m_Shader":{"m_PathID":7},"m_SavedProperties":
                           {"m_Floats":[("_HighlightAmp",1.0)],"m_Colors":[],
                            "m_TexEnvs":[("_HoloTex",{"m_Texture":{"m_PathID":17}})]}}
                objects.append(self)
            def read_typetree(self):return copy.deepcopy(self.tree)
            def save_typetree(self,tree):self.tree=copy.deepcopy(tree);self.data=repr(tree).encode()
        class Asset: name="resources.assets"
        asset=Asset();objects=[]
        source=FakeMaterial("ShineStyle");target=FakeMaterial("MangaShineStyle")
        before=copy.deepcopy(source.tree)
        preset=custom("A",100,"normal",2)["presets"]["custom"]
        with patch("core.native_slots",return_value={"glossy":source,"manga-glossy":target}):
            changes=engine.edited_materials(None,{"manga-glossy":("design",preset)})
        self.assertEqual(source.tree,before);self.assertEqual(target.tree["m_Name"],"MangaShineStyle")
        self.assertEqual(dict(target.tree["m_SavedProperties"]["m_Floats"])["_HighlightAmp"],2)
        self.assertEqual(target.tree["m_SavedProperties"]["m_TexEnvs"],before["m_SavedProperties"]["m_TexEnvs"])
        self.assertEqual(len(changes),1)
