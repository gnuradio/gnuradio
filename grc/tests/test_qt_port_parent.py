"""
Copyright 2026 Sravya Mummana

SPDX-License-Identifier: GPL-3.0-or-later
"""
from types import SimpleNamespace

import pytest

pytest.importorskip("PyQt6")

from grc.gui_qt.components.canvas.port import GUIPort  # noqa: E402


def test_port_without_parent_skips_wire_update():
    port = SimpleNamespace(parentItem=lambda: None)
    GUIPort.update_connections(port)  # must return before using anything else
