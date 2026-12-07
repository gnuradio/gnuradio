#!/usr/bin/env python
#
# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#

from gnuradio import blocks, gr, gr_unittest, trellis

# 2-input-symbol, 4-state FSM also used by qa_trellis.py.
FSM_ARGS = [2, 4, 4, [0, 2, 0, 2, 1, 3, 1, 3], [0, 3, 3, 0, 1, 2, 2, 1]]

# Two identical blocks of four symbols: the second block only differs from the
# first one if the encoder state is carried over from the previous block.
DATA = [0, 1, 1, 0, 0, 1, 1, 0]


class qa_encoder(gr_unittest.TestCase):

    def setUp(self):
        self.tb = gr.top_block()

    def tearDown(self):
        self.tb = None

    def encode(self, data, K):
        fsm = trellis.fsm(*FSM_ARGS)
        src = blocks.vector_source_b(data, False)
        enc = trellis.encoder_bb(fsm, 0, K)
        snk = blocks.vector_sink_b()
        self.tb.connect(src, enc, snk)
        self.tb.run()
        return snk.data()

    def test_001_blockwise_resets_state(self):
        """A positive blocklength must encode every block from the initial state."""
        expected = [0, 3, 2, 2, 0, 3, 2, 2]
        self.assertEqual(expected, self.encode(DATA, 4))

    def test_002_blockwise_short_blocks(self):
        """The block length controls where the state is reset."""
        expected = [0, 3, 3, 1, 0, 3, 3, 1]
        self.assertEqual(expected, self.encode(DATA, 2))

    def test_003_streaming_carries_state(self):
        """K == 0 keeps the state, so the output is not periodic in 4 symbols."""
        expected = [0, 3, 2, 2, 3, 3, 2, 2]
        self.assertEqual(expected, self.encode(DATA, 0))

    def test_004_blocklength_getter(self):
        fsm = trellis.fsm(*FSM_ARGS)
        self.assertEqual(4, trellis.encoder_bb(fsm, 0, 4).K())
        self.assertEqual(0, trellis.encoder_bb(fsm, 0).K())


if __name__ == '__main__':
    gr_unittest.run(qa_encoder)
