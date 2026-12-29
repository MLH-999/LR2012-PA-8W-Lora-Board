import unittest
from copy import deepcopy
from compare import HERE, F, CASES, baseline, validate, load, manifest, summarize

class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.b = baseline()
        self.a = deepcopy(load(F/"round2/answers.json"))

    def test_frozen_sources_and_evidence(self):
        self.assertEqual(manifest(), load(HERE/"inputs.json"))
        self.assertEqual({k: summarize(HERE/"runs"/k) for k in CASES}, load(HERE/"expected.json"))

    def test_historical_questions(self):
        a, b = [(CASES[k]/"question.txt").read_text(encoding="utf8").strip() for k in ("hy1","kimi1")]
        self.assertEqual(a.replace("WB-R2-01。","KIMI-APP-PCB-01。").replace("用R1实测","用R2实测"),b)

    def test_fixed_override(self):
        self.a["candidates"][1]["U1"] = [1, 2, 0]
        with self.assertRaisesRegex(ValueError, "SEED_SET"):
            validate(self.b, self.a)

    def test_duplicate(self):
        self.a["candidates"][2] = self.a["candidates"][0]
        with self.assertRaisesRegex(ValueError, "DUPLICATE"):
            validate(self.b, self.a)

    def test_invalid_angle(self):
        self.a["candidates"][0]["C1"][2] = 45
        with self.assertRaisesRegex(ValueError, "SEED_POSE"):
            validate(self.b, self.a)

    def test_extra_run(self):
        self.a["candidates"].append(self.a["candidates"][0])
        with self.assertRaisesRegex(ValueError, "EXPECTED_THREE"):
            validate(self.b, self.a)

    def test_override_cost(self):
        self.a["rules"] = {}
        with self.assertRaisesRegex(ValueError, "EXPECTED_1"):
            validate(self.b, self.a)

if __name__ == "__main__":
    unittest.main()
