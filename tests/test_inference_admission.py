import unittest
from unittest.mock import patch, Mock
from inference_admission import admission, ResourceBusy

class AdmissionTests(unittest.TestCase):
    @patch("inference_admission.psutil.cpu_percent", return_value=20)
    @patch("inference_admission.psutil.virtual_memory")
    def test_policy(self, memory, cpu):
        for percent, expected in ((60,"5m"),(80,"30s"),(90,0)):
            memory.return_value=Mock(percent=percent,available=2*1024**3)
            with admission() as actual:
                self.assertEqual(actual,expected)
                with self.assertRaises(ResourceBusy):
                    with admission(): pass
        memory.return_value=Mock(percent=95,available=2*1024**3)
        with self.assertRaises(ResourceBusy):
            with admission(): pass
        memory.return_value=Mock(percent=50,available=1)
        with self.assertRaises(ResourceBusy):
            with admission(): pass
        memory.return_value=Mock(percent=50,available=2*1024**3)
        with admission(): pass

    @patch("inference_admission.psutil.cpu_percent", return_value=100)
    def test_cpu_pressure(self, cpu):
        with self.assertRaisesRegex(ResourceBusy, "CPU pressure"):
            with admission(): pass
