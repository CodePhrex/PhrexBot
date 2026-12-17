import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from brilliance_enrollment import enroll,eligibility,enrollment_command

class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.memory=NeuralMemory(Path(t.name)/"test.db")
        self.jobs=LearningObjectives(self.memory)

    def test_preview_and_confirm(self):
        ready,blocked=eligibility("Linux")
        self.assertEqual(ready,["Linux kernel"])
        self.assertEqual(len(blocked),23)
        self.assertIn("1 routable; 23 blocked",enrollment_command(self.memory,"T1:U1","enroll Linux"))
        self.assertEqual(self.jobs.inventory("T1:U1"),[])
        with self.assertRaises(ValueError):
            enroll(self.memory,"T1:U1","Linux")
        first=enroll(self.memory,"T1:U1","Linux",confirm=True)
        again=enroll(self.memory,"T1:U1","Linux",confirm=True)
        self.assertEqual(first["created"],again["existing"])
        self.assertEqual(again["created"],[])
        self.assertEqual(self.jobs.inventory("T1:U2"),[])
        self.assertEqual(self.memory.count("T1:U1"),0)

    def test_capacity_atomic(self):
        for i in range(99):
            self.jobs.queue("T1:U1","fixture "+str(i))
        with patch("brilliance_enrollment.eligibility",return_value=(["Linux kernel","Bash"],[])):
            with self.assertRaises(ValueError):
                enroll(self.memory,"T1:U1","Linux",confirm=True)
        self.assertEqual(len(self.jobs.inventory("T1:U1",100)),99)
