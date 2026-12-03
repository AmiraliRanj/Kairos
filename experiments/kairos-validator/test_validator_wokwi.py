import unittest
from app import Validator, code_for_slot


class KairosTests(unittest.TestCase):
    def test_vector_and_rollover(self):
        self.assertEqual(code_for_slot(1), "459")
        v = Validator()
        self.assertEqual(v.check(code_for_slot(100), 3000), "APPROVED")
        self.assertEqual(v.check(code_for_slot(100), 3029), "REPLAY")
        self.assertEqual(v.check(code_for_slot(101), 3030), "APPROVED")

    def test_lockout_and_unlock(self):
        v = Validator()
        wrong = "000" if code_for_slot(100) != "000" else "001"
        for _ in range(4):
            self.assertEqual(v.check(wrong, 3000), "INVALID")
        self.assertEqual(v.check(wrong, 3000), "LOCKED")
        self.assertEqual(v.check(code_for_slot(101), 3059), "LOCKED")
        self.assertEqual(v.check(code_for_slot(102), 3060), "APPROVED")

    def test_malformed_and_leading_zero(self):
        v = Validator()
        self.assertEqual(v.check("\u06f1\u06f2\u06f3", 30), "MALFORMED")
        slot = next(i for i in range(1000) if code_for_slot(i).startswith("0"))
        self.assertEqual(v.check(code_for_slot(slot), slot * 30), "APPROVED")


if __name__ == "__main__":
    unittest.main()
