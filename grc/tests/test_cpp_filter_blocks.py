# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""C++ generation of the gr-filter sample-delay blocks must use the sptr API."""

from os import path

from gnuradio import gr
from grc.core.platform import Platform

ROOT = path.normpath(path.join(path.dirname(__file__), '..', '..'))
RESOURCES = path.join(path.dirname(__file__), 'resources')


def test_cpp_filter_sample_delay(tmp_path):
    platform = Platform(
        name='GNU Radio Companion Compiler',
        prefs=None,
        version='0.0.0',
        install_prefix=gr.prefix(),
    )
    # Read the block definitions from the source tree, not from an installed copy.
    platform.build_library([
        path.join(ROOT, 'grc', 'blocks'),
        path.join(ROOT, 'gr-blocks', 'grc'),
        path.join(ROOT, 'gr-filter', 'grc'),
    ])

    flow_graph = platform.make_flow_graph(
        path.join(RESOURCES, 'filter_blocks_cpp.grc'))
    flow_graph.rewrite()
    flow_graph.validate()
    assert flow_graph.is_valid(), flow_graph.get_error_messages()

    platform.Generator(flow_graph, str(tmp_path)).write()

    generated = list(tmp_path.rglob('*.cpp'))
    assert generated, 'no C++ source was generated'
    cpp = '\n'.join(f.read_text() for f in generated)

    # ${id} is a ::sptr, so the block's members are reached with -> and not with .
    assert '->declare_sample_delay(' in cpp
    assert '.declare_sample_delay(' not in cpp
    assert '->set_channel_map(' in cpp
    assert '.set_channel_map(' not in cpp
