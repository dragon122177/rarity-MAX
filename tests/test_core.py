import copy
import unittest
from PIL import Image
import core

class Profiles(unittest.TestCase):
    def test_priority_and_linked_mod(self):
        a=core.initial_profile();b=core.initial_profile()
        a["assignments"]=[{"cardId":"stardust","preset":"ghost"},{"cardId":"neos","preset":"ruby","modId":"hero"}]
        b["assignments"]=[{"cardId":"stardust","preset":"diamond","modId":"frame"}]
        cards,_=core.resolve([a,b],{"hero"})
        self.assertEqual(cards["stardust"]["name"],"Ghost")
        self.assertEqual(cards["neos"]["name"],"Ruby")
        cards,_=core.resolve([a,b],{"frame"})
        self.assertEqual(cards["stardust"]["name"],"Diamond")
        self.assertNotIn("neos",cards)
    def test_properties_preserve_unrelated(self):
        t={"m_SavedProperties":{"m_Floats":[("_A",1),("_B",2)],"m_Colors":[]}}
        self.assertEqual(core.update_properties(t,{"floats":{"_A":3}})["m_SavedProperties"]["m_Floats"],[("_A",3),("_B",2)])
        with self.assertRaises(ValueError):core.update_properties(t,{"floats":{"_Missing":1}})
    def test_pattern_and_alpha(self):
        im=Image.new("RGBA",(80,110),(10,70,150,93))
        result=core.bake(im,core.PRESETS["diamond"])
        self.assertEqual(result.size,im.size)
        self.assertEqual(result.getchannel("A").tobytes(),im.getchannel("A").tobytes())
        self.assertNotEqual(result.tobytes(),im.tobytes())
        with self.assertRaises(ValueError):core.bake(im,core.PRESETS["native-royal"])
    def test_reject_invalid(self):
        p=core.initial_profile();p["assignments"]=[{"cardId":"../../file","preset":"ghost"}]
        with self.assertRaises(ValueError):core.validate_profile(p)
    def test_native_ambiguity(self):
        self.assertEqual(core.STYLE_NAMES["royal"],("RoyalStyle","SecretStyle"))

if __name__=="__main__":unittest.main()
