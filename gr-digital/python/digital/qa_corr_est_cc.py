#!/usr/bin/env python
#
# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#


import cmath

from gnuradio import gr, gr_unittest, digital, blocks


class test_corr_est_cc(gr_unittest.TestCase):

    def setUp(self):
        self.tb = gr.top_block()

    def tearDown(self):
        self.tb = None

    def run_corr_est(self, symbols, set_later, data):
        if set_later:
            # start with a different word, then switch to the one under test
            est = digital.corr_est_cc([1, -1j, -1, 1j], 1, 0, 0.9)
            est.set_symbols(symbols)
        else:
            est = digital.corr_est_cc(symbols, 1, 0, 0.9)
        src = blocks.vector_source_c(data, False)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, est, dst)
        self.tb.run()
        return [t.offset for t in dst.tags()
                if gr.pmt.symbol_to_string(t.key) == "corr_start"]

    def test_set_symbols_matches_constructor(self):
        # A sync word that is not symmetric, so that the time reversal and
        # the conjugate matter.
        symbols = [cmath.exp(1j * 0.3 * n * n) for n in range(16)]
        data = [0j] * 300 + symbols + [0j] * 300

        from_ctor = self.run_corr_est(symbols, False, data)
        self.tb = gr.top_block()
        from_setter = self.run_corr_est(symbols, True, data)

        self.assertEqual(len(from_ctor), 1)
        self.assertEqual(from_setter, from_ctor)


if __name__ == '__main__':
    gr_unittest.run(test_corr_est_cc)
