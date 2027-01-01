#!/usr/bin/env python
#
# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#


from gnuradio import blocks, gr, gr_unittest, trellis

# 2 input symbols, 4 states, 4 output symbols
NS = [0, 2, 0, 2, 1, 3, 1, 3]
OS = [0, 3, 3, 0, 1, 2, 2, 1]


def encode(data, blocklength=0):
    """ Reference encoder; whole blocks only if blocklength is positive. """
    if blocklength > 0:
        data = data[:len(data) // blocklength * blocklength]
    state = 0
    out = []
    for i, symbol in enumerate(data):
        if blocklength > 0 and i % blocklength == 0:
            state = 0
        out.append(OS[state * 2 + symbol])
        state = NS[state * 2 + symbol]
    return out


class test_encoder(gr_unittest.TestCase):

    def setUp(self):
        self.tb = gr.top_block()
        self.fsm = trellis.fsm(2, 4, 4, NS, OS)
        self.data = [0, 1, 1, 0, 1, 1, 1] * 100

    def tearDown(self):
        self.tb = None

    def run_encoder(self, enc, data):
        src = blocks.vector_source_b(data)
        dst = blocks.vector_sink_b()
        self.tb.connect(src, enc, dst)
        self.tb.run()
        return dst.data()

    def test_001_streaming(self):
        enc = trellis.encoder_bb(self.fsm, 0)
        self.assertEqual(encode(self.data), self.run_encoder(enc, self.data))

    def test_002_blockwise(self):
        enc = trellis.encoder_bb(self.fsm, 0, 5)
        self.assertNotEqual(encode(self.data), encode(self.data, 5))
        self.assertEqual(encode(self.data, 5), self.run_encoder(enc, self.data))

    def test_003_blockwise_incomplete_last_block(self):
        """ The flowgraph has to finish even if the last block is incomplete. """
        enc = trellis.encoder_bb(self.fsm, 0, 8)
        self.assertNotEqual(0, len(self.data) % 8)
        self.assertEqual(encode(self.data, 8), self.run_encoder(enc, self.data))

    def test_004_set_K(self):
        """ set_K() switches between streaming and blockwise operation. """
        enc = trellis.encoder_bb(self.fsm, 0)
        enc.set_K(5)
        self.assertEqual(encode(self.data, 5), self.run_encoder(enc, self.data))

        self.tb = gr.top_block()
        enc = trellis.encoder_bb(self.fsm, 0, 5)
        enc.set_K(0)
        self.assertEqual(encode(self.data), self.run_encoder(enc, self.data))


if __name__ == '__main__':
    gr_unittest.run(test_encoder)
