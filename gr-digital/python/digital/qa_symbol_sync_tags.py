#!/usr/bin/env python3
#
# Copyright 2026 Sravya Mummana
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#

import numpy as np
import pmt
from gnuradio import gr, gr_unittest, blocks, digital


def mk_tag(offset, key, value):
    t = gr.tag_t()
    t.offset = offset
    t.key = pmt.intern(key)
    t.value = value
    return t


def time_est(off, v=0.2):
    return mk_tag(off, "time_est", pmt.from_double(v))


def clock_est(off, v=0.2, period=4.8):
    return mk_tag(off, "clock_est",
                  pmt.make_tuple(pmt.from_double(v), pmt.from_double(period)))


def other(off):
    return mk_tag(off, "unrelated", pmt.from_long(1))


class qa_symbol_sync_tags(gr_unittest.TestCase):
    """Tag-directed resync in symbol_sync_{ff,cc} (find_sync_tag)."""

    KINDS = {
        "ff": (np.float32, blocks.vector_source_f, blocks.vector_sink_f,
               digital.symbol_sync_ff),
        "cc": (np.complex64, blocks.vector_source_c, blocks.vector_sink_c,
               digital.symbol_sync_cc),
    }

    def run_block(self, kind, tags, n_syms=1000):
        dtype, src_cls, snk_cls, sync_cls = self.KINDS[kind]
        rng = np.random.default_rng(1)
        syms = rng.choice([-1.0, 1.0], n_syms)
        data = np.repeat(syms, 4).astype(dtype).tolist()
        tb = gr.top_block()
        src = src_cls(data, False, 1, tags)
        sync = sync_cls(
            digital.TED_MUELLER_AND_MULLER, 4.0, 0.045, 1.0, 1.0, 1.5, 1,
            digital.constellation_bpsk().base(), digital.IR_MMSE_8TAP,
            128, [])
        snk = snk_cls()
        tb.connect(src, sync, snk)
        tb.run()
        return np.array(snk.data())

    def test_001_time_est_only_smoke(self):
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                out = self.run_block(kind, [time_est(2000)])
                self.assertGreater(len(out), 0)

    def test_002_unrelated_tag_between_time_est_and_clock_est(self):
        # Regression test for #8288: an unrelated tag between time_est and
        # clock_est must not hide the clock_est.
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                a = self.run_block(kind, [time_est(2000), clock_est(2000)])
                b = self.run_block(
                    kind, [time_est(2000), other(2000), clock_est(2000)])
                self.assertEqual(len(a), len(b))
                np.testing.assert_array_equal(a, b)

    def test_003_several_unrelated_tags_between(self):
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                a = self.run_block(kind, [time_est(2000), clock_est(2000)])
                b = self.run_block(
                    kind, [time_est(2000), other(2000), other(2000),
                           clock_est(2000)])
                np.testing.assert_array_equal(a, b)

    def test_004_unrelated_tag_at_later_offset(self):
        # A tag at a different offset must not affect the time_est/clock_est pair.
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                a = self.run_block(kind, [time_est(2000), clock_est(2000)])
                b = self.run_block(
                    kind, [time_est(2000), clock_est(2000), other(2001)])
                np.testing.assert_array_equal(a, b)

    def test_005_clock_est_changes_output(self):
        # Sanity check: the clock_est tag is actually used.
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                a = self.run_block(kind, [time_est(2000), clock_est(2000)])
                none = self.run_block(kind, [time_est(2000)])
                self.assertNotEqual(len(a), len(none))


if __name__ == '__main__':
    gr_unittest.run(qa_symbol_sync_tags)
