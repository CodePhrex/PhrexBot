import unittest
from unittest.mock import patch as admission_patch, Mock as AdmissionMock
from unittest.mock import patch
from natural import NaturalRouter,is_natural

class NaturalTests(unittest.TestCase):
    def test_routing(self):
        self.assertTrue(is_natural('Hello, how are you?'))
        self.assertFalse(is_natural('status droidlab'))
        self.assertTrue(is_natural('status of my projects'))
    def test_status_without_inference(self):
        with patch('natural.LocalIntelligence') as ai, patch('natural.configured_cloud') as cloud:
            report = AdmissionMock(return_value='alpha: Data unavailable\nbeta: Latest workflow: success')
            repos = {'alpha':'CodePhrex/A','beta':'CodePhrex/B'}
            r = NaturalRouter('local','T',{'U'},repos,'token',report)
            r.gate = AdmissionMock()
            result = r.answer('What is the status of my projects?',{'team_id':'T','user_id':'U'})
            self.assertIn('beta: Latest workflow: success',result)
            self.assertIn('alpha: Data unavailable',result)
            report.assert_called_once_with('digest',repos,'token')
            ai.return_value.answer.assert_not_called()
            cloud.return_value.answer.assert_not_called()
    def test_exact_intent(self):
        from natural import operational_intent
        self.assertEqual(operational_intent(' STATUS OF MY PROJECTS? '),'digest')
        for q in ('-l status of my projects','status of my projects and delete them','status of project alpha'):
            self.assertIsNone(operational_intent(q))
    def test_expanded_operational_intent(self):
        from natural import operational_intent
        repos = {'droidlab':'CodePhrex/DroidLab'}
        for q in ('status update', 'Give me a status update!', 'please give me a status update'):
            self.assertEqual(operational_intent(q,repos),'digest')
        for q in ('status of project droidlab','How is DroidLab doing?','give me a status update on droidlab'):
            self.assertEqual(operational_intent(q,repos),'digest droidlab')
        for q in ('status of unknown','status of droidlab and delete it','status of my bank account'):
            self.assertIsNone(operational_intent(q,repos))

    def test_alias_status_bypasses_model(self):
        with patch('natural.LocalIntelligence') as ai, patch('natural.configured_cloud') as cloud:
            repos={'droidlab':'CodePhrex/DroidLab'}
            report=AdmissionMock(return_value='droidlab: Latest workflow: success')
            r=NaturalRouter('local','T',{'U'},repos,'token',report)
            r.gate=AdmissionMock()
            result=r.answer('Give me a status update on DroidLab',{'team_id':'T','user_id':'U'})
            self.assertIn('success',result)
            report.assert_called_once_with('digest droidlab',repos,'token')
            ai.return_value.answer.assert_not_called()
            cloud.return_value.answer.assert_not_called()

    def test_denial(self):
        with patch('natural.LocalIntelligence') as ai:
            r=NaturalRouter('local','T',{'U'},{},'token',None)
            with self.assertRaises(PermissionError):
                r.answer('hello',{'team_id':'T','user_id':'OTHER'})
            ai.return_value.answer.assert_not_called()


def setUpModule():
    global _admission_fixture
    _admission_fixture = admission_patch("inference_admission.psutil.virtual_memory", return_value=AdmissionMock(percent=50, available=2*1024**3))
    _admission_fixture.start()
    unittest.addModuleCleanup(_admission_fixture.stop)
