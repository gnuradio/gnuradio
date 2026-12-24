#!/usr/bin/env python3
#
# Copyright 2020 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Unit tests for fft.window
"""

import numpy
from gnuradio import gr_unittest
from gnuradio import fft


class test_window(gr_unittest.TestCase):
    """
    Unit tests for fft.window
    """

    def setUp(self):
        pass

    def tearDown(self):
        pass

    def test_normwin(self):
        """
        Verify window normalization
        """
        win = fft.window.build(
            fft.window.WIN_BLACKMAN_hARRIS,
            21,
            normalize=True)
        power = numpy.sum([x * x for x in win]) / len(win)
        self.assertAlmostEqual(power, 1.0, places=6)

    def test_riemann(self):
        """
        Verify the Riemann window is sinc() sampled evenly over [-1, 1]
        """
        for ntaps in (1, 2, 3, 4, 5, 8, 9, 64, 65):
            win = fft.window.riemann(ntaps)
            if ntaps == 1:
                ref = [1.0]
            else:
                n = numpy.arange(ntaps)
                ref = numpy.sinc(2.0 * n / (ntaps - 1) - 1.0)
            self.assertFloatTuplesAlmostEqual(win, ref, 6)

    def test_riemann_peak(self):
        """
        Verify an odd-length Riemann window peaks at exactly 1 in the middle
        """
        for ntaps in (5, 9, 65):
            win = fft.window.riemann(ntaps)
            self.assertAlmostEqual(win[ntaps // 2], 1.0, places=6)
            self.assertEqual(max(win), win[ntaps // 2])


if __name__ == '__main__':
    gr_unittest.run(test_window)
