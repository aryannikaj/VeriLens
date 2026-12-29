"""Offline unit tests on synthetic numeric fixtures, independent of model downloads."""

import unittest
from PIL import Image
from extract_openfake import VIEWS, np, views
from train_openfake import MODELS, decisions, fit, metrics, predict, regressions


class PilotTests(unittest.TestCase):
    def test_conflict_and_cutoffs(self):
        primary = np.array([0.9, 0.25, 0.9, 0.25, 0.5])
        secondary = np.array([0.25, 0.9, 0.5, 0.25, 0.7])
        np.testing.assert_array_equal(decisions(primary, secondary), [-1, -1, 1, 0, -1])

    def test_abstentions_do_not_count_as_correct(self):
        truth = np.array([0, 0, 1, 1])
        scores = np.array([0.98, 0.35, 0.21, 0.8])
        result = metrics(truth, scores, decisions(scores))
        self.assertEqual(result["accuracy"], 0.5)
        self.assertEqual(result["coverage"], 0.5)
        self.assertEqual(result["flagged_real"], 1)
        self.assertEqual(result["missed_synthetic"], 1)
        self.assertEqual(result["correct_decisions"], 0)

    def test_phone_only(self):
        scores = np.array([0.95, 0.4])
        result = metrics(np.zeros(2), scores, decisions(scores))
        self.assertEqual(result["fpr"], 0.5)
        self.assertIsNone(result["auc"])
        self.assertIsNone(result["recall"])

    def test_more_phone_false_alarms_blocks_an_accuracy_gain(self):
        baseline = dict(accuracy=0.6, flagged_real=1, missed_synthetic=1, correct_decisions=10)
        report = {
            f"{split}_{view}": dict(sdxl=baseline, ensemble=dict(baseline, accuracy=0.8))
            for split in ("test", "phone_test")
            for view in VIEWS
        }
        self.assertEqual(regressions(report), [])
        report["phone_test_jpeg"]["ensemble"]["flagged_real"] = 2
        self.assertEqual(regressions(report), ["jpeg: more phone photos flagged"])

    def test_fit_never_normalizes_on_validation(self):
        x = np.array([-1.0, 1.0, -2.0, 2.0, -10.0, 20.0])[:, None]
        blocks = {k: x for k in (*MODELS, "freq", "margins")}
        train = np.arange(6) < 4
        head, _ = fit(blocks, (x[:, 0] > 0).astype(int), train, ~train)
        np.testing.assert_array_equal(head["mean"], np.zeros_like(head["mean"]))
        self.assertTrue(np.array_equal(predict(blocks, head) > 0.5, x[:, 0] > 0))
        with self.assertRaises(ValueError):
            fit(blocks, x[:, 0], train, train)

    def test_transforms_keep_original(self):
        image = Image.new("RGB", (1600, 1200), "orange")
        original, shared, screen = views(image)
        self.assertIs(original, image)
        self.assertEqual(original.size, (1600, 1200))
        self.assertEqual(shared.size, (960, 720))
        self.assertEqual(screen.size, (540, 900))


if __name__ == "__main__":
    unittest.main()
