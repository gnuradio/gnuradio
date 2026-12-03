#!/usr/bin/env python
#
# Copyright 2008,2010,2012,2013 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#


from gnuradio import gr, gr_unittest, filter, blocks
import pmt


def make_tag(key, value, offset, srcid=None):
    tag = gr.tag_t()
    tag.key = pmt.string_to_symbol(key)
    tag.value = pmt.to_pmt(value)
    tag.offset = offset
    if srcid is not None:
        tag.srcid = pmt.to_pmt(srcid)
    return tag


def fir_filter(x, taps, decim=1):
    y = []
    x2 = (len(taps) - 1) * [0, ] + x
    for i in range(0, len(x), decim):
        yi = 0
        for j in range(len(taps)):
            yi += taps[len(taps) - 1 - j] * x2[i + j]
        y.append(yi)
    return y


class test_filter(gr_unittest.TestCase):

    def setUp(self):
        self.tb = gr.top_block()

    def tearDown(self):
        self.tb = None

    def test_fir_filter_fff_001(self):
        decim = 1
        taps = 20 * [0.5, 0.5]
        src_data = 40 * [1, 2, 3, 4]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_f(src_data)
        op = filter.fir_filter_fff(decim, taps)
        dst = blocks.vector_sink_f()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertFloatTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_fff_002(self):
        decim = 4
        taps = 20 * [0.5, 0.5]
        src_data = 40 * [1, 2, 3, 4]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_f(src_data)
        op = filter.fir_filter_fff(decim, taps)
        dst = blocks.vector_sink_f()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertFloatTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_ccf_001(self):
        decim = 1
        taps = 20 * [0.5, 0.5]
        src_data = 40 * [1 + 1j, 2 + 2j, 3 + 3j, 4 + 4j]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_c(src_data)
        op = filter.fir_filter_ccf(decim, taps)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertComplexTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_ccf_002(self):
        decim = 4
        taps = 20 * [0.5, 0.5]
        src_data = 40 * [1 + 1j, 2 + 2j, 3 + 3j, 4 + 4j]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_c(src_data)
        op = filter.fir_filter_ccf(decim, taps)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertComplexTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_ccc_001(self):
        decim = 1
        taps = 20 * [0.5 + 1j, 0.5 + 1j]
        src_data = 40 * [1 + 1j, 2 + 2j, 3 + 3j, 4 + 4j]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_c(src_data)
        op = filter.fir_filter_ccc(decim, taps)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertComplexTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_ccc_002(self):
        decim = 1
        taps = filter.firdes.low_pass(1, 1, 0.1, 0.01)
        src_data = 10 * [1 + 1j, 2 + 2j, 3 + 3j, 4 + 4j]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_c(src_data)
        op = filter.fir_filter_ccc(decim, taps)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertComplexTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_ccc_003(self):
        decim = 4
        taps = 20 * [0.5 + 1j, 0.5 + 1j]
        src_data = 40 * [1 + 1j, 2 + 2j, 3 + 3j, 4 + 4j]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_c(src_data)
        op = filter.fir_filter_ccc(decim, taps)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertComplexTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_scc_001(self):
        decim = 1
        taps = 20 * [0.5 + 1j, 0.5 + 1j]
        src_data = 40 * [1, 2, 3, 4]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_s(src_data)
        op = filter.fir_filter_scc(decim, taps)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertComplexTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_scc_002(self):
        decim = 4
        taps = 20 * [0.5 + 1j, 0.5 + 1j]
        src_data = 40 * [1, 2, 3, 4]
        expected_data = fir_filter(src_data, taps, decim)

        src = blocks.vector_source_s(src_data)
        op = filter.fir_filter_scc(decim, taps)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()
        self.assertComplexTuplesAlmostEqual(expected_data, result_data, 5)

    def test_fir_filter_fsf_001(self):
        decim = 1
        taps = 20 * [0.5, 0.5]
        src_data = 40 * [1, 2, 3, 4]
        expected_data = fir_filter(src_data, taps, decim)
        expected_data = [round(e) for e in expected_data]

        src = blocks.vector_source_f(src_data)
        op = filter.fir_filter_fsf(decim, taps)
        dst = blocks.vector_sink_s()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()

        # TODO: Remove fallback once GNU Radio's required VOLK_VERSION is >= 3.1.0
        try:
            self.assertEqual(expected_data, result_data)
        except AssertionError:
            expected_data_distorted = [int(e) for e in fir_filter(src_data, taps, decim)]
            self.assertEqual(expected_data_distorted, result_data)

    def test_fir_filter_fsf_002(self):
        decim = 4
        taps = 20 * [0.5, 0.5]
        src_data = 40 * [1, 2, 3, 4]
        expected_data = fir_filter(src_data, taps, decim)
        expected_data = [round(e) for e in expected_data]

        src = blocks.vector_source_f(src_data)
        op = filter.fir_filter_fsf(decim, taps)
        dst = blocks.vector_sink_s()
        self.tb.connect(src, op, dst)
        self.tb.run()
        result_data = dst.data()

        # TODO: Remove fallback once GNU Radio's required VOLK_VERSION is >= 3.1.0
        try:
            self.assertEqual(expected_data, result_data)
        except AssertionError:
            expected_data_distorted = [int(e) for e in fir_filter(src_data, taps, decim)]
            self.assertEqual(expected_data_distorted, result_data)

    def test_fir_filter_fff_taps_tag(self):
        # A "taps" tag replaces the taps starting at the tagged input item.
        decim = 1
        taps_old = [1.0]
        taps_new = [2.0]
        src_data = 20 * [1.0]
        tag = make_tag('taps', taps_new, 10, 'src')

        src = blocks.vector_source_f(src_data, tags=(tag,))
        op = filter.fir_filter_fff(decim, taps_old)
        dst = blocks.vector_sink_f()
        self.tb.connect(src, op, dst)
        self.tb.run()

        expected_data = 10 * [1.0] + 10 * [2.0]
        self.assertFloatTuplesAlmostEqual(expected_data, dst.data(), 5)

    def test_fir_filter_fff_taps_tag_decim(self):
        # With decimation, output items that start before the tag keep the
        # old taps; the new taps start at the next whole output item.
        decim = 2
        taps_old = [1.0]
        taps_new = [2.0]
        src_data = 20 * [1.0]
        tag = make_tag('taps', taps_new, 5, 'src')

        src = blocks.vector_source_f(src_data, tags=(tag,))
        op = filter.fir_filter_fff(decim, taps_old)
        dst = blocks.vector_sink_f()
        self.tb.connect(src, op, dst)
        self.tb.run()

        # Tag at input item 5 -> outputs at input 0, 2 and 4 (indices 0-2)
        # keep the old taps, the remaining outputs use the new taps.
        expected_data = 3 * [1.0] + 7 * [2.0]
        self.assertFloatTuplesAlmostEqual(expected_data, dst.data(), 5)

    def test_fir_filter_ccc_taps_tag(self):
        # Complex taps are carried by a c32vector.
        decim = 1
        taps_old = [1 + 0j]
        taps_new = [2 + 0j]
        src_data = 20 * [1 + 1j]
        tag = make_tag('taps', taps_new, 10, 'src')

        src = blocks.vector_source_c(src_data, tags=(tag,))
        op = filter.fir_filter_ccc(decim, taps_old)
        dst = blocks.vector_sink_c()
        self.tb.connect(src, op, dst)
        self.tb.run()

        expected_data = 10 * [1 + 1j] + 10 * [2 + 2j]
        self.assertComplexTuplesAlmostEqual(expected_data, dst.data(), 5)


if __name__ == '__main__':
    gr_unittest.run(test_filter)
