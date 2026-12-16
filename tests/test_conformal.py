"""Tests for exact split-conformal quantiles."""
import unittest

import numpy as np

from refaudit.conformal import (exact_conformal_quantile, interpolated_quantile,
                                empirical_coverage)


class TestExactConformal(unittest.TestCase):
    def test_order_statistic_rule(self):
        s = np.arange(1, 11, dtype=float)          # n = 10, alpha = 0.1
        k = int(np.ceil((10 + 1) * 0.9))           # 10
        self.assertEqual(exact_conformal_quantile(s, 0.1), s[k - 1])

    def test_differs_from_interpolation(self):
        s = np.arange(1, 11, dtype=float)
        self.assertNotEqual(exact_conformal_quantile(s, 0.1),
                            interpolated_quantile(s, 0.1))

    def test_small_calibration_set_is_conservative(self):
        # n = 5, alpha = 0.1 -> k = ceil(5.4) = 6 > n
        self.assertEqual(exact_conformal_quantile([1, 2, 3, 4, 5], 0.1), float("inf"))

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            exact_conformal_quantile([], 0.1)
        with self.assertRaises(ValueError):
            exact_conformal_quantile([1, 2], 0.0)

    def test_coverage_meets_nominal_on_exchangeable_data(self):
        rng = np.random.default_rng(20261108)
        cov = []
        for _ in range(200):
            cal = rng.exponential(size=100)
            test = rng.exponential(size=400)
            cov.append(empirical_coverage(cal, test, 0.1, exact=True))
        self.assertGreaterEqual(float(np.mean(cov)), 0.88)
        self.assertLessEqual(float(np.mean(cov)), 0.95)


if __name__ == "__main__":
    unittest.main()
