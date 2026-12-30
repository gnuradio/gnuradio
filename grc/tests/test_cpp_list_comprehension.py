# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""C++ generation of variables defined by a list comprehension (#4955)"""

from os import path

import pytest

from gnuradio import gr
from grc.core import Messages
from grc.core.platform import Platform


@pytest.fixture(scope='module')
def platform():
    platform = Platform(
        name='GNU Radio Companion Compiler',
        prefs=None,
        version='0.0.0',
        install_prefix=gr.prefix())
    platform.build_library(
        [path.normpath(path.join(path.dirname(__file__), folder))
         for folder in ('../blocks', '../../gr-blocks/grc')])
    return platform


def generate(platform, out_dir, variables):
    flow_graph = platform.make_flow_graph()
    options = flow_graph.options_block
    options.params['id'].set_value('top')
    options.params['output_language'].set_value('cpp')
    options.params['generate_options'].set_value('no_gui')
    for name, value in variables:
        block = flow_graph.new_block('variable')
        block.params['id'].set_value(name)
        block.params['value'].set_value(value)
    flow_graph.rewrite()
    flow_graph.validate()
    assert flow_graph.is_valid(), flow_graph.get_error_messages()
    platform.Generator(flow_graph, str(out_dir)).write()
    return ''.join(f.read_text() for f in sorted(out_dir.rglob('*pp')))


def test_list_comprehension(platform, tmp_path):
    code = generate(platform, tmp_path,
                    [('taps', '[float(x) for x in range(4)]')])
    assert 'std::vector<double> taps = {0.0, 1.0, 2.0, 3.0};' in code


def test_list_comprehension_using_variable(platform, tmp_path):
    code = generate(platform, tmp_path, [
        ('vl', '4'), ('taps', '[float(x) for x in range(vl)]')])
    assert 'std::vector<double> taps = {0.0, 1.0, 2.0, 3.0};' in code
    # Python syntax must not end up in the C++ callbacks
    assert 'for x in' not in code


def test_variable_reference_keeps_callback(platform, tmp_path):
    code = generate(platform, tmp_path, [
        ('taps', '[float(x) for x in range(4)]'), ('taps_copy', 'taps')])
    assert 'this->set_taps_copy(this->taps);' in code


@pytest.mark.parametrize('value, warns', [
    ('[float(x) for x in range(4)]', False),
    ('[float(x) for x in range(vl)]', True),
])
def test_warns_only_if_list_cannot_be_recomputed(
        platform, tmp_path, monkeypatch, value, warns):
    warnings = []
    monkeypatch.setattr(Messages, 'send_warning', warnings.append)
    generate(platform, tmp_path, [('vl', '4'), ('taps', value)])
    assert any('not recomputed' in text for text in warnings) == warns


def test_vector_source_converts_variable(platform, tmp_path):
    flow_graph = platform.make_flow_graph()
    options = flow_graph.options_block
    options.params['id'].set_value('top')
    options.params['output_language'].set_value('cpp')
    options.params['generate_options'].set_value('no_gui')

    def add(key, name, **params):
        block = flow_graph.new_block(key)
        block.params['id'].set_value(name)
        for param, value in params.items():
            block.params[param].set_value(value)
        return block

    add('variable', 'taps', value='[float(x) for x in range(4)]')
    source = add('blocks_vector_source_x', 'source',
                 type='complex', vector='taps')
    sink = add('blocks_null_sink', 'sink', type='complex')
    flow_graph.rewrite()
    flow_graph.connect(source.sources[0], sink.sinks[0])
    flow_graph.rewrite()
    flow_graph.validate()
    assert flow_graph.is_valid(), flow_graph.get_error_messages()
    platform.Generator(flow_graph, str(tmp_path)).write()
    code = ''.join(f.read_text() for f in sorted(tmp_path.rglob('*pp')))
    converted = 'std::vector<gr_complex>(taps.begin(), taps.end()), '
    assert 'make(' + converted + 'true, 1, {})' in code
