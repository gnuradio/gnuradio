#!/usr/bin/env python
#
# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#

from gnuradio import gr, gr_unittest, blocks


class test_vector_slice(gr_unittest.TestCase):

    def setUp(self):
        self.tb = gr.top_block()

    def tearDown(self):
        self.tb = None

    def run_slice(self, src_data, itemsize, src_block, sink_block,
                  in_vlen, out_vlen, start):
        src = src_block(src_data, False, in_vlen)
        op = blocks.vector_slice(itemsize, in_vlen, out_vlen, start)
        dst = sink_block(out_vlen)
        self.tb.connect(src, op, dst)
        self.tb.run()
        return dst.data()

    def test_001_middle(self):
        src_data = list(range(16))
        expected = [2, 3, 4, 10, 11, 12]
        result = self.run_slice(src_data, gr.sizeof_float,
                                blocks.vector_source_f, blocks.vector_sink_f,
                                8, 3, 2)
        self.assertFloatTuplesAlmostEqual(expected, result)

    def test_002_start_and_end(self):
        src_data = list(range(8))
        first = self.run_slice(src_data, gr.sizeof_float,
                               blocks.vector_source_f, blocks.vector_sink_f,
                               4, 1, 0)
        self.assertFloatTuplesAlmostEqual([0, 4], first)
        self.tb = gr.top_block()
        last = self.run_slice(src_data, gr.sizeof_float,
                              blocks.vector_source_f, blocks.vector_sink_f,
                              4, 2, 2)
        self.assertFloatTuplesAlmostEqual([2, 3, 6, 7], last)

    def test_003_full_vector(self):
        src_data = list(range(6))
        result = self.run_slice(src_data, gr.sizeof_float,
                                blocks.vector_source_f, blocks.vector_sink_f,
                                3, 3, 0)
        self.assertFloatTuplesAlmostEqual(src_data, result)

    def test_004_complex(self):
        src_data = [complex(i, -i) for i in range(8)]
        expected = [complex(1, -1), complex(2, -2),
                    complex(5, -5), complex(6, -6)]
        result = self.run_slice(src_data, gr.sizeof_gr_complex,
                                blocks.vector_source_c, blocks.vector_sink_c,
                                4, 2, 1)
        self.assertComplexTuplesAlmostEqual(expected, result)

    def test_005_byte(self):
        src_data = list(range(12))
        expected = [1, 7]
        result = self.run_slice(src_data, gr.sizeof_char,
                                blocks.vector_source_b, blocks.vector_sink_b,
                                6, 1, 1)
        self.assertEqual(expected, list(result))

    def test_006_invalid_args(self):
        with self.assertRaises(ValueError):
            blocks.vector_slice(gr.sizeof_float, 4, 0, 0)
        with self.assertRaises(ValueError):
            blocks.vector_slice(gr.sizeof_float, 4, 5, 0)
        with self.assertRaises(ValueError):
            blocks.vector_slice(gr.sizeof_float, 4, 2, 3)


if __name__ == '__main__':
    gr_unittest.run(test_vector_slice)
