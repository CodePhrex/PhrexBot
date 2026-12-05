import unittest
from circuit_components import gauge, distribution, intelligence_diagram
from circuit_presentation import masthead, module, console, border

class CircuitTests(unittest.TestCase):
    def test_gauge_bounds(self):
        self.assertEqual(gauge(0),"["+"."*20+"]")
        self.assertEqual(gauge(50),"["+"#"*10+"."*10+"]")
        self.assertEqual(gauge(100),"["+"#"*20+"]")
    def test_invalid_gauge(self):
        for value in (-1,101,float("nan"),True):
            with self.assertRaises(ValueError):
                gauge(value)
    def test_distribution(self):
        self.assertEqual(distribution([("A",10),("B",5)])[1].count("#"),10)
        self.assertEqual(distribution([("A",0)])[0].count("#"),0)
    def test_diagram_disclaimer(self):
        self.assertIn("CONCEPTUAL ARCHITECTURE",intelligence_diagram()[0])
        self.assertIn("Availability reported separately.",intelligence_diagram()[-1])
    def test_alignment(self):
        for line in masthead().splitlines():
            self.assertEqual(len(line),70)
        self.assertEqual(len(border(True)),70)
    def test_console_budget(self):
        result=console([module("MODULE",["sample"])]*5)
        self.assertTrue(all(len(p)<=2800 for p in result))
        self.assertEqual("\n".join(result).count("sample"),5)
