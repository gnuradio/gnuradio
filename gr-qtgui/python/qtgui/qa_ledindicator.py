#!/usr/bin/env python
#
# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#

import pmt
from PyQt6.QtWidgets import QApplication

from gnuradio import gr_unittest, qtgui


class test_ledindicator(gr_unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.led = qtgui.GrLEDIndicator()

    def tearDown(self):
        self.led = None

    def state(self):
        return self.led.numberControl.curState

    def test_001_plain_bool(self):
        self.led.msgHandler(pmt.to_pmt(True))
        self.assertTrue(self.state())
        self.led.msgHandler(pmt.to_pmt(False))
        self.assertFalse(self.state())

    def test_002_plain_int(self):
        self.led.msgHandler(pmt.to_pmt(1))
        self.assertTrue(self.state())
        self.led.msgHandler(pmt.to_pmt(0))
        self.assertFalse(self.state())

    def test_003_pair(self):
        self.led.msgHandler(pmt.cons(pmt.intern("led"), pmt.PMT_T))
        self.assertTrue(self.state())
        self.led.msgHandler(pmt.cons(pmt.intern("led"), pmt.PMT_F))
        self.assertFalse(self.state())


if __name__ == '__main__':
    gr_unittest.run(test_ledindicator)
