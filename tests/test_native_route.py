import struct
import tempfile
from pathlib import Path
import unittest
import core
import native_route as route

def module(name,card,slot,preset):
    p=core.initial_profile()
    p["assignments"]=[dict(cardId=str(card),bundle="abcdef12",mode="native",originalRarity=slot,preset=preset)]
    return core.export_card_mod(p,name)

def fixture(rows):
    name=b"CardFinishSetting"
    header=struct.pack("<iqB3xiqi",0,0,1,1,8765,len(name))+name+b"\0"*((-len(name))%4)
    return route.encode_rows(header,rows)

class NativeRoute(unittest.TestCase):
    def test_incompatible_metadata_stops(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"metadata.dat"
            path.write_bytes(struct.pack("<II",0xFAB11BAF,40)+bytes(400))
            with self.assertRaises(ValueError):route.verify_metadata(path)
    def test_serialized_table(self):
        raw=fixture([(0,0,0),(100,1,2)])
        header,rows=route.decode_rows(raw)
        self.assertEqual(rows,[(0,0,0),(100,1,2)])
        self.assertEqual(route.encode_rows(header,rows),raw)
        with self.assertRaises(ValueError):route.decode_rows(raw+b"\0")
        with self.assertRaises(ValueError):fixture([(100,1,2),(100,1,1)])
    def test_normal_affects_only_selected(self):
        original=[(0,0,0),(200,1,1)]
        out,report=route.plan([module("A",100,"normal","native-royal")],original,{100,200},True)
        self.assertEqual(out,original+[(100,0,2),(100,1,2)])
        self.assertEqual(original,[(0,0,0),(200,1,1)])
        self.assertEqual(len(report),2)
    def test_priority_custom_never_falls_back(self):
        high=module("Ghost",100,"normal","ghost")
        lower=module("Royal",100,"all-native","native-royal")
        out,report=route.plan([high,lower],[(0,0,0)],{100},True)
        self.assertNotIn((100,1,2),out)
        self.assertNotIn((100,0,2),out)
        self.assertIn((100,2,2),out)
        self.assertNotIn((100,3,2),out) # already Royal; no added record
        self.assertIn("custom-recipe-pending",{x["state"] for x in report})
        self.assertIn("shadowed",{x["state"] for x in report})
    def test_unknown_manga_not_guessed(self):
        single=module("A",100,"glossy","native-royal")
        out,report=route.plan([single],[],{100},False)
        self.assertEqual(out,[])
        self.assertEqual(report[0]["state"],"ambiguous-manga-route")
        both=module("B",100,"manga-glossy","native-royal")
        out,_=route.plan([single,both],[],{100},False)
        self.assertEqual(out,[(100,2,2)])
    def test_existing_route_only_selected_and_noop(self):
        original=[(0,0,0),(100,1,2),(200,1,1)]
        out,_=route.plan([module("A",100,"normal","native-glossy")],original,{100,200},True)
        self.assertEqual(out,[(0,0,0),(100,1,1),(200,1,1),(100,0,1)])
        out,_=route.plan([module("A",999,"normal","native-royal")],original,{100},True)
        self.assertEqual(out,original)
    def test_millennium_unavailable(self):
        out,report=route.plan([module("A",100,"millennium","native-royal")],[],{100},True)
        self.assertEqual(out,[])
        self.assertEqual(report[0]["state"],"unavailable-original-slot")
    def test_priority_different_cards(self):
        out,_=route.plan([module("A",100,"normal","native-royal"),module("B",200,"normal","native-glossy")],[],{100,200},True)
        self.assertEqual(out,[(100,0,2),(100,1,2),(200,0,1),(200,1,1)])
