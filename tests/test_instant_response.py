import unittest
from instant_response import instant_response

class InstantTests(unittest.TestCase):
    def test_closed_vocabulary(self):
        for q in ('hello',' HI! ','thank you','hey'):
            self.assertIsNotNone(instant_response(q,user='U',administrators={'U'}))
        for q in ('hello project','-l hello','-c hello','help','hello; status',None,' '*65+'hi'):
            self.assertIsNone(instant_response(q,user='U',administrators={'U'}))
    def test_authorization(self):
        for user in ('V','*',None):
            self.assertIsNone(instant_response('hello',user=user,administrators={'U','*'}))
