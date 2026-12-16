"""
Copyright 2026 Free Software Foundation, Inc.

This file is part of GNU Radio

SPDX-License-Identifier: GPL-3.0-or-later
"""

import ast
from pathlib import Path

import pytest

from grc.core.platform import Platform


@pytest.fixture(scope='module')
def qtgui_platform():
    repo_root = Path(__file__).resolve().parents[2]
    platform = Platform(
        name='GNU Radio Companion Compiler',
        prefs=None,
        version='0.0.0',
        install_prefix=str(repo_root),
    )
    platform.build_library([
        str(repo_root / 'grc' / 'blocks'),
        str(repo_root / 'gr-blocks' / 'grc'),
        str(repo_root / 'gr-qtgui' / 'grc'),
    ])
    return platform


@pytest.mark.parametrize('block_id,check_cpp', [
    ('qtgui_time_sink_x', True),
    ('qtgui_eye_sink_x', False),
])
@pytest.mark.parametrize('sink_type', ['complex', 'float', 'msg_complex', 'msg_float'])
@pytest.mark.parametrize('nconnections_expr', ['num_inputs', 'num_inputs + 1', '2 if True else 1'])
def test_qtgui_sink_variable_nconnections_renders(
    qtgui_platform, block_id, check_cpp, sink_type, nconnections_expr
):
    fg = qtgui_platform.make_flow_graph()
    for var_id, value in (('samp_rate', '32000'), ('sps', '2'), ('num_inputs', '3')):
        var_blk = fg.new_block('variable')
        var_blk.params['id'].set_value(var_id)
        var_blk.params['value'].set_value(value)

    sink = fg.new_block(block_id)
    sink.params['id'].set_value('sink_0')
    sink.params['type'].set_value(sink_type)
    sink.params['nconnections'].set_value(nconnections_expr)
    fg.rewrite()

    py_code = sink.templates.render('make')
    ast.parse(py_code)

    if not sink_type.startswith('msg'):
        assert 'int(' not in py_code
        assert 'num_inputs' in py_code or 'if True else' in py_code

    if check_cpp:
        cpp_code = sink.cpp_templates.render('make')
        if not sink_type.startswith('msg'):
            assert 'int(' not in cpp_code
            assert 'num_inputs' in cpp_code or 'if True else' in cpp_code


@pytest.mark.parametrize('output_language,gen_cls,gen_mod', [
    ('python', 'TopBlockGenerator', 'gnuradio.grc.workflows.python_qt_gui'),
    ('cpp', 'CppTopBlockGenerator', 'gnuradio.grc.workflows.cpp_qt_gui'),
])
def test_qtgui_time_sink_flowgraph_generation_with_variable_nconnections(
    qtgui_platform, tmp_path, output_language, gen_cls, gen_mod
):
    fg = qtgui_platform.make_flow_graph()
    opts = fg.options_block
    opts.params['id'].set_value('var_nconnections_repro')
    opts.params['generate_options'].set_value('qt_gui')
    opts.params['output_language'].set_value(output_language)
    opts.params['generator_class_name'].set_value(gen_cls)
    opts.params['generator_module'].set_value(gen_mod)

    for var_id, value in (('samp_rate', '32000'), ('num_inputs', '3')):
        var_blk = fg.new_block('variable')
        var_blk.params['id'].set_value(var_id)
        var_blk.params['value'].set_value(value)

    src = fg.new_block('blocks_null_source')
    src.params['id'].set_value('src_0')
    src.params['type'].set_value('complex')

    sink = fg.new_block('qtgui_time_sink_x')
    sink.params['id'].set_value('sink_0')
    sink.params['type'].set_value('complex')
    sink.params['nconnections'].set_value('num_inputs')

    fg.rewrite()
    opts.params['id'].set_value('var_nconnections_repro')
    for idx in range(3):
        fg.connect(src.sources[0], sink.sinks[idx])

    fg.rewrite()
    fg.validate()
    assert fg.is_valid(), fg.get_error_messages()

    out_dir = tmp_path / output_language
    out_dir.mkdir()
    gen = qtgui_platform.Generator(fg, str(out_dir))
    gen.write()

    if output_language == 'python':
        py_src = Path(gen.file_path).read_text(encoding='utf-8')
        ast.parse(py_src)
        assert 'for i in range(2*(num_inputs)):' in py_src
    else:
        cpp_src = (Path(gen.file_path) / f"{fg.get_option('id')}.cpp").read_text(encoding='utf-8')
        assert 'for(int i=0; i < 2*(num_inputs); i++) {' in cpp_src
