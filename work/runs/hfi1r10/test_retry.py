import unittest

from verify_retry import R9_IMAGE, verify


class RetryRegressionTests(unittest.TestCase):
    def test_candidate_preserves_exhausted_budget_on_both_archived_paths(self):
        report = verify()
        self.assertEqual(report["candidate_exhaustion_carry"], 0)
        self.assertEqual({frame["path"] for frame in report["frames"]},
                         {"display worker", "TDR reset worker"})
        self.assertEqual(len({frame["slot"] for frame in report["frames"]}), 2)

    def test_original_binary_is_rejected_on_zero_budget(self):
        with self.assertRaisesRegex(ValueError, "incorrect transition on 0x0"):
            verify(R9_IMAGE)


if __name__ == "__main__":
    unittest.main()
