# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""C++ generation of the gr-filter blocks that declare a sample delay (#7106).

The generated flow graph holds each block as a ::sptr, so its members must be
reached with '->' and the block must be declared with its real class name.
"""

import shutil
import subprocess
from os import path

import pytest
import yaml

from gnuradio import gr
from grc.core.platform import Platform

ROOT = path.normpath(path.join(path.dirname(__file__), '..', '..'))
RESOURCES = path.join(path.dirname(__file__), 'resources')

# Every block is tested in a flow graph of its own: null source -> block -> null sink.
CASES = {
    'fft_filter_xxx': dict(
        dtype='float',
        params={'type': 'fff', 'taps': '[0.5, 0.5]', 'decim': 1,
                'nthreads': 1, 'samp_delay': 0},
        expected=[
            'filter::fft_filter_fff::sptr dut;',
            'this->dut->declare_sample_delay(0);',
        ]),
    'pfb_decimator_ccf': dict(
        dtype='complex',
        params={'decim': 1, 'taps': '[1.0]', 'channel': 0, 'samp_delay': 0},
        expected=[
            'gr::filter::pfb_decimator_ccf::sptr dut;',
            'this->dut = gr::filter::pfb_decimator_ccf::make(',
            'this->dut->declare_sample_delay(0);',
        ]),
    'pfb_interpolator_ccf': dict(
        dtype='complex',
        params={'interp': 1, 'taps': '[1.0]', 'samp_delay': 0},
        expected=[
            'gr::filter::pfb_interpolator_ccf::sptr dut;',
            'this->dut = gr::filter::pfb_interpolator_ccf::make(',
            'this->dut->declare_sample_delay(0);',
        ]),
    'pfb_channelizer_ccf': dict(
        dtype='complex',
        params={'nchans': 1, 'taps': '[1.0]', 'osr': '1.0', 'ch_map': '[0]',
                'samp_delay': 0},
        expected=[
            'gr::filter::pfb_channelizer_ccf::sptr dut;',
            'this->dut = gr::filter::pfb_channelizer_ccf::make(',
            'std::vector<int> ch_map',
            'this->dut->set_channel_map(ch_map);',
            'this->dut->declare_sample_delay(0);',
        ]),
}


@pytest.fixture(scope='module')
def platform():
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
    return platform


def _block(name, block_id, **parameters):
    return {
        'name': name,
        'id': block_id,
        'parameters': {key: str(value) for key, value in parameters.items()},
        'states': {'coordinate': [8, 8], 'rotation': 0, 'state': 'enabled'},
    }


def _generate(platform, tmp_path, block_id):
    """Generate C++ for a flow graph around block_id, return the source files."""
    case = CASES[block_id]
    with open(path.join(RESOURCES, 'test_cpp_nogui_workflow.grc')) as f:
        base = yaml.safe_load(f)
    base['options']['parameters'].update(
        id='test_cpp_' + block_id, title=block_id)

    data = {
        'options': base['options'],
        'blocks': [
            _block('src', 'blocks_null_source', type=case['dtype'], vlen=1,
                   num_outputs=1),
            _block('dut', block_id, **case['params']),
            _block('snk', 'blocks_null_sink', type=case['dtype'], vlen=1,
                   num_inputs=1),
        ],
        'connections': [['src', '0', 'dut', '0'], ['dut', '0', 'snk', '0']],
        'metadata': base['metadata'],
    }
    grc_file = tmp_path / 'flow_graph.grc'
    grc_file.write_text(yaml.safe_dump(data))

    flow_graph = platform.make_flow_graph(str(grc_file))
    flow_graph.rewrite()
    flow_graph.validate()
    assert flow_graph.is_valid(), flow_graph.get_error_messages()

    platform.Generator(flow_graph, str(tmp_path)).write()
    return [f for f in sorted(tmp_path.rglob('*')) if f.suffix in ('.cpp', '.hpp')]


@pytest.mark.parametrize('block_id', CASES)
def test_generated_cpp_uses_sptr_api(platform, tmp_path, block_id):
    sources = _generate(platform, tmp_path, block_id)
    assert sources, 'no C++ source was generated'
    code = '\n'.join(f.read_text() for f in sources)

    for expected in CASES[block_id]['expected']:
        assert expected in code
    # The block is a ::sptr: calling its members with '.' reaches std::shared_ptr.
    assert '.declare_sample_delay(' not in code
    assert '.set_channel_map(' not in code


@pytest.mark.parametrize('block_id', CASES)
def test_generated_cpp_compiles(platform, tmp_path, block_id):
    compiler = shutil.which('g++') or shutil.which('c++')
    include = path.join(gr.prefix(), 'include')
    if not compiler or not path.exists(
            path.join(include, 'gnuradio', 'filter', 'pfb_decimator_ccf.h')):
        pytest.skip('needs a C++ compiler and the installed GNU Radio headers')

    sources = _generate(platform, tmp_path, block_id)
    for source in (f for f in sources if f.suffix == '.cpp'):
        result = subprocess.run(
            [compiler, '-std=c++17', '-fsyntax-only', '-I', include,
             '-I', str(source.parent), str(source)],
            capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_generated_cpp_compiles_with_variable_taps(platform, tmp_path, monkeypatch):
    monkeypatch.setitem(CASES, 'fft_filter_xxx', dict(
        dtype='complex',
        params={'type': 'ccc', 'taps': 'rrc', 'decim': 1,
                'nthreads': 1, 'samp_delay': 0}))
    dump = yaml.safe_dump

    def dump_with_variable(data):
        data['blocks'].append(_block('rrc', 'variable', value='[0.5, 0.5]'))
        return dump(data)

    monkeypatch.setattr(yaml, 'safe_dump', dump_with_variable)
    test_generated_cpp_compiles(platform, tmp_path, 'fft_filter_xxx')


def test_nogui_cmake_uses_cpp17():
    # The GNU Radio headers use std::string_view, which needs C++17.
    template = path.join(ROOT, 'grc', 'workflows', 'cpp_nogui', 'CMakeLists.txt.mako')
    with open(template) as f:
        assert 'set(CMAKE_CXX_STANDARD 17)' in f.read()
