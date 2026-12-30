# Copyright 2026 thecoderwithHat
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#

from os import path
from pathlib import Path

import pytest

from gnuradio import gr
from grc.core.platform import Platform

REPRO_MISSING_HIER_PATH = """\
options:
  parameters:
    generate_options: qt_gui
    id: repro_missing_hb_path
    output_language: python
    title: hier_block_src_path missing
  states:
    coordinate: [8, 8]
    rotation: 0
    state: enabled

blocks:
- name: unknown_block_0
  id: block_that_does_not_exist
  parameters: {}
  states:
    coordinate: [200, 120]
    rotation: 0
    state: enabled

connections: []

metadata:
  file_format: 1
"""

MISSING_DISPLAY_OPTIONS = """\
options:
  parameters:
    generate_options: qt_gui
    id: repro_missing_display_options
    output_language: python
    title: display options missing
    hier_block_src_path: '.:'
  states:
    coordinate: [8, 8]
    rotation: 0
    state: enabled

blocks: []
connections: []

metadata:
  file_format: 1
"""


@pytest.fixture(scope='module')
def platform() -> Platform:
    block_paths = [
        path.normpath(path.join(path.dirname(__file__), '../../grc/blocks')),
        path.normpath(path.join(path.dirname(__file__), '../../gr-blocks/grc')),
    ]
    platform = Platform(
        name='GNU Radio Companion Compiler',
        prefs=None,
        version='0.0.0',
        install_prefix=gr.prefix(),
    )
    platform.build_library(block_paths)
    return platform


def write_grc(tmp_path: Path, content: str, filename: str = 'test.grc') -> str:
    grc_file = tmp_path / filename
    grc_file.write_text(content, encoding='utf-8')
    return str(grc_file)


def test_missing_options_parameters_load_with_defaults(platform, tmp_path):
    grc_file = write_grc(tmp_path, REPRO_MISSING_HIER_PATH)

    fg = platform.make_flow_graph(grc_file)

    assert fg.get_option('hier_block_src_path') == '.:'
    assert fg.get_option('author') == ''
    assert fg.get_option('copyright') == ''
    assert fg.get_option('description') == ''
    assert fg.get_option('gen_linking') == 'dynamic'
    assert fg.get_option('catch_exceptions') == 'True'
    for param in fg.options_block.params.values():
        assert isinstance(param.value, str)


def test_issue_reproducer_loads_and_generates(platform, tmp_path):
    grc_file = write_grc(tmp_path, REPRO_MISSING_HIER_PATH)

    flow_graph, generator = platform.load_and_generate_flow_graph(
        grc_file, out_dir=str(tmp_path))

    assert flow_graph is not None
    assert generator is not None
    assert flow_graph.get_option('hier_block_src_path') == '.:'
    dummy_blocks = [b for b in flow_graph.blocks if b.is_dummy_block]
    assert len(dummy_blocks) == 1
    assert dummy_blocks[0].key == 'block_that_does_not_exist'


def test_missing_display_options_keep_string_defaults(platform, tmp_path):
    grc_file = write_grc(tmp_path, MISSING_DISPLAY_OPTIONS)

    fg = platform.make_flow_graph(grc_file)

    assert fg.get_option('author') == ''
    assert fg.get_option('copyright') == ''
    assert fg.get_option('description') == ''
    assert fg.get_option('hier_block_src_path') == '.:'
    for key in ('author', 'copyright', 'description'):
        assert isinstance(fg.options_block.params[key].value, str)


def test_missing_id_keeps_a_string_value(platform, tmp_path):
    content = MISSING_DISPLAY_OPTIONS.replace(
        '    id: repro_missing_display_options\n', '')
    grc_file = write_grc(tmp_path, content)

    fg = platform.make_flow_graph(grc_file)

    assert isinstance(fg.get_option('id'), str)
    assert fg.get_option('id')
    for param in fg.options_block.params.values():
        assert isinstance(param.value, str)


@pytest.mark.parametrize('paths', [
    None, '', ':', '::', [], ['', ''], ['', None],
])
def test_find_file_in_paths_handles_empty_paths(paths, tmp_path):
    assert Platform.find_file_in_paths('foo.grc', paths, str(tmp_path)) is None


def test_find_file_in_paths_finds_file(tmp_path):
    target = tmp_path / 'foo.grc'
    target.write_text('', encoding='utf-8')

    found = Platform.find_file_in_paths('foo.grc', '.:', str(tmp_path))

    assert found is not None
    assert path.samefile(found, target)
