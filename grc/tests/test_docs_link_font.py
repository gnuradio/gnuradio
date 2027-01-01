# Copyright 2026 GNU Radio Contributors
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-2.0-or-later
#
"""
Ensure the GTK GRC Documentation tab link applies a cross-platform symbol
font fallback list and never renders unknown glyph boxes when a symbol font
is unavailable.
"""

import sys

import pytest

if not sys.platform.startswith("linux"):
    pytest.skip("GTK GRC tests are only verified on Linux/X11",
                allow_module_level=True)

gi = pytest.importorskip("gi")
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk  # noqa: E402

if not Gtk.init_check()[0]:
    pytest.skip("GTK GRC tests need a display (try xvfb-run)",
                allow_module_level=True)


def test_docs_link_css_fallback_and_glyphs():
    from grc.gui.PropsDialog import DOCS_LINK_CSS

    css_text = DOCS_LINK_CSS.decode('utf-8')
    assert css_text.strip().startswith('.grc-docs-link')
    for family in (
        'sans-serif',
        'Noto Sans Symbols 2',
        'Segoe UI Symbol',
        'Apple Symbols',
        'Symbola',
        'Noto Color Emoji',
    ):
        assert family in css_text

    provider = Gtk.CssProvider()
    provider.load_from_data(DOCS_LINK_CSS)

    label = Gtk.Label(use_markup=True)
    ctx = label.get_style_context()
    ctx.add_class('grc-docs-link')
    ctx.add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    window = Gtk.Window()
    window.add(label)
    window.show_all()
    try:
        icons = [
            s for s in ("🗗", "🌐")
            if label.create_pango_layout(s).get_unknown_glyphs_count() == 0
        ]
        prefix = (" ".join(icons) + " ") if icons else ""
        label.set_markup(
            f'<a href="https://wiki.gnuradio.org">{prefix}Visit Documentation Page</a>'
        )
        text = label.get_text()
        assert text.endswith('Visit Documentation Page')
        assert not text.startswith(' ')
        assert '  ' not in text
        assert label.create_pango_layout(text).get_unknown_glyphs_count() == 0
    finally:
        window.destroy()
