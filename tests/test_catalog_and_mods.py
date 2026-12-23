import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path
import catalog
import core

class CatalogSearch(unittest.TestCase):
    def test_read_only_studio_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"database.db";u=Path(tmp)/"user.db"
            with sqlite3.connect(p) as db:
                db.execute("CREATE TABLE card(id INTEGER PRIMARY KEY, name TEXT, description TEXT, bundle TEXT)")
                db.executemany("INSERT INTO card VALUES(?,?,?,?)",[
                    (1,"Stardust Dragon","Synchro dragon","abcd1234"),
                    (2,"Elemental HERO Neos","Warrior","e1234567"),
                    (3,"Dark Magician","Spellcaster","99887766")])
            with sqlite3.connect(u) as db:
                db.execute("CREATE TABLE card_state(id INTEGER, modded_name TEXT, favorite INTEGER, is_overframe INTEGER, art_id INTEGER, overframe_bundle TEXT)")
                db.execute("INSERT INTO card_state VALUES(1,'Custom Stardust',1,1,123,'deadbeef')")
            original=(p.read_bytes(),u.read_bytes())
            c=catalog.Catalog(p,u)
            self.assertEqual([x.card_id for x in c.search("STARDUST")],["1"])
            self.assertEqual([x.card_id for x in c.search("CD12")],["1"])
            self.assertEqual([x.card_id for x in c.search(r"ab\ABCD1234")],["1"])
            self.assertEqual([x.card_id for x in c.search("1")],["1"])
            self.assertEqual([x.card_id for x in c.search("DEADBEEF")],["1"])
            self.assertEqual([x.card_id for x in c.search("warrior",description=True)],["2"])
            self.assertEqual([x.card_id for x in c.search(favorites=True,overframes=True)],["1"])
            self.assertEqual([x.card_id for x in c.search("Spellcaster",description=False)],[])
            self.assertEqual((p.read_bytes(),u.read_bytes()),original)

class Modules(unittest.TestCase):
    def module(self,cid,code,preset,mode="static",mod=""):
        p=core.initial_profile()
        p["assignments"]=[{"cardId":cid,"bundle":code,"displayName":"Card "+cid,"preset":preset,"mode":mode,"modId":mod}]
        if mode=="native":p["assignments"][0]["originalRarity"]="normal"
        return core.export_card_mod(p,"Deck "+cid)
    def test_three_decks_are_independent_and_removal(self):
        a=self.module("1","abcd1234","ghost")
        b=self.module("2","deadbeef","royal-visual")
        c=self.module("3","1234abcd","diamond")
        selected,global_=core.resolve([a,b,c],set())
        self.assertEqual(set(selected),{"1","2","3"})
        self.assertEqual([selected[x]["name"] for x in ("1","2","3")],["Ghost","Royal-inspired (static)","Diamond"])
        self.assertFalse(global_)
        selected,_=core.resolve([a,c],set());self.assertEqual(set(selected),{"1","3"})
    def test_export_only_selected_no_global(self):
        p=core.initial_profile();p["assignments"]=[
          {"cardId":"1","bundle":"abcd1234","preset":"ghost"},
          {"cardId":"2","bundle":"deadbeef","preset":"diamond"}]
        p["global"]=[{"slot":"normal","preset":"native-royal"}]
        x=core.export_card_mod(p,"One",[1])
        self.assertEqual(x["scope"],"cards");self.assertEqual(list(x["presets"]),["diamond"])
        self.assertEqual(x["assignments"][0]["cardId"],"2");self.assertEqual(x["global"],[])
        x["global"]=p["global"]
        with self.assertRaises(ValueError):core.validate_profile(x)
    def test_same_card_priority_and_mod_activation(self):
        a=self.module("1","abcd1234","ghost")
        b=self.module("1","abcd1234","diamond",mod="art")
        self.assertEqual(core.resolve([a,b],set())[0]["1"]["name"],"Ghost")
        self.assertEqual(core.resolve([a,b],{"art"})[0]["1"]["name"],"Diamond")
    def test_manager_current_winner_and_native_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"deck.vcvhrare"
            core.write_json(f,self.module("1","abcd1234","diamond"))
            w={"cardId":"1","bundle":"abcd1234","source":"winning-vframe","texture":"42"}
            plan=core.manager_plan([str(f)],[],[w])
            self.assertEqual(plan["cards"][0]["source"],"winning-vframe")
            self.assertEqual(plan["cards"][0]["output"],"abcd1234")
            with self.assertRaises(ValueError):core.manager_plan([str(f)],[],[dict(w,bundle="ffffffff")])
            with self.assertRaises(ValueError):core.manager_plan([str(f)],[],[w,w])
            core.write_json(f,self.module("1","abcd1234","native-royal","native"))
            with self.assertRaisesRegex(ValueError,"Native per-card"):core.manager_plan([str(f)],[],[w])
    def test_native_module_scope_and_no_static_fallback(self):
        p=core.initial_profile()
        p["assignments"]=[{"cardId":"1","bundle":"abcd1234","mode":"native","preset":"ghost","originalRarity":"normal","source":"private/path"},
                          {"cardId":"1","bundle":"abcd1234","mode":"native","preset":"diamond","originalRarity":"royal"}]
        x=core.export_card_mod(p,"Two finishes")
        self.assertEqual(x["version"],2)
        self.assertEqual([a["originalRarity"] for a in x["assignments"]],["normal","royal"])
        self.assertNotIn("source",x["assignments"][0])
        self.assertFalse(x["global"])
        del p["assignments"][0]["originalRarity"]
        with self.assertRaises(ValueError):core.export_card_mod(p,"Missing slot")
    def test_global_module_export_and_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths=[]
            for name,preset in (("A","ghost"),("B","native-royal")):
                p=core.initial_profile()
                p["global"]=[{"slot":"normal","preset":preset}]
                p["assignments"]=[{"cardId":"123","bundle":"abcd1234","mode":"native","originalRarity":"normal","preset":"diamond"}]
                module=core.export_global_mod(p,name)
                self.assertEqual(module["scope"],"global")
                self.assertEqual(module["assignments"],[])
                self.assertEqual(set(module["presets"]),{preset})
                path=Path(tmp)/(name+".vcvhrare");core.write_json(path,module);paths.append(str(path))
            request=core.global_manager_plan(paths,"clean-data.unity3d")
            self.assertEqual(request["profiles"],list(reversed(paths)))
            _,edits=core.resolve([core.read_json(p) for p in request["profiles"]],set())
            self.assertEqual(edits["normal"]["name"],"Ghost")
            card=Path(tmp)/"card.vcvhrare"
            core.write_json(card,self.module("1","abcd1234","native-royal","native"))
            with self.assertRaises(ValueError):core.global_manager_plan([paths[0],str(card)],"clean")
    def test_millennium_alias(self):
        self.assertIn("MilleniumStyle",core.STYLE_NAMES["millennium"])
        core.validate_profile(core.initial_profile())

if __name__=="__main__": unittest.main()
