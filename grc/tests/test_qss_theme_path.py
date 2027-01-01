"""
Copyright 2026 Siddharth Singla

This file is part of GNU Radio

SPDX-License-Identifier: GPL-3.0-or-later
"""

import ast
from os import path

import pytest

from gnuradio import gr
from grc.core.platform import Platform


def _generate_with_theme(theme, out_dir):
    block_paths = [
        path.normpath(path.join(path.dirname(__file__), '../../grc/blocks')),
        path.normpath(path.join(path.dirname(__file__), '../../gr-blocks/grc')),
        path.normpath(path.join(path.dirname(__file__), '../../gr-analog/grc')),
        path.normpath(path.join(path.dirname(__file__), '../../gr-qtgui/grc')),
    ]
    platform = Platform(
        name='GNU Radio Companion Compiler',
        prefs=None,
        version='0.0.0',
        install_prefix=gr.prefix(),
    )
    platform.build_library(block_paths)

    grc_file = path.join(path.dirname(__file__), 'resources',
                         'test_python_qt_gui_workflow.grc')
    flow_graph = platform.make_flow_graph(grc_file)
    options = next(b for b in flow_graph.blocks if b.key == 'options')
    options.params['qt_qss_theme'].set_value(theme)
    flow_graph.rewrite()
    flow_graph.validate()
    assert flow_graph.is_valid(), flow_graph.get_error_messages()

    generator = platform.Generator(flow_graph, str(out_dir))
    generator.write()
    with open(generator.file_path, encoding='utf-8') as f:
        return f.read()


@pytest.mark.parametrize('theme', [
    'C:\\Program Files\\GNURadio\\share\\gnuradio\\themes\\dark.qss',
    '/usr/share/gnuradio/themes/dark.qss',
    'dark.qss',
])
def test_qss_theme_path_is_a_string_literal(theme, tmp_path):
    """The generated code must pass the theme path unchanged (#3140).

    Windows paths contain backslashes, e.g. the "\\t" in "...\\themes\\...".
    """
    code = _generate_with_theme(theme, tmp_path)
    calls = [
        node for node in ast.walk(ast.parse(code))
        if isinstance(node, ast.Call)
        and getattr(node.func, 'attr', None) == 'setStyleSheetFromFile'
    ]
    assert len(calls) == 1
    assert ast.literal_eval(calls[0].args[0]) == theme
