import unittest
from app_home import build_home

class AppHomeTests(unittest.TestCase):
    def test_member(self):
        view=build_home(team="T1",expected_team="T1",user="U2",administrators={"U1"})
        self.assertEqual(view["type"],"home")
        self.assertNotIn("/phrex dashboard",str(view))
    def test_admin(self):
        view=build_home(team="T1",expected_team="T1",user="U1",administrators={"U1"})
        self.assertIn("/phrex dashboard",str(view))
        self.assertLess(len(view["blocks"]),100)
    def test_wrong_team(self):
        with self.assertRaises(PermissionError):
            build_home(team="T2",expected_team="T1",user="U1",administrators={"U1"})

    def test_circuit_and_native_navigation(self):
        view=build_home(team="T1",expected_team="T1",user="U2",administrators={"U1"})
        self.assertIn("CODEPHREX // END OF TRANSMISSION",str(view))
        self.assertIn("01 // PROJECT INTELLIGENCE",str(view))
        actions=[b for b in view["blocks"] if b["type"]=="actions"]
        self.assertEqual([e["url"] for e in actions[0]["elements"]],["https://github.com/CodePhrex","https://slack.com/help"])
        for b in view["blocks"]:
            if b["type"]=="section":
                self.assertLessEqual(len(b["text"]["text"]),3000)
    def test_missing_identity(self):
        with self.assertRaises(PermissionError):
            build_home(team="T1",expected_team="T1",user="*",administrators={"*"})
