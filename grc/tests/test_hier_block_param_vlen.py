# Copyright 2026 Free Software Foundation, Inc.
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-2.0-or-later
#
"""Hier block pads with vlen from a parameter (#6045).

resources/test_hier_block_param_vlen.grc: parameter v (default 4),
pad source (vlen v) -> copy (vlen v) -> pad sink (vlen v)
"""

from os import path

import pytest
import yaml

from grc.core.platform import Platform

ROOT = path.normpath(path.join(path.dirname(__file__), '..', '..'))
GRC_FILE = path.join(path.dirname(__file__), 'resources', 'test_hier_block_param_vlen.grc')
BLOCK_ID = 'test_hier_block_param_vlen'


@pytest.fixture(scope='module')
def platform():
    p = Platform(name='GNU Radio Companion Compiler', prefs=None,
                 version='0.0.0', install_prefix='/usr')
    p.build_library([path.join(ROOT, 'grc', 'blocks'),
                     path.join(ROOT, 'gr-blocks', 'grc')])
    return p


def generate_block_yml(platform, tmp_path, monkeypatch, language, vlen=None):
    monkeypatch.setenv('GRC_HIER_PATH', str(tmp_path))
    fg = platform.make_flow_graph(GRC_FILE)
    fg.options_block.params['output_language'].set_value(language)
    if vlen is not None:
        for block in fg.blocks:
            if block.key in ('pad_source', 'pad_sink', 'blocks_copy'):
                block.params['vlen'].set_value(vlen)
    fg.rewrite()
    fg.validate()
    assert fg.is_valid(), fg.get_error_messages()
    generator = platform.Generator(fg, str(tmp_path))
    generator.write()
    with open(generator.file_path_yml) as f:
        return yaml.safe_load(f)


@pytest.mark.parametrize('language', ['python', 'cpp'])
@pytest.mark.parametrize('vlen, expected', [
    ('v', '${ v }'),
    ('2*v', '${ 2*v }'),
    ('4', 4),
])
def test_pad_vlen_in_block_yml(platform, tmp_path, monkeypatch, language, vlen, expected):
    data = generate_block_yml(platform, tmp_path, monkeypatch, language, vlen)
    assert data['inputs'][0]['vlen'] == expected
    assert data['outputs'][0]['vlen'] == expected


def test_vlen_follows_parameter(platform, tmp_path, monkeypatch):
    """Load the generated block and set v = 3: its ports must have vlen 3."""
    generate_block_yml(platform, tmp_path, monkeypatch, 'python')
    p = Platform(name='GNU Radio Companion Compiler', prefs=None,
                 version='0.0.0', install_prefix='/usr')
    p.build_library([path.join(ROOT, 'grc', 'blocks'),
                     path.join(ROOT, 'gr-blocks', 'grc'), str(tmp_path)])
    fg = p.make_flow_graph('')
    block = fg.new_block(BLOCK_ID)
    block.params['v'].set_value('3')
    fg.rewrite()

    assert block.sinks[0].vlen == 3
    assert block.sources[0].vlen == 3
