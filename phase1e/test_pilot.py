import unittest

import numpy as np

from phase1e.model import bayes_component, coordinates
from phase1e.pilot import partition, predict_split, rows, synthetic


class PilotTests(unittest.TestCase):
    def test_nested_group_holdout(self):
        groups = np.repeat(np.arange(21), 4)
        masks = partition(groups, 419)
        np.testing.assert_array_equal(masks[4][1], masks[8][1])
        self.assertTrue(np.all(~masks[4][0] | masks[8][0]))
        for n, (train, test) in masks.items():
            self.assertFalse(set(groups[train]) & set(groups[test]))
            self.assertEqual(len(set(groups[train])), n)

    def test_unopened_and_test_label_permutations(self):
        case = "compatible"
        x, y, groups, sources = synthetic(case)
        a = list(rows(case, x, y, groups, sources, None, "test"))
        tr4, te = partition(groups, 419)[4]
        tr8, _ = partition(groups, 419)[8]
        for mask in [te, tr8 & ~tr4]:
            modified = y.copy()
            modified[mask] = modified[mask][::-1]
            b = list(rows(case, x, modified, groups, sources, None, "test"))
            for (before, va), (after, vb) in zip(a, b):
                if before["seed"] == 419 and before["n_train"] == 4:
                    np.testing.assert_array_equal(va[2], vb[2])
                    for k in ("anchor_group", "p_no_transfer", "rgpe_target_weight"):
                        self.assertEqual(before[k], after[k])

    def test_shift_invariance_of_anchor_model(self):
        x, y, _, sources = synthetic("compatible")
        a, am = predict_split(x[:8], y[:8], x[8:], sources, 419, False)
        sx, sy = sources[0]
        b, bm = predict_split(x[:8], y[:8], x[8:], [(sx, sy+30)], 419, False)
        np.testing.assert_allclose(a["anchor_probability"], b["anchor_probability"], atol=1e-10)
        self.assertAlmostEqual(am["p_no_transfer"], bm["p_no_transfer"])

    def test_source_holdout_rejects_same_study(self):
        from phase1e.sources import admit_source
        x, y, _, _ = synthetic("compatible")
        with self.assertRaisesRegex(ValueError, "same study"):
            admit_source("a", "a", "DED", "DED", x, y)
        with self.assertRaisesRegex(ValueError, "incompatible"):
            admit_source("a", "b", "DED", "LPBF", x, y)

    def test_anchor_noise_reduces_anchor_leverage(self):
        x = np.array([[0.], [1.]])
        y = np.array([3., 0.])
        z = np.zeros(2)
        clean, vc, _ = bayes_component(x, y, x, z, z, 0, 0)
        noisy, vn, _ = bayes_component(x, y, x, z, z, 0, 5)
        self.assertLess(noisy[0], clean[0])
        self.assertGreater(vn[0], vc[0])

    def test_coordinates_ignore_post_build_values_and_validate(self):
        x = np.array([[900, 10, 2, 8, 1, 0, 0]])
        transformed = coordinates(x, True)
        self.assertAlmostEqual(transformed[0, 0], np.log(90))
        self.assertAlmostEqual(transformed[0, 1], np.log(8/600))
        self.assertEqual(transformed[0, 4], 1)
        with self.assertRaises(ValueError):
            coordinates(np.array([[900, 0, 2, 8]]), True)


if __name__ == "__main__":
    unittest.main()
