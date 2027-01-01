#!/usr/bin/env python
#
# Copyright 2006,2007,2010 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#


import gc
import time
import weakref

from gnuradio import blocks, gr, gr_unittest
import pmt


class block_with_message_output(gr.basic_block):

    def __init__(self):
        gr.basic_block.__init__(self,
                                "block_with_message_output",
                                in_sig=None,
                                out_sig=None)
        self.message_port_register_out(pmt.intern("test"))


class block_with_message_input(gr.basic_block):

    def __init__(self):
        gr.basic_block.__init__(self,
                                "block_with_message_input",
                                in_sig=None,
                                out_sig=None)
        self.message_port_register_in(pmt.intern("test"))


class hier_block_with_message_output(gr.hier_block2):

    def __init__(self):
        gr.hier_block2.__init__(self,
                                "hier_block_with_message_output",
                                gr.io_signature(0, 0, 0),  # Input signature
                                gr.io_signature(0, 0, 0))  # Output signature
        self.message_port_register_hier_out("test")
        self.block = block_with_message_output()
        self.msg_connect(self.block, "test", self, "test")


class hier_block_with_message_input(gr.hier_block2):

    def __init__(self):
        gr.hier_block2.__init__(self,
                                "hier_block_with_message_output",
                                gr.io_signature(0, 0, 0),  # Input signature
                                gr.io_signature(0, 0, 0))  # Output signature
        self.message_port_register_hier_in("test")
        self.block = block_with_message_input()
        self.msg_connect(self, "test", self.block, "test")


class hier_block_with_message_inout(gr.hier_block2):

    def __init__(self):
        gr.hier_block2.__init__(self,
                                "hier_block_with_message_inout",
                                gr.io_signature(0, 0, 0),  # Input signature
                                gr.io_signature(0, 0, 0))  # Output signature
        self.message_port_register_hier_in("test")
        self.message_port_register_hier_out("test")
        self.input = block_with_message_input()
        self.msg_connect(self, "test", self.input, "test")
        self.output = block_with_message_output()
        self.msg_connect(self.output, "test", weakref.proxy(self), "test")


