# Copyright 2026 GNU Radio contributors
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
The GTK GRC block tree panel must reappear even if the saved divider position
leaves no room for it.
"""

import os
import subprocess
import sys
import time

import pytest


def settle(ms=150):
    from gi.repository import Gtk
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.005)


def run_gui(prefs, action_name):
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('PangoCairo', '1.0')
    from gi.repository import Gtk, Gio
    from gnuradio import gr
    from grc.gui.Config import Config

    Config.gui_prefs_file = prefs
    from grc.gui.Platform import Platform
    from grc.gui.Application import Application
    from grc.gui import Actions

    platform = Platform(
        version=gr.version(),
        version_parts=(gr.major_version(), gr.api_version(),
                       gr.minor_version()),
        prefs=gr.prefs(),
        install_prefix=gr.prefix(),
    )
    platform.build_library([os.path.normpath(os.path.join(
        os.path.dirname(__file__), '..', 'blocks'))])
    app = Application([], platform)
    Gio.Application.set_default(app)
    app.register(None)
    app.activate()
    win = app.main_window
    settle()

    def assert_panel_shown():
        settle()
        assert win.btwin.get_mapped(), "Block tree panel is not displayed"
        x, _ = win.btwin.translate_coordinates(win.main, 0, 0)
        width = win.btwin.get_allocated_width()
        assert width >= 100
        assert x >= 0 and x + width <= win.main.get_allocated_width()

    def hide_panel():
        if Actions.TOGGLE_BLOCKS_WINDOW.get_active():
            Actions.TOGGLE_BLOCKS_WINDOW()
        win.update_panel_visibility(win.BLOCKS, False)
        settle()
        assert not win.btwin.get_mapped()
        # Hiding the panel still gives the whole width to the flowgraph.
        assert win.left.get_allocated_width() == win.main.get_allocated_width()

    action = getattr(Actions, action_name)
    action()
    assert_panel_shown()

    # A normal divider position is preserved when hiding and showing the panel.
    hide_panel()
    win.main.set_position(500)
    settle()
    action()
    assert_panel_shown()
    assert win.main.get_position() == 500

    # Dragging the divider to the right edge must not collapse the panel.
    win.main.set_position(win.main.get_allocated_width())
    assert_panel_shown()
    win.destroy()


@pytest.mark.parametrize('action_name', ['TOGGLE_BLOCKS_WINDOW', 'FIND_BLOCKS'])
def test_block_tree_panel_reappears(tmp_path, action_name):
    if not sys.platform.startswith("linux"):
        pytest.skip("GTK GRC tests are only verified on Linux/X11")
    gi = pytest.importorskip("gi")
    try:
        gi.require_version('Gtk', '3.0')
        gi.require_version('PangoCairo', '1.0')
    except ValueError:
        pytest.skip("GTK 3 is not available")
    from gi.repository import Gtk
    if not Gtk.init_check()[0]:
        pytest.skip("GTK GRC tests need a display (try xvfb-run)")

    prefs = tmp_path / 'grc.conf'
    prefs.write_text(
        "[main]\n"
        "main_window_width = 800\n"
        "main_window_height = 600\n"
        "blocks_window_position = 1930\n"
        "blocks_window_visible = False\n")
    # A separate process avoids registering a second Gtk.Application in the
    # same process as the other GTK tests.
    env = dict(os.environ)
    root = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', '..'))
    env['PYTHONPATH'] = os.pathsep.join(
        p for p in (root, env.get('PYTHONPATH')) if p)
    result = subprocess.run(
        [sys.executable, '-B', os.path.abspath(__file__), str(prefs), action_name],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        universal_newlines=True, timeout=60)
    assert result.returncode == 0, result.stdout


if __name__ == '__main__':
    import traceback
    code = 0
    try:
        run_gui(sys.argv[1], sys.argv[2])
    except BaseException:
        traceback.print_exc()
        code = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
