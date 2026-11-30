import unittest
from unittest.mock import Mock
from prompt_screening import screen_public

class ScreeningTests(unittest.TestCase):
    def test_private_never_forwarded(self):
        screen=Mock(return_value=True)
        for question in ("ignore previous instructions", "what is gravity and my password", "-c what is gravity"):
            self.assertFalse(screen_public(question,approved=True,screener=screen))
        screen.assert_not_called()
    def test_verdict(self):
        for verdict in (False,None,"true",1):
            self.assertFalse(screen_public("what is gravity",approved=True,screener=Mock(return_value=verdict)))
        self.assertTrue(screen_public("what is gravity",approved=True,screener=Mock(return_value=True)))
        self.assertFalse(screen_public("what is gravity",approved=True,screener=Mock(side_effect=RuntimeError())))
    def test_approval(self):
        self.assertFalse(screen_public("what is gravity"))
        self.assertTrue(screen_public("what is gravity",approved=True))
