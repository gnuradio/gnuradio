#!/usr/bin/env python
#
# Copyright 2013,2017 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#


from gnuradio import gr, gr_unittest, blocks

import math
import random


def make_random_complex_tuple(L, scale=1):
    result = []
    for x in range(L):
        result.append(scale * complex(2 * random.random() - 1,
                                      2 * random.random() - 1))
    return tuple(result)


def make_random_float_tuple(L, scale=1):
    result = []
    for x in range(L):
        result.append(scale * (2 * random.random() - 1))
    return tuple(result)


def reference_vector_moving_average(data, length, scale, vlen):
    """Reference implementation of the per-vector-element scaled moving sum."""
    result = []
    for i in range(len(data) // vlen):
        for j in range(vlen):
            acc = 0
            for k in range(length):
                if i >= k:
                    acc += data[(i - k) * vlen + j]
            result.append(acc * scale)
    return result


class test_moving_average(gr_unittest.TestCase):
    def assertListAlmostEqual(self, list1, list2, tol):
        self.assertEqual(len(list1), len(list2))
        for a, b in zip(list1, list2):
            self.assertAlmostEqual(a, b, tol)

    def setUp(self):
        random.seed(0)
        self.tb = gr.top_block()

    def tearDown(self):
        self.tb = None

    # These tests will always pass and are therefore useless. 100 random numbers [-1,1) are
    # getting summed up and scaled with 0.001. Then, an assertion verifies a result near 0,
    # which is the case even if the block is malfunctioning.

    def test_01(self):
        tb = self.tb

        N = 10000
        data = make_random_float_tuple(N, 1)
        expected_result = N * [0, ]

        src = blocks.vector_source_f(data, False)
        op = blocks.moving_average_ff(100, 0.001)
        dst = blocks.vector_sink_f()

        tb.connect(src, op)
        tb.connect(op, dst)
        tb.run()

        dst_data = dst.data()

        # make sure result is close to zero
        self.assertFloatTuplesAlmostEqual(expected_result, dst_data, 1)

    def test_02(self):
        tb = self.tb

        N = 10000
        data = make_random_complex_tuple(N, 1)
        expected_result = N * [0, ]

        src = blocks.vector_source_c(data, False)
        op = blocks.moving_average_cc(100, 0.001)
        dst = blocks.vector_sink_c()

        tb.connect(src, op)
        tb.connect(op, dst)
        tb.run()

        dst_data = dst.data()

        # make sure result is close to zero
        self.assertComplexTuplesAlmostEqual(expected_result, dst_data, 1)

    def test_vector_length_one_exact(self):
        vlen = 2
        data = [2.0, -4.0, 6.0, 8.0, -2.0, 10.0]
        src = blocks.vector_source_f(data, False, vlen)
        op = blocks.moving_average_ff(1, 0.5, vlen=vlen)
        dst = blocks.vector_sink_f(vlen=vlen)
        tb = gr.top_block()
        tb.connect(src, op, dst)
        tb.run()
        self.assertFloatTuplesAlmostEqual(list(dst.data()),
                                          [1.0, -2.0, 3.0, 4.0, -1.0, 5.0])

    def test_vector_moving_average_lengths(self):
        # length=1 regressed for vlen > 1: the vector path preloaded the
        # first input vector into the accumulator, so the first output was
        # doubled and every later output contained an extra copy of it.
        # Scalar length=1 and vector lengths 2 and 5 are controls.
        base = [2, -4, 6, 8, -2, 10, 4, 0, -8, 2, -6, 12]
        float_data = [float(x) for x in base]
        complex_data = [complex(x, -x) for x in base]
        cases = (
            (blocks.vector_source_f, blocks.moving_average_ff,
             blocks.vector_sink_f, float_data, 0.5, 'float'),
            (blocks.vector_source_c, blocks.moving_average_cc,
             blocks.vector_sink_c, complex_data, complex(0.5, 0.25), 'complex'),
            (blocks.vector_source_s, blocks.moving_average_ss,
             blocks.vector_sink_s, base, 2, 'short'),
            (blocks.vector_source_i, blocks.moving_average_ii,
             blocks.vector_sink_i, base, 2, 'int'),
        )
        for src_cls, op_cls, dst_cls, data, scale, kind in cases:
            for vlen in (1, 2, 3):
                for length in (1, 2, 5):
                    with self.subTest(kind=kind, vlen=vlen, length=length):
                        src = src_cls(data, False, vlen)
                        op = op_cls(length, scale, vlen=vlen)
                        dst = dst_cls(vlen=vlen)
                        tb = gr.top_block()
                        tb.connect(src, op, dst)
                        tb.run()
                        expected = reference_vector_moving_average(data, length, scale, vlen)
                        actual = list(dst.data())
                        if kind == 'float':
                            self.assertFloatTuplesAlmostEqual(expected, actual)
                        elif kind == 'complex':
                            self.assertComplexTuplesAlmostEqual(expected, actual)
                        else:
                            self.assertEqual(expected, actual)

    def test_vector_length_one_many_outputs(self):
        # More output vectors than max_iter forces multiple work() calls,
        # verifying no state leaks between them.
        vlen = 2
        nvec = 5000
        data = [float((7 * i) % 17 - 8) for i in range(nvec * vlen)]
        src = blocks.vector_source_f(data, False, vlen)
        op = blocks.moving_average_ff(1, 0.5, vlen=vlen)
        dst = blocks.vector_sink_f(vlen=vlen)
        tb = gr.top_block()
        tb.connect(src, op, dst)
        tb.run()
        expected = reference_vector_moving_average(data, 1, 0.5, vlen)
        self.assertFloatTuplesAlmostEqual(expected, list(dst.data()), 5)

    # This tests implement own moving average to verify correct behaviour of
    # the block

    def test_vector_int(self):
        tb = self.tb

        vlen = 5
        N = 10 * vlen
        data = make_random_float_tuple(N, 2**10)
        data = [int(d * 1000) for d in data]
        src = blocks.vector_source_i(data, False)
        one_to_many = blocks.stream_to_streams(gr.sizeof_int, vlen)
        one_to_vector = blocks.stream_to_vector(gr.sizeof_int, vlen)
        many_to_vector = blocks.streams_to_vector(gr.sizeof_int, vlen)
        isolated = [blocks.moving_average_ii(100, 1) for i in range(vlen)]
        dut = blocks.moving_average_ii(100, 1, vlen=vlen)
        dut_dst = blocks.vector_sink_i(vlen=vlen)
        ref_dst = blocks.vector_sink_i(vlen=vlen)

        tb.connect(src, one_to_many)
        tb.connect(src, one_to_vector, dut, dut_dst)
        tb.connect(many_to_vector, ref_dst)
        for idx, single in enumerate(isolated):
            tb.connect((one_to_many, idx), single, (many_to_vector, idx))

        tb.run()

        dut_data = dut_dst.data()
        ref_data = ref_dst.data()

        # make sure result is close to zero
        self.assertEqual(dut_data, ref_data)

    def test_vector_complex(self):
        tb = self.tb

        vlen = 5
        N = 10 * vlen
        data = make_random_complex_tuple(N, 2**10)
        src = blocks.vector_source_c(data, False)
        one_to_many = blocks.stream_to_streams(gr.sizeof_gr_complex, vlen)
        one_to_vector = blocks.stream_to_vector(gr.sizeof_gr_complex, vlen)
        many_to_vector = blocks.streams_to_vector(gr.sizeof_gr_complex, vlen)
        isolated = [blocks.moving_average_cc(100, 1) for i in range(vlen)]
        dut = blocks.moving_average_cc(100, 1, vlen=vlen)
        dut_dst = blocks.vector_sink_c(vlen=vlen)
        ref_dst = blocks.vector_sink_c(vlen=vlen)

        tb.connect(src, one_to_many)
        tb.connect(src, one_to_vector, dut, dut_dst)
        tb.connect(many_to_vector, ref_dst)
        for idx, single in enumerate(isolated):
            tb.connect((one_to_many, idx), single, (many_to_vector, idx))

        tb.run()

        dut_data = dut_dst.data()
        ref_data = ref_dst.data()

        # make sure result is close to zero
        self.assertListAlmostEqual(dut_data, ref_data, tol=3)

    def test_complex_scalar(self):
        tb = self.tb

        N = 10000  # number of samples
        history = 100  # num of samples to average
        data = make_random_complex_tuple(N, 1)  # generate random data

        #  pythonic MA filter
        data_padded = (history - 1) * \
            [complex(0.0, 0.0)] + list(data)  # history
        expected_result = []
        moving_sum = sum(data_padded[:history - 1])
        for i in range(N):
            moving_sum += data_padded[i + history - 1]
            expected_result.append(moving_sum)
            moving_sum -= data_padded[i]

        src = blocks.vector_source_c(data, False)
        op = blocks.moving_average_cc(history, 1)
        dst = blocks.vector_sink_c()

        tb.connect(src, op)
        tb.connect(op, dst)
        tb.run()

        dst_data = dst.data()

        # make sure result is close to zero
        self.assertListAlmostEqual(expected_result, dst_data, 4)


if __name__ == '__main__':
    gr_unittest.run(test_moving_average)
