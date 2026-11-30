import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

class WrapperTemplateTests(unittest.TestCase):
    def test_service_entry_and_data_root(self):
        root = ET.parse(Path(__file__).resolve().parents[1] / 'deploy/windows/PhrexIntelligence.xml').getroot()
        self.assertEqual(root.findtext('id'), 'PhrexIntelligence')
        self.assertEqual(root.findtext('arguments'), r'"%BASE%\app\service_entry.py"')
        self.assertEqual(root.find('env').attrib, {'name': 'PHREX_DATA_ROOT', 'value': r'%ProgramData%\CodePhrex\Phrex'})
        self.assertEqual(root.findtext('startmode'), 'Manual')