class test_hier_block2_message_connections(gr_unittest.TestCase):

    def setUp(self):
        self.tb = gr.top_block()

    def tearDown(self):
        self.tb = None

    def run_top_block(self):
        self.tb.start()
        self.tb.stop()
        self.tb.wait()

    def assert_has_subscription(self, sender, send_port, receiver,
                                receive_port):
        """assert that the given sender block has a subscription for the given
        receiver block on the appropriate send and receive ports

        :param sender: a block sptr to the message sender
        :param string send_port: the port messages are being sent on
        :param receiver: a block sptr to the message receiver
        :param string receive_port: the port messages are being received on
        """
        subs = sender.message_subscribers(pmt.intern(send_port))
        self.assertTrue(pmt.list_has(subs, pmt.cons(
            pmt.intern(receiver.to_basic_block().alias()),
            pmt.intern(receive_port))))

    def assert_has_num_subscriptions(self, block, port, number):
        """assert that the given block has the given number of subscriptions
        on the given port

        :param block: a block sptr
        :param string port: the port name
        :param number: the number of subscriptions expected
        """
        subs = block.message_subscribers(pmt.intern(port))
        self.assertEqual(pmt.length(subs), number)

    def test_hier_out_to_normal_in(self):
        message_debug = blocks.message_debug()
        hier = hier_block_with_message_output()

        self.tb.msg_connect(hier, "test", message_debug, "print")
        self.run_top_block()
        self.assert_has_num_subscriptions(hier.block, "test", 1)
        self.assert_has_num_subscriptions(hier, "test", 0)
        self.assert_has_subscription(
            hier.block, "test", message_debug, "print")
        self.tb.msg_disconnect(hier, "test", message_debug, "print")
        self.assert_has_num_subscriptions(hier.block, "test", 0)

    def test_normal_out_to_hier_in(self):
        b = block_with_message_output()
        hier = hier_block_with_message_input()

        self.tb.msg_connect(b, "test", hier, "test")
        self.run_top_block()
        self.assert_has_num_subscriptions(b, "test", 1)
        self.assert_has_subscription(b, "test", hier.block, "test")
        self.tb.msg_disconnect(b, "test", hier, "test")
        self.assert_has_num_subscriptions(b, "test", 0)

    def test_hier_out_to_hier_in(self):
        hier_out = hier_block_with_message_output()
        hier_in = hier_block_with_message_input()

        self.tb.msg_connect(hier_out, "test", hier_in, "test")
        self.run_top_block()
        self.assert_has_num_subscriptions(hier_out, "test", 0)
        self.assert_has_num_subscriptions(hier_out.block, "test", 1)
        self.assert_has_subscription(
            hier_out.block, "test", hier_in.block, "test")
        self.tb.msg_disconnect(hier_out, "test", hier_in, "test")
        self.assert_has_num_subscriptions(hier_out.block, "test", 0)

    def test_normal_in_to_hier_to_normal_out(self):
        hier = hier_block_with_message_inout()
        input = block_with_message_output()
        output = block_with_message_input()

        self.tb.msg_connect(input, "test", hier, "test")
        self.tb.msg_connect(hier, "test", output, "test")
        self.run_top_block()
        self.assert_has_num_subscriptions(input, "test", 1)
        self.assert_has_subscription(input, "test", hier.input, "test")
        self.assert_has_num_subscriptions(hier, "test", 0)
        self.assert_has_num_subscriptions(hier.output, "test", 1)
        self.assert_has_subscription(hier.output, "test", output, "test")
        self.tb.msg_disconnect(input, "test", hier, "test")
        self.tb.msg_disconnect(hier, "test", output, "test")
        self.assert_has_num_subscriptions(input, "test", 0)
        self.assert_has_num_subscriptions(hier.output, "test", 0)

    def test_multiple_connections(self):
        hier = hier_block_with_message_output()
        x = block_with_message_input()
        y = block_with_message_input()

        self.tb.msg_connect(hier, "test", x, "test")
        self.tb.msg_connect(hier, "test", y, "test")
        self.run_top_block()
        self.assert_has_num_subscriptions(hier, "test", 0)
        self.assert_has_num_subscriptions(hier.block, "test", 2)
        self.assert_has_subscription(hier.block, "test", x, "test")
        self.assert_has_subscription(hier.block, "test", y, "test")
        self.tb.msg_disconnect(hier, "test", y, "test")
        self.assert_has_num_subscriptions(hier, "test", 0)
        self.assert_has_num_subscriptions(hier.block, "test", 1)
        self.assert_has_subscription(hier.block, "test", x, "test")
        self.run_top_block()
        self.tb.msg_disconnect(hier, "test", x, "test")
        self.assert_has_num_subscriptions(hier.block, "test", 0)

    def _assert_no_block_leak(self, factory, connect_out=False, connect_in=False, run=True):
        gc.collect()
        before = gr.basic_block_ncurrently_allocated()
        for _ in range(3):
            tb = gr.top_block()
            hier = factory()
            tb.connect(hier)
            sink = None
            src = None
            if connect_out:
                sink = block_with_message_input()
                tb.msg_connect(hier, "test", sink, "test")
            if connect_in:
                src = block_with_message_output()
                tb.msg_connect(src, "test", hier, "test")
            if run:
                tb.start()
                tb.stop()
                tb.wait()
            del src
            del sink
            del hier
            del tb
            gc.collect()
        after = gr.basic_block_ncurrently_allocated()
        self.assertEqual(after, before)

    def test_no_leak_on_hier_msg_ports(self):
        class hier_with_stream_and_msg_out(hier_block_with_message_output):
            def __init__(self):
                super().__init__()
                self.src = blocks.null_source(gr.sizeof_float)
                self.head = blocks.head(gr.sizeof_float, 16)
                self.snk = blocks.null_sink(gr.sizeof_float)
                self.connect(self.src, self.head, self.snk)

        class hier_passthrough(gr.hier_block2):
            def __init__(self):
                super().__init__(
                    "hier_passthrough",
                    gr.io_signature(0, 0, 0),
                    gr.io_signature(0, 0, 0))
                self.message_port_register_hier_in("test")
                self.message_port_register_hier_out("test")
                self.msg_connect(self, "test", self, "test")

        class outer_hier(gr.hier_block2):
            def __init__(self):
                super().__init__(
                    "outer_hier",
                    gr.io_signature(0, 0, 0),
                    gr.io_signature(0, 0, 0))
                self.message_port_register_hier_out("test")
                self.inner = hier_with_stream_and_msg_out()
                self.msg_connect(self.inner, "test", self, "test")

        self._assert_no_block_leak(hier_block_with_message_output, run=False)
        self._assert_no_block_leak(hier_with_stream_and_msg_out, connect_out=True)
        self._assert_no_block_leak(hier_block_with_message_input, connect_in=True)
        self._assert_no_block_leak(hier_block_with_message_inout)
        self._assert_no_block_leak(hier_passthrough)
        self._assert_no_block_leak(outer_hier, connect_out=True)

    def test_hier_boundary_msg_validation_and_disconnect_all(self):
        hier = hier_block_with_message_output()
        extra = block_with_message_output()

        with self.assertRaises(ValueError):
            hier.msg_connect(extra, "missing", hier, "test")
        with self.assertRaises(ValueError):
            hier.msg_connect(extra, "test", hier, "missing")
        with self.assertRaises(RuntimeError):
            hier.msg_connect(hier.block, "test", hier, "test")
        with self.assertRaises(RuntimeError):
            hier.msg_disconnect(extra, "test", hier, "test")

        hier.disconnect_all()
        hier.msg_connect(hier.block, "test", hier, "test")
        sink = block_with_message_input()
        self.tb.msg_connect(hier, "test", sink, "test")
        self.run_top_block()
        self.assert_has_num_subscriptions(hier.block, "test", 1)
        self.tb.msg_disconnect(hier, "test", sink, "test")
        self.assert_has_num_subscriptions(hier.block, "test", 0)

    def test_hier_boundary_msg_delivery(self):
        class hier_strobe_out(gr.hier_block2):
            def __init__(self):
                super().__init__(
                    "hier_strobe_out",
                    gr.io_signature(0, 0, 0),
                    gr.io_signature(0, 0, 0))
                self.message_port_register_hier_out("test")
                self.strobe = blocks.message_strobe(pmt.intern("ok"), 10)
                self.msg_connect(self.strobe, "strobe", self, "test")

        class hier_debug_in(gr.hier_block2):
            def __init__(self):
                super().__init__(
                    "hier_debug_in",
                    gr.io_signature(0, 0, 0),
                    gr.io_signature(0, 0, 0))
                self.message_port_register_hier_in("test")
                self.dbg = blocks.message_debug(False)
                self.msg_connect(self, "test", self.dbg, "store")

        hier_out = hier_strobe_out()
        hier_in = hier_debug_in()
        self.tb.msg_connect(hier_out, "test", hier_in, "test")
        self.tb.start()
        deadline = time.monotonic() + 2.0
        while hier_in.dbg.num_messages() == 0 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.tb.stop()
        self.tb.wait()
        self.assertGreater(hier_in.dbg.num_messages(), 0)
        self.assertEqual(hier_in.dbg.get_message(0), pmt.intern("ok"))
        self.tb.msg_disconnect(hier_out, "test", hier_in, "test")
        self.assert_has_num_subscriptions(hier_out.strobe, "strobe", 0)


if __name__ == '__main__':
    gr_unittest.run(test_hier_block2_message_connections)
