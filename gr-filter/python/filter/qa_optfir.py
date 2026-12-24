#!/usr/bin/env python
#
# Copyright 2026 Joshua Herbert Japheth
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#

import numpy

from gnuradio import gr_unittest
from gnuradio.filter import optfir

FS = 48000.0


def magnitude(taps, freqs):
    """Magnitude of the frequency response of taps at freqs (in Hz)."""
    n = numpy.arange(len(taps))
    return numpy.abs(numpy.exp(-2j * numpy.pi * numpy.outer(freqs, n) / FS) @ numpy.asarray(taps))


class test_optfir(gr_unittest.TestCase):

    def check_response(self, taps, gain, stop_band, pass_bands):
        stop = magnitude(taps, numpy.linspace(*stop_band, 200))
        self.assertLess(stop.max(), gain * 10**(-55 / 20))
        for pass_band in pass_bands:
            passed = magnitude(taps, numpy.linspace(*pass_band, 200))
            self.assertLess(numpy.abs(passed / gain - 1).max(), 0.02)

    def test_001_high_pass_gain(self):
        for gain in (0.5, 1.0, 2.0):
            taps = optfir.high_pass(gain, FS, 5000, 6000, 0.1, 60)
            self.check_response(taps, gain, (0, 5000), [(6000, FS / 2)])

    def test_002_complex_band_reject(self):
        for gain in (0.5, 1.0, 2.0):
            taps = optfir.complex_band_reject(gain, FS, 5000, 6000, 9000, 10000, 0.1, 60)
            self.check_response(taps, gain, (6000, 9000),
                                [(-FS / 2, 5000), (10000, FS / 2)])

    def test_003_complex_band_reject_band_edge_order(self):
        for edges, message in (((6000, 5000, 9000, 10000), "first pass band below stop band"),
                               ((5000, 9000, 6000, 10000), "stop band corner frequencies"),
                               ((5000, 6000, 6000, 10000), "stop band corner frequencies"),
                               ((5000, 6000, 10000, 9000), "stop band below second pass band")):
            with self.assertRaisesRegex(ValueError, message):
                optfir.complex_band_reject(1.0, FS, *edges, 0.1, 60)


if __name__ == '__main__':
    gr_unittest.run(test_optfir)
