# Copyright 2026 Free Software Foundation, Inc.
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-2.0-or-later
#
"""Setters must not call callbacks of bypassed blocks (#8296).

resources/test_bypassed_callbacks.grc: variable k, and
vector source -> multiply const (bypassed, const = k)
              -> multiply const (enabled, const = k) -> vector sink
"""

from os import path

import pytest

from grc.core.platform import Platform

ROOT = path.normpath(path.join(path.dirname(__file__), '..', '..'))
GRC_FILE = path.join(path.dirname(__file__), 'resources', 'test_bypassed_callbacks.grc')
BYPASSED = 'blocks_multiply_const_vxx_0'
ENABLED = 'blocks_multiply_const_vxx_1'


@pytest.fixture(scope='module')
def platform():
    p = Platform(name='GNU Radio Companion Compiler', prefs=None,
                 version='0.0.0', install_prefix='/usr')
    p.build_library([path.join(ROOT, 'grc', 'blocks'),
                     path.join(ROOT, 'gr-blocks', 'grc')])
    return p


def load(platform, language):
    fg = platform.make_flow_graph(GRC_FILE)
    fg.options_block.params['output_language'].set_value(language)
    fg.rewrite()
    fg.validate()
    assert fg.is_valid(), fg.get_error_messages()
    return fg


def test_python_setter_skips_bypassed_block(platform, tmp_path):
    platform.Generator(load(platform, 'python'), str(tmp_path)).write()
    code = (tmp_path / 'test_bypassed_callbacks.py').read_text()
    setter = code[code.index('    def set_k('):]

    assert 'self.{}.set_k('.format(ENABLED) in setter
    assert 'self.{}'.format(BYPASSED) not in code


def test_cpp_setter_skips_bypassed_block(platform, tmp_path):
    platform.Generator(load(platform, 'cpp'), str(tmp_path)).write()
    code = (tmp_path / 'test_bypassed_callbacks' / 'test_bypassed_callbacks.cpp').read_text()

    assert 'this->{}->set_k('.format(ENABLED) in code
    assert 'this->{}'.format(BYPASSED) not in code


def test_python_setter_runs(platform, tmp_path):
    pytest.importorskip('gnuradio.blocks')
    platform.Generator(load(platform, 'python'), str(tmp_path)).write()
    code = (tmp_path / 'test_bypassed_callbacks.py').read_text()
    namespace = {'__name__': 'test_bypassed_callbacks_fg'}
    exec(compile(code, 'test_bypassed_callbacks.py', 'exec'), namespace)

    tb = namespace['test_bypassed_callbacks']()  # the generated top block class
    tb.run()
    assert list(tb.blocks_vector_sink_x_0.data()) == [2.0, 4.0, 6.0]

    tb.set_k(5)
    assert getattr(tb, ENABLED).k() == 5.0
