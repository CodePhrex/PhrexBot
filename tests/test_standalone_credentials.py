import unittest
from unittest.mock import patch, Mock
import standalone_credentials as c

TOKEN="github_pat_"+"A"*40

class CredentialTests(unittest.TestCase):
    def test_reuse(self):
        with patch.object(c,"load",return_value=TOKEN), patch.object(c,"save") as save:
            prompt=Mock(side_effect=AssertionError)
            self.assertEqual(c.acquire(prompt),(TOKEN,"Windows Credential Manager"))
            save.assert_not_called()
    def test_remember(self):
        with patch.object(c,"load") as load, patch.object(c,"save") as save:
            self.assertEqual(c.acquire(lambda:TOKEN,remember=True)[0],TOKEN)
            load.assert_not_called()
            save.assert_called_once_with(TOKEN)
    def test_force(self):
        with patch.object(c,"load") as load, patch.object(c,"save") as save:
            self.assertEqual(c.acquire(lambda:TOKEN,force=True),(TOKEN,"manual entry"))
            load.assert_not_called()
            save.assert_not_called()
    def test_unavailable(self):
        with patch.object(c,"load",side_effect=OSError):
            self.assertEqual(c.acquire(lambda:TOKEN),(TOKEN,"manual entry"))
    def test_invalid(self):
        with patch.object(c,"save") as save:
            with self.assertRaises(ValueError): c.acquire(lambda:"invalid",remember=True)
            save.assert_not_called()
    def test_write_failure(self):
        with patch.object(c,"save",side_effect=OSError):
            with self.assertRaises(OSError): c.acquire(lambda:TOKEN,remember=True)
