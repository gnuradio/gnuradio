"""
Copyright 2026 Sravya Mummana

SPDX-License-Identifier: GPL-3.0-or-later
"""

import sys
import unittest.mock

import pytest

# Same approach as test_qt_flowgraph.py: mock the runtime if not installed
if 'gnuradio' not in sys.modules:
    sys.modules['gnuradio'] = unittest.mock.MagicMock()

pytest.importorskip("PyQt6")

from PyQt6.QtGui import QColor  # noqa: E402
from grc.gui_qt.components.canvas.port import darken_color  # noqa: E402


def test_white_port_gets_visible_border():
    border = darken_color(QColor('#FFFFFF'))
    assert border.redF() == pytest.approx(0.7, abs=0.01)
    assert border.greenF() == pytest.approx(0.7, abs=0.01)
    assert border.blueF() == pytest.approx(0.7, abs=0.01)


def test_dark_channels_clamp_at_zero():
    border = darken_color(QColor('#101010'))
    assert border.redF() == 0
    assert border.greenF() == 0
    assert border.blueF() == 0


def test_alpha_is_preserved():
    color = QColor(200, 100, 50, 128)
    assert darken_color(color).alpha() == color.alpha()
