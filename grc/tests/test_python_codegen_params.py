"""Python codegen: block parameter expressions (gnuradio issue #8071)."""
import ast
import importlib.util
from os import path
import platform as sys_platform
import sys
import types

import pytest
import yaml
from gnuradio import gr
try:
    # Same resolution order as grc/core/generator/Generator.py: use the installed
    # package when there is one, else the source tree (ctest before install).
    from gnuradio.grc.core.platform import Platform
except ModuleNotFoundError:
    from grc.core.platform import Platform

ROOT = path.normpath(path.join(path.dirname(__file__), '..', '..'))
ST = {'coordinate': [8, 8], 'rotation': 0, 'state': 'enabled'}
# Mirror grc/tests/test_generator.py: GrTest.cmake does not set GRC_HIER_PATH
# properly on Windows, so hier-block flowgraphs cannot be generated/imported there.
SKIP_WINDOWS_HIER = pytest.mark.skipif(
    sys_platform.system() == 'Windows',
    reason='GRC_HIER_PATH env var is broken on Windows (see test_generator.py)',
)


@pytest.fixture(scope='module')
def platform():
    p = Platform(name='8071', prefs=None, version='0.0.0',
                 install_prefix=gr.prefix())
    p.build_library([path.join(ROOT, 'grc', 'blocks'),
                     path.join(ROOT, 'gr-blocks', 'grc')])
    return p


def build_top_block(platform, tmp_path, fg_id, variables, blocks, connections=()):
    """Write a .grc, generate Python, import it and return the instance."""
    doc = {
        'options': {'parameters': {
            'author': '', 'catch_exceptions': 'True',
            'generate_options': 'no_gui',
            'generator_class_name': 'TopBlockGenerator',
            'generator_module': 'gnuradio.grc.workflows.python_nogui',
            'id': fg_id, 'output_language': 'python', 'run': 'False',
            'thread_safe_setters': '', 'title': fg_id}, 'states': ST},
        'blocks': (
            [{'name': n, 'id': 'variable', 'parameters': {'value': v}, 'states': ST}
             for n, v in variables.items()] +
            [{'name': n, 'id': i, 'parameters': p, 'states': ST}
             for n, i, p in blocks]),
        'connections': [list(c) for c in connections],
        'metadata': {'file_format': 1},
    }
    grc = tmp_path / f'{fg_id}.grc'
    grc.write_text(yaml.safe_dump(doc))
    fg = platform.make_flow_graph(str(grc))
    fg.rewrite()
    fg.validate()
    assert fg.is_valid(), fg.get_error_messages()
    platform.Generator(fg, str(tmp_path)).write()
    return _load_cls(fg_id, tmp_path / f'{fg_id}.py')()


# (expression, N, M): values chosen so that the unparenthesized result
# gr.sizeof_float*N <op> M differs from gr.sizeof_float*(N <op> M)
CASES = [
    ('N + M', 7, 4), ('N - M', 7, 4), ('N * M', 7, 4),
    ('N % M', 7, 4), ('N | M', 6, 3), ('N & M', 6, 3), ('N ^ M', 6, 3),
    ('N if M else 2', 3, 0), ('N and M', 3, 5),
]


@pytest.mark.parametrize('expr,n,m', CASES, ids=[c[0] for c in CASES])
def test_vlen_expression_precedence(platform, tmp_path, expr, n, m):
    """Source uses the raw expression, sink the hand-parenthesized one.

    Both must yield the same itemsize, otherwise connect() raises
    ValueError: itemsize mismatch."""
    build_top_block(
        platform, tmp_path, 'prec_8071',
        {'N': str(n), 'M': str(m)},
        [('src', 'blocks_null_source',
          {'type': 'float', 'vlen': expr, 'num_outputs': '1'}),
         ('snk', 'blocks_null_sink',
          {'type': 'float', 'vlen': f'({expr})', 'num_inputs': '1'})],
        [('src', '0', 'snk', '0')])


def test_setters_update_dependent_blocks(platform, tmp_path):
    """set_N / set_M must update every block depending on them, directly
    or through a derived variable K."""
    mc = {'type': 'float', 'vlen': '1'}
    src = {'type': 'float', 'vlen': '1', 'num_outputs': '1'}
    snk = {'type': 'float', 'vlen': '1', 'num_inputs': '1'}
    tb = build_top_block(
        platform, tmp_path, 'setters_8071',
        {'N': '7', 'M': '4', 'K': 'N % M'},
        [('src_a', 'blocks_null_source', src),
         ('mc_a', 'blocks_multiply_const_vxx', dict(mc, const='N % M')),
         ('snk_a', 'blocks_null_sink', snk),
         ('src_b', 'blocks_null_source', src),
         ('mc_b', 'blocks_multiply_const_vxx', dict(mc, const='K')),
         ('snk_b', 'blocks_null_sink', snk)],
        [('src_a', '0', 'mc_a', '0'), ('mc_a', '0', 'snk_a', '0'),
         ('src_b', '0', 'mc_b', '0'), ('mc_b', '0', 'snk_b', '0')])
    assert tb.mc_a.k() == pytest.approx(3)
    assert tb.mc_b.k() == pytest.approx(3)
    tb.set_N(9)
    assert tb.mc_a.k() == pytest.approx(1)
    assert tb.mc_b.k() == pytest.approx(1)
    tb.set_M(5)
    assert tb.mc_a.k() == pytest.approx(4)
    assert tb.mc_b.k() == pytest.approx(4)


def _gen_py(platform, tmp_path, fg_id, blocks, conns=(), opts=None, out_dir=None):
    opt = {
        'author': '', 'catch_exceptions': 'True', 'generate_options': 'no_gui',
        'id': fg_id, 'output_language': 'python', 'run': 'False',
        'thread_safe_setters': '', 'title': fg_id,
    }
    if opts:
        opt.update(opts)
    doc = {
        'options': {'parameters': opt, 'states': ST},
        'blocks': blocks,
        'connections': [list(c) for c in conns],
        'metadata': {'file_format': 1},
    }
    grc = tmp_path / f'{fg_id}.grc'
    grc.write_text(yaml.safe_dump(doc))
    fg = platform.make_flow_graph(str(grc))
    fg.rewrite()
    fg.validate()
    assert fg.is_valid(), fg.get_error_messages()
    target = out_dir or tmp_path
    platform.Generator(fg, str(target)).write()
    py = target / f'{fg_id}.py'
    return py.read_text() if py.exists() else None


def _load_cls(fg_id, py_path):
    spec = importlib.util.spec_from_file_location(fg_id, py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, fg_id)


def _pad(name, direction, vlen='1'):
    kind = {'in': 'source', 'out': 'sink'}[direction]
    return _blk(name, f'pad_{kind}', {
        'type': 'float', 'vlen': vlen, 'label': direction, 'num_streams': '1',
    })


def _make_platform(*extra_dirs):
    p = Platform(name='8071_ext', prefs=None, version='0.0.0', install_prefix=gr.prefix())
    p.build_library([path.join(ROOT, 'grc', 'blocks'),
                     path.join(ROOT, 'gr-blocks', 'grc'), *extra_dirs])
    return p


def _var_block(name, value, state='enabled'):
    return {'name': name, 'id': 'variable', 'parameters': {'value': value},
            'states': dict(ST, state=state)}


def _blk(name, bid, params, state='enabled'):
    return {'name': name, 'id': bid, 'parameters': params, 'states': dict(ST, state=state)}


def _src_snk(dtype='float', vlen='1'):
    return (
        _blk('src', 'blocks_null_source',
             {'type': dtype, 'vlen': vlen, 'num_outputs': '1'}),
        _blk('snk', 'blocks_null_sink',
             {'type': dtype, 'vlen': vlen, 'num_inputs': '1'}),
    )


def _method_node(code, name):
    tree = ast.parse(code)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    return next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name)


def _self_assign_attrs(fn_node):
    out = []
    for stmt in fn_node.body:
        if isinstance(stmt, ast.Assign):
            for t in stmt.targets:
                if (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and
                        t.value.id == 'self' and isinstance(stmt.value, ast.Call)):
                    out.append((t.attr, stmt.value))
    return out


def test_block_topological_sort_with_param_dependency(platform, tmp_path):
    """_get_block_sort_text must preserve dependency order A -> B even when
    B sorts alphabetically before A and references A's probe value."""
    code = _gen_py(platform, tmp_path, 'sort_8071', [
        _blk('a_mc', 'blocks_multiply_const_vxx',
             {'type': 'float', 'vlen': '1', 'const': 'm_probe'}),
        _blk('m_probe', 'variable_function_probe',
             {'block_id': 'z_probe', 'function_name': 'level',
              'function_args': '', 'poll_rate': '10', 'value': '1'}),
        _blk('b_src', 'blocks_null_source',
             {'type': 'float', 'vlen': '1', 'num_outputs': '1'}),
        _blk('z_probe', 'blocks_probe_signal_x', {'type': 'float'}),
    ], [['b_src', '0', 'a_mc', '0'], ['a_mc', '0', 'z_probe', '0']])
    init_src = ast.get_source_segment(code, _method_node(code, '__init__'))
    i_z = init_src.index('self.z_probe = blocks.probe_signal_f()')
    i_m = init_src.index('def _m_probe_probe():')
    i_a = init_src.index('self.a_mc = blocks.multiply_const_ff(')
    assert i_z < i_m < i_a
    assert "self.all_params['z_probe']" not in code
    assert "self.all_params['m_probe']" not in code
    assert "blk_params = self.all_params['a_mc'] = SimpleNamespace()" in code
    assert 'blk_params.const = m_probe' in code


def test_multiparam_callback_called_once(platform, tmp_path):
    """Multi-param callback must update all dependent all_params first and fire once."""
    tb = build_top_block(
        platform, tmp_path, 'multi_cb_8071', {'N': '7', 'M': '4'},
        [('src', 'blocks_null_source', {'type': 'float', 'vlen': '1', 'num_outputs': '1'}),
         ('mavg', 'blocks_moving_average_xx',
          {'type': 'float', 'length': 'N % M + 2', 'scale': '1.0 / (N + M)',
           'max_iter': '100', 'vlen': '1'}),
         ('snk', 'blocks_null_sink', {'type': 'float', 'vlen': '1', 'num_inputs': '1'})],
        [('src', '0', 'mavg', '0'), ('mavg', '0', 'snk', '0')])
    code = (tmp_path / 'multi_cb_8071.py').read_text()
    set_n = code.split('def set_N(self, N):')[1].split('def get_')[0]
    cb_call = ("self.mavg.set_length_and_scale(self.all_params['mavg'].length, "
               "self.all_params['mavg'].scale)")
    assert set_n.index("self.all_params['mavg'].length = (self.N % self.M + 2)") < set_n.index(
        cb_call)
    assert set_n.index("self.all_params['mavg'].scale = (1.0 / (self.N + self.M))") < set_n.index(
        cb_call)
    assert set_n.count('set_length_and_scale') == 1

    calls, real = [], tb.mavg
    tb.mavg = type('_Rec', (), {
        'set_length_and_scale': lambda _, length, scale: (
            calls.append((length, scale)),
            real.set_length_and_scale(length, scale))
    })()
    tb.set_N(9)
    assert calls == [(3, pytest.approx(1.0 / 13))]
    assert real.length() == 3 and real.scale() == pytest.approx(1.0 / 13)
    tb.set_M(5)
    assert len(calls) == 2 and calls[-1] == (6, pytest.approx(1.0 / 14))


def test_derived_and_two_var_callbacks(platform, tmp_path):
    """Derived variables update before all_params; 2-var params update on either var."""
    tb = build_top_block(
        platform, tmp_path, 'derived_8071',
        {'N': '7', 'M': '4', 'K': 'N % M', 'L': 'K * 10 + N'},
        [('src', 'blocks_null_source', {'type': 'float', 'vlen': '1', 'num_outputs': '1'}),
         ('mc', 'blocks_multiply_const_vxx', {'type': 'float', 'vlen': '1', 'const': 'L + N'}),
         ('mc2', 'blocks_multiply_const_vxx',
          {'type': 'float', 'vlen': '1', 'const': '(N | M) + 1'}),
         ('snk', 'blocks_null_sink', {'type': 'float', 'vlen': '1', 'num_inputs': '1'}),
         ('snk2', 'blocks_null_sink', {'type': 'float', 'vlen': '1', 'num_inputs': '1'})],
        [('src', '0', 'mc', '0'), ('mc', '0', 'snk', '0'),
         ('src', '0', 'mc2', '0'), ('mc2', '0', 'snk2', '0')])
    set_n = (tmp_path / 'derived_8071.py').read_text().split(
        'def set_N(self, N):')[1].split('def get_')[0]
    assert (set_n.index('self.N = N') < set_n.index('self.set_K(') <
            set_n.index('self.set_L(') <
            set_n.index("self.all_params['mc'].const = (self.L + self.N)") <
            set_n.index("self.mc.set_k(self.all_params['mc'].const)"))
    assert tb.K == 3 and tb.L == 37 and tb.mc.k() == pytest.approx(44)
    tb.set_N(9)
    assert tb.K == 1 and tb.L == 19 and tb.mc.k() == pytest.approx(28)
    assert tb.mc2.k() == pytest.approx((9 | 4) + 1)
    tb.set_M(5)
    assert tb.K == 4 and tb.L == 49 and tb.mc.k() == pytest.approx(58)
    assert tb.mc2.k() == pytest.approx((9 | 5) + 1)


@pytest.mark.parametrize('thread_safe,expect_lock', [('1', True), ('', False)])
def test_thread_safe_setters_sequential_and_idempotent(
    platform, tmp_path, thread_safe, expect_lock,
):
    """thread_safe_setters wraps all set_<var> statements iff enabled; sequential
    two-variable updates and repeated identical calls are idempotent."""
    src, snk = _src_snk()
    code = _gen_py(platform, tmp_path, 'lock_8071', [
        _var_block('N', '7'), _var_block('M', '4'), _var_block('K', 'N % M'),
        src, _blk('mc', 'blocks_multiply_const_vxx',
                  {'type': 'float', 'vlen': '1', 'const': 'N % M'}), snk,
    ], [['src', '0', 'mc', '0'], ['mc', '0', 'snk', '0']],
        opts={'thread_safe_setters': thread_safe})
    set_n = _method_node(code, 'set_N')
    stmts = set_n.body[0].body if expect_lock else set_n.body
    assert isinstance(set_n.body[0], ast.With) is expect_lock
    assert len(stmts) == 4
    tb = _load_cls('lock_8071', tmp_path / 'lock_8071.py')()
    assert hasattr(tb, '_lock') is expect_lock
    tb.set_N(9)
    tb.set_M(5)
    assert (tb.K, tb.all_params['mc'].const) == (4, 4) and tb.mc.k() == pytest.approx(4)
    tb.set_M(5)
    assert (tb.K, tb.all_params['mc'].const) == (4, 4) and tb.mc.k() == pytest.approx(4)


@pytest.mark.parametrize('gen_opts,is_hier', [
    ('no_gui', False),
    ('qt_gui', False),
    pytest.param('hb', True, marks=SKIP_WINDOWS_HIER),
    pytest.param('hb_qt_gui', True, marks=SKIP_WINDOWS_HIER),
    ('bokeh_gui', False),
])
def test_all_python_templates_init_all_params(platform, tmp_path, gen_opts, is_hier):
    """All 5 Python templates import SimpleNamespace and set self.all_params = {} early."""
    fg_id = f'tmpl_{gen_opts}'
    mc = _blk('mc', 'blocks_multiply_const_vxx', {'type': 'float', 'vlen': '1', 'const': 'N % M'})
    if is_hier:
        io = [_pad('in0', 'in'), _pad('out0', 'out')]
        conns = [['in0', '0', 'mc', '0'], ['mc', '0', 'out0', '0']]
    else:
        src, snk = _src_snk()
        io = [src, snk]
        conns = [['src', '0', 'mc', '0'], ['mc', '0', 'snk', '0']]
    code = _gen_py(platform, tmp_path, fg_id, [_var_block('N', '7'), _var_block('M', '4'), mc, *io],
                   conns, opts={'generate_options': gen_opts})
    ast.parse(code)
    assert 'from types import SimpleNamespace' in code
    assert code.index('self.all_params = {}') < code.index(
        "self.all_params['mc'] = SimpleNamespace()")
    if gen_opts == 'hb':
        hb = _load_cls(fg_id, tmp_path / f'{fg_id}.py')()
        hb.set_N(9)
        assert hb.all_params['mc'].const == 1 and hb.mc.k() == pytest.approx(1)


def test_string_literal_param_interpolation_uses_raw(tmp_path):
    """Numeric params spliced into string literals must stay raw."""
    (tmp_path / 'custom_str_port.block.yml').write_text(yaml.safe_dump({
        'id': 'custom_str_port', 'label': 'Custom String Port', 'flags': ['python'],
        'parameters': [{'id': 'port', 'label': 'Port', 'dtype': 'int', 'default': '8000'}],
        'templates': {'make': 'dict(url="http://localhost:${port}")',
                      'callbacks': ['update({"url": "http://localhost:${port}"})']},
        'file_format': 1,
    }))
    p = _make_platform(tmp_path)
    tb = build_top_block(
        p, tmp_path, 'str_interp_8071', {'port_var': '8000'},
        [('blk_lit', 'custom_str_port', {'port': '8000'}),
         ('blk_var', 'custom_str_port', {'port': 'port_var'})])
    assert tb.blk_lit['url'] == 'http://localhost:8000'
    assert tb.blk_var['url'] == 'http://localhost:port_var'
    code = (tmp_path / 'str_interp_8071.py').read_text()
    assert 'blk_params.port' not in code and "self.all_params['blk_" not in code


def test_unparseable_template_falls_back_to_raw(tmp_path):
    """Unparseable make/callback output falls back whole block to raw TemplateArg."""
    (tmp_path / 'custom_unparseable.block.yml').write_text(yaml.safe_dump({
        'id': 'custom_unparseable', 'label': 'Custom Unparseable', 'flags': ['python'],
        'parameters': [{'id': 'val', 'label': 'Val', 'dtype': 'int', 'default': '1'}],
        'templates': {'make': '${val} +', 'callbacks': ['set_val(${val})']},
        'file_format': 1,
    }))
    p = _make_platform(tmp_path)
    code = _gen_py(p, tmp_path, 'unparse_8071',
                   [_var_block('v', '42'), _blk('blk', 'custom_unparseable', {'val': 'v'})])
    assert 'self.blk = v +' in code
    assert "self.all_params['blk']" not in code and 'blk_params.' not in code
    assert 'self.blk.set_val(self.v)' in code


@pytest.mark.parametrize('expr,out_type,expect_ns', [
    ('1, 1j, -1j, -1', 'complex', False),
    ('[1, 2]', 'float', True),
])
def test_vector_param_eligibility(tmp_path, expr, out_type, expect_ns):
    """Comma-separated vectors stay raw; single-expression vectors use blk_params."""
    p = _make_platform(path.join(ROOT, 'gr-digital', 'grc'))
    in_b = _blk('src', 'blocks_null_source', {'type': 'byte', 'vlen': '1', 'num_outputs': '1'})
    c2s = _blk('c2s', 'digital_chunks_to_symbols_xx',
               {'in_type': 'byte', 'out_type': out_type, 'symbol_table': expr,
                'dimension': '1', 'num_ports': '1'})
    out_b = _blk('snk', 'blocks_null_sink', {'type': out_type, 'vlen': '1', 'num_inputs': '1'})
    code = _gen_py(p, tmp_path, f'vec_{out_type}', [in_b, c2s, out_b],
                   [['src', '0', 'c2s', '0'], ['c2s', '0', 'snk', '0']])
    assert ('blk_params.symbol_table' in code) is expect_ns
    if expect_ns:
        pytest.importorskip('gnuradio.digital')  # generated flowgraph imports it
        tb = _load_cls(f'vec_{out_type}', tmp_path / f'vec_{out_type}.py')()
        assert tb.c2s.symbol_table() == [1.0, 2.0]
    else:
        assert 'digital.chunks_to_symbols_bc(1, 1j, -1j, -1, blk_params.dimension)' in code


def test_block_order_not_changed_by_param_expressions(tmp_path):
    """Callback-only params must not add dependency edges to _get_block_sort_text."""
    (tmp_path / 'custom_hidden_cb_param.block.yml').write_text(yaml.safe_dump({
        'id': 'custom_hidden_cb_param', 'label': 'Custom Hidden CB', 'flags': ['python'],
        'parameters': [{'id': 'val', 'label': 'Val', 'dtype': 'int', 'default': '1'},
                       {'id': 'cb_only', 'label': 'CB Only', 'dtype': 'int', 'default': '0'}],
        'templates': {'make': 'dict(val=${val})', 'callbacks': ["update({'cb': ${cb_only}})"]},
        'file_format': 1,
    }))
    p = _make_platform(tmp_path)
    code = _gen_py(p, tmp_path, 'sort_main_8071', [
        _blk('z_var', 'variable_function_probe',
             {'block_id': 'a_blk', 'function_name': 'get',
              'function_args': "'val'", 'poll_rate': '10', 'value': '1'}),
        _blk('a_blk', 'custom_hidden_cb_param', {'val': '1', 'cb_only': 'z_var'}),
    ])
    assert code.index('self.a_blk = ') < code.index('def _z_var_probe():')


def test_variable_callback_order_matches_fg_order(platform, tmp_path):
    """Variable callbacks preserve fg.iter_enabled_blocks() order before all_params."""
    src, snk = _src_snk()
    code = _gen_py(platform, tmp_path, 'var_order_8071', [
        _var_block('samp_rate', '1100'),
        _var_block('center', 'samp_rate / 10.0 + bw * 0'),
        _var_block('sigfreq', 'samp_rate / 11.0'),
        _var_block('bw', 'samp_rate / 2'),
        src, _blk('mc', 'blocks_multiply_const_vxx',
                  {'type': 'float', 'vlen': '1', 'const': 'samp_rate'}), snk,
    ], [['src', '0', 'mc', '0'], ['mc', '0', 'snk', '0']])
    set_sr = code.split('def set_samp_rate(self, samp_rate):')[1].split('def get_')[0]
    assert (set_sr.index('self.set_center(') < set_sr.index('self.set_sigfreq(') <
            set_sr.index("self.all_params['mc'].const = self.samp_rate") <
            set_sr.index("self.mc.set_k(self.all_params['mc'].const)"))


def test_var_and_block_param_same_name(tmp_path):
    """Variables sharing names with params (freq, rows, samp_rate) stay protected."""
    (tmp_path / 'custom_freq_blk.block.yml').write_text(yaml.safe_dump({
        'id': 'custom_freq_blk', 'label': 'Custom Freq', 'flags': ['python'],
        'parameters': [{'id': 'freq', 'label': 'Freq', 'dtype': 'real', 'default': '1.0'}],
        'templates': {
            'make': ("type('_F', (), {'val': ${freq}, "
                     "'set_freq': lambda s, v: setattr(s, 'val', v)})()"),
            'callbacks': ['set_freq(${freq})'],
        },
        'file_format': 1,
    }))
    p = _make_platform(tmp_path)
    tb = build_top_block(
        p, tmp_path, 'same_name_8071',
        {'freq': '5', 'rows': '2', 'cols': '3', 'samp_rate': '32000'},
        [('blk', 'custom_freq_blk', {'freq': 'freq*2'}),
         ('src', 'blocks_null_source', {'type': 'float', 'vlen': '1', 'num_outputs': '1'}),
         ('mi', 'blocks_matrix_interleaver',
          {'type': 'float', 'vlen': '1', 'rows': 'rows', 'cols': 'cols', 'deint': 'False'}),
         ('thr', 'blocks_throttle2',
          {'type': 'float', 'vlen': '1', 'samples_per_second': 'samp_rate * 2',
           'ignoretag': 'True'}),
         ('snk', 'blocks_null_sink', {'type': 'float', 'vlen': '1', 'num_inputs': '1'})],
        [('src', '0', 'mi', '0'), ('mi', '0', 'thr', '0'), ('thr', '0', 'snk', '0')])
    assert tb.blk.val == 10
    tb.set_freq(7)
    tb.set_samp_rate(48000)
    assert tb.blk.val == 14
    assert tb.thr.sample_rate() == pytest.approx(96000.0)
    code = (tmp_path / 'same_name_8071.py').read_text()
    assert "self.all_params['mi'].self." not in code
    cb = "self.mi.set_rowsandcols(self.all_params['mi'].rows, self.all_params['mi'].cols, False)"
    assert cb in code


HB_OP_CASES = [
    ('N % M', 7, 4, 3), ('N | M', 6, 3, 7), ('N & M', 6, 3, 2),
    ('N ^ M', 6, 3, 5), ('N << M', 1, 2, 4), ('N >> M', 5, 2, 1),
    ('N ** M', 2, 3, 8), ('N if M else 2', 3, 0, 2), ('N and M', 3, 5, 5),
    ('N or M', 0, 5, 5), ('N + M', 7, 4, 11), ('N - M', 7, 4, 3),
    ('N * M', 7, 4, 28), ('N // M', 7, 4, 1),
]


@SKIP_WINDOWS_HIER
@pytest.mark.parametrize('expr,n,m,expected', HB_OP_CASES, ids=[c[0] for c in HB_OP_CASES])
def test_hier_block_io_signature_all_operators(platform, tmp_path, expr, n, m, expected):
    """Hier-block io_signature vlen must be parenthesized for every operator."""
    code = _gen_py(platform, tmp_path, 'hb_ops_8071', [
        _blk('N', 'parameter', {'type': 'intx', 'value': str(n)}),
        _blk('M', 'parameter', {'type': 'intx', 'value': str(m)}),
        _pad('in0', 'in', expr),
        _blk('cp', 'blocks_copy', {'type': 'float', 'vlen': expr, 'enabled': 'True'}),
        _pad('out0', 'out', expr),
    ], [['in0', '0', 'cp', '0'], ['cp', '0', 'out0', '0']], opts={'generate_options': 'hb'})
    assert f'gr.io_signature(1, 1, gr.sizeof_float*({expr}))' in code
    cls = _load_cls('hb_ops_8071', tmp_path / 'hb_ops_8071.py')
    hb = cls()
    assert hb.input_signature().sizeof_stream_item(0) == gr.sizeof_float * expected
    assert hb.output_signature().sizeof_stream_item(0) == gr.sizeof_float * expected
    if expr == 'N % M':
        hb2 = cls(N=9, M=5)
        assert hb2.input_signature().sizeof_stream_item(0) == gr.sizeof_float * (9 % 5)
        assert hb2.output_signature().sizeof_stream_item(0) == gr.sizeof_float * (9 % 5)


@SKIP_WINDOWS_HIER
@pytest.mark.parametrize('expr,vname,vval', [
    ('len(x)', 'x', '[1, 2, 3]'),
    ('foo.bar', 'foo', "type('F', (), {'bar': 3})"),
    ('a[0]', 'a', '[3]'),
])
def test_hier_block_io_signature_bare_exprs(platform, tmp_path, expr, vname, vval):
    """Names, calls, attributes and subscripts stay bare in io_signature."""
    code = _gen_py(platform, tmp_path, 'hb_bare_8071', [
        _blk(vname, 'parameter', {'type': 'raw', 'value': vval}),
        _pad('in0', 'in', expr),
        _blk('cp', 'blocks_copy', {'type': 'float', 'vlen': expr, 'enabled': 'True'}),
        _pad('out0', 'out', expr),
    ], [['in0', '0', 'cp', '0'], ['cp', '0', 'out0', '0']], opts={'generate_options': 'hb'})
    assert f'gr.io_signature(1, 1, gr.sizeof_float*{expr})' in code
    assert f'({expr})' not in code
    hb = _load_cls('hb_bare_8071', tmp_path / 'hb_bare_8071.py')()
    assert hb.input_signature().sizeof_stream_item(0) == gr.sizeof_float * 3


@pytest.mark.parametrize('bad_id', ['blk_params', 'all_params'])
def test_blacklisted_param_and_local_names(platform, tmp_path, bad_id):
    """Variables or blocks named blk_params or all_params must fail validation."""
    grc = tmp_path / f'blacklist_{bad_id}.grc'
    grc.write_text(yaml.safe_dump({
        'options': {'parameters': {
            'author': '', 'catch_exceptions': 'True', 'generate_options': 'no_gui',
            'id': 'blacklist_8071', 'output_language': 'python', 'run': 'False',
            'thread_safe_setters': '', 'title': 'blacklist_8071'}, 'states': ST},
        'blocks': [_var_block(bad_id, '1')],
        'connections': [], 'metadata': {'file_format': 1},
    }))
    fg = platform.make_flow_graph(str(grc))
    fg.rewrite()
    fg.validate()
    assert not fg.is_valid()
    assert any('blacklisted' in msg for msg in fg.get_error_messages())


_F1 = {'type': 'float', 'vlen': '1'}
D3_BLOCKS = [
    ('blocks_head', 'num_items', dict(_F1, num_items='N % M'), 'thru', 'float'),
    ('blocks_null_sink', 'vlen', {'type': 'float', 'vlen': 'N % M', 'num_inputs': '1'},
     'sink', 'float'),
    ('blocks_stream_to_vector', 'num_items', dict(_F1, num_items='N % M'), 's2v', 'float'),
    ('blocks_throttle', 'samples_per_second',
     dict(_F1, samples_per_second='N % M', ignoretag='True'), 'thru', 'float'),
    ('blocks_multiply_const_vxx', 'const', dict(_F1, const='N % M'), 'thru', 'float'),
    ('analog_sig_source_x', 'freq',
     {'type': 'float', 'samp_rate': '1000', 'freq': 'N % M',
      'amp': '1', 'offset': '0', 'phase': '0'}, 'src', 'float'),
    ('qtgui_time_sink_x', 'size',
     {'type': 'float', 'size': 'N % M', 'srate': '1000', 'nconnections': '1'}, 'sink', 'float'),
    ('qtgui_freq_sink_x', 'bw',
     {'type': 'complex', 'fftsize': '1024', 'fc': '0', 'bw': 'N % M', 'nconnections': '1'},
     'sink', 'complex'),
    ('fir_filter_xxx', 'decim',
     {'type': 'fff', 'decim': 'N % M', 'taps': '[1.0]', 'samp_delay': '0'}, 'thru', 'float'),
]


@pytest.mark.parametrize(
    'block_id,param_name,params,role,dtype', D3_BLOCKS, ids=[b[0] for b in D3_BLOCKS],
)
def test_constructor_uses_blk_params_for_common_blocks(
    tmp_path, block_id, param_name, params, role, dtype,
):
    """Common GNU Radio blocks emit blk_params.<param> in their AST constructor call."""
    p = _make_platform(path.join(ROOT, 'gr-analog', 'grc'),
                       path.join(ROOT, 'gr-qtgui', 'grc'),
                       path.join(ROOT, 'gr-filter', 'grc'))
    blk_list = [_var_block('N', '7'), _var_block('M', '4'), _blk('dut', block_id, params)]
    conns = []
    if role in ('thru', 's2v'):
        vlen = 'N % M' if role == 's2v' else '1'
        src, snk = _src_snk(dtype, '1')
        snk['parameters']['vlen'] = vlen
        blk_list.extend([src, snk])
        conns = [['src', '0', 'dut', '0'], ['dut', '0', 'snk', '0']]
    elif role == 'sink':
        blk_list.append(_blk('src', 'blocks_null_source', {
            'type': dtype, 'vlen': params.get('vlen', '1'), 'num_outputs': '1'}))
        conns = [['src', '0', 'dut', '0']]
    elif role == 'src':
        blk_list.append(_blk('snk', 'blocks_null_sink',
                             {'type': dtype, 'vlen': '1', 'num_inputs': '1'}))
        conns = [['dut', '0', 'snk', '0']]

    gen_opts = 'qt_gui' if block_id.startswith('qtgui_') else 'no_gui'
    code = _gen_py(p, tmp_path, f'd3_{block_id}', blk_list, conns,
                   opts={'generate_options': gen_opts})
    dut_assign = dict(_self_assign_attrs(_method_node(code, '__init__')))['dut']
    attrs = [(n.value.id, n.attr) for n in ast.walk(dut_assign)
             if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)]
    assert ('blk_params', param_name) in attrs


def test_cpp_output_unchanged(platform, tmp_path):
    """C++ top-block and hier-block codegen must remain untouched."""
    out_dir = tmp_path / 'cpp_out'
    out_dir.mkdir()
    if sys_platform.system() != 'Windows':
        _gen_py(platform, tmp_path, 'cpp_hb_8071', [
            _blk('N', 'parameter', {'type': 'intx', 'value': '7'}),
            _blk('M', 'parameter', {'type': 'intx', 'value': '4'}),
            _pad('in0', 'in', 'N % M'),
            _blk('cp', 'blocks_copy', {'type': 'float', 'vlen': 'N % M', 'enabled': 'True'}),
            _pad('out0', 'out', 'N % M'),
        ], [['in0', '0', 'cp', '0'], ['cp', '0', 'out0', '0']],
            opts={'generate_options': 'hb', 'output_language': 'cpp'}, out_dir=out_dir)
        hpp = (out_dir / 'cpp_hb_8071' / 'cpp_hb_8071.hpp').read_text()
        assert 'sizeof(float)*N % M' in hpp and 'sizeof(float)*(N % M)' not in hpp
        assert 'SimpleNamespace' not in hpp and 'all_params' not in hpp

    src, snk = _src_snk(vlen='N % M')
    _gen_py(platform, tmp_path, 'cpp_tb_8071',
            [_var_block('N', '7'), _var_block('M', '4'), src, snk],
            [['src', '0', 'snk', '0']], opts={'output_language': 'cpp'}, out_dir=out_dir)
    cpp = (out_dir / 'cpp_tb_8071' / 'cpp_tb_8071.cpp').read_text()
    assert 'sizeof(float)*N % M' in cpp and 'SimpleNamespace' not in cpp


def test_conditional_empty_callback_and_soapy_blocks(tmp_path, monkeypatch):
    """Empty % if callbacks ('self.<id>.') must not trigger raw fallback."""
    (tmp_path / 'custom_cond_cb.block.yml').write_text(yaml.safe_dump({
        'id': 'custom_cond_cb', 'label': 'Custom Conditional CB', 'flags': ['python'],
        'parameters': [{'id': 'gain', 'label': 'Gain', 'dtype': 'real', 'default': '1.0'},
                       {'id': 'nchan', 'label': 'Chans', 'dtype': 'int', 'default': '1'}],
        'templates': {
            'make': ("type('_S', (), {'gain': ${gain}, 'nchan': ${nchan}, "
                     "'set_gain': lambda s, g: setattr(s, 'gain', g)})()"),
            'callbacks': ['set_gain(${gain})',
                          "% if context.get('nchan')() > 1:\nset_gain(${gain})\n% endif"],
        },
        'file_format': 1,
    }))
    p = _make_platform(tmp_path)
    tb = build_top_block(p, tmp_path, 'cond_cb_8071', {'G': '7', 'D': '4'},
                         [('blk', 'custom_cond_cb', {'gain': 'G % D', 'nchan': '1'})])
    assert 'blk_params.gain = G % D' in (tmp_path / 'cond_cb_8071.py').read_text()
    tb.set_G(9)
    assert tb.blk.gain == 1

    monkeypatch.setitem(sys.modules, 'SoapySDR', types.ModuleType('SoapySDR'))
    ps = _make_platform(path.join(ROOT, 'gr-soapy', 'grc'))
    code = _gen_py(ps, tmp_path, 'soapy_8071', [
        _var_block('N', '32000'),
        _blk('src', 'soapy_source', {'type': 'fc32', 'samp_rate': 'N', 'center_freq0': '100e6'}),
        _blk('snk', 'soapy_custom_sink', {'type': 'fc32', 'samp_rate': 'N',
                                          'center_freq0': '100e6', 'driver': 'uhd', 'nchan': '1'}),
    ], [['src', '0', 'snk', '0']])
    assigns = dict(_self_assign_attrs(_method_node(code, '__init__')))
    for name in ('src', 'snk'):
        assert ('blk_params', 'nchan') in [
            (n.value.id, n.attr) for n in ast.walk(assigns[name])
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
        ]


@pytest.mark.parametrize('tmpl_expr', [
    "${'(' + vlen + ')'}",
    "${''.join([vlen])}",
    "${'%s' % vlen}",
], ids=['concat', 'join', 'percent'])
def test_template_param_concatenation_executes(tmp_path, tmpl_expr):
    """Templates concatenating TemplateArg must still assign blk_params attrs."""
    (tmp_path / 'custom_concat.block.yml').write_text(yaml.safe_dump({
        'id': 'custom_concat', 'label': 'Custom Concat', 'flags': ['python'],
        'parameters': [{'id': 'vlen', 'label': 'Vlen', 'dtype': 'int', 'default': '1'},
                       {'id': 'scale', 'label': 'Scale', 'dtype': 'real', 'default': '1.0'}],
        'templates': {'make': f"dict(s=${{scale}}, v={tmpl_expr})",
                      'callbacks': [f"__setitem__('v', {tmpl_expr})"]},
        'file_format': 1,
    }))
    p = _make_platform(tmp_path)
    tb = build_top_block(p, tmp_path, 'concat_8071', {'N': '7', 'M': '4'},
                         [('blk', 'custom_concat', {'vlen': 'N % M', 'scale': '2'})])
    assert tb.blk == {'s': 2, 'v': 3}
    tb.set_N(9)
    assert tb.blk == {'s': 2, 'v': 1}


def test_unusual_param_values_and_disabled_blocks(platform, tmp_path):
    """Test 100k raw, # comment, empty params, 1j, -3, disabled/bypassed, determinism."""
    src_f, snk_f = _src_snk('float')
    tb = build_top_block(platform, tmp_path, 'edge_vals_8071', {'N': '7', 'M': '4'}, [
        ('src', 'blocks_null_source', {'type': 'float', 'vlen': '1', 'num_outputs': '1'}),
        ('mc_neg', 'blocks_multiply_const_vxx', {'type': 'float', 'vlen': '1', 'const': '-3'}),
        ('td', 'blocks_tag_debug', {'type': 'float', 'vlen': '1', 'name': ''}),
        ('src_c', 'blocks_null_source', {'type': 'complex', 'vlen': '1', 'num_outputs': '1'}),
        ('mc_c', 'blocks_multiply_const_vxx', {'type': 'complex', 'vlen': '1', 'const': '1j'}),
        ('snk_c', 'blocks_null_sink', {'type': 'complex', 'vlen': '1', 'num_inputs': '1'}),
    ], [('src', '0', 'mc_neg', '0'), ('mc_neg', '0', 'td', '0'),
        ('src_c', '0', 'mc_c', '0'), ('mc_c', '0', 'snk_c', '0')])
    assert tb.mc_neg.k() == pytest.approx(-3.0)
    assert tb.mc_c.k() == 1j and tb.td is not None

    d1, d2 = tmp_path / 'det1', tmp_path / 'det2'
    d1.mkdir(), d2.mkdir()
    blocks = [
        _var_block('N', '7'), _var_block('M', '4'), src_f,
        _blk('mc_eng', 'blocks_multiply_const_vxx', dict(_F1, const='100k')),
        _blk('mc_dis', 'blocks_multiply_const_vxx', dict(_F1, const='N % M'), state='disabled'),
        _blk('src_b', 'blocks_null_source', {'type': 'float', 'vlen': '1', 'num_outputs': '1'}),
        _blk('mc_byp', 'blocks_multiply_const_vxx', dict(_F1, const='N % M'), state='bypassed'),
        _blk('snk_b', 'blocks_null_sink', {'type': 'float', 'vlen': '1', 'num_inputs': '1'}),
        _blk('vsrc_empty', 'blocks_vector_source_x', dict(_F1, vector='')),
        _blk('snk_v', 'blocks_null_sink', {'type': 'float', 'vlen': '1', 'num_inputs': '1'}),
        snk_f,
    ]
    conns = [['src', '0', 'mc_eng', '0'], ['mc_eng', '0', 'snk', '0'],
             ['src_b', '0', 'mc_byp', '0'], ['mc_byp', '0', 'snk_b', '0'],
             ['vsrc_empty', '0', 'snk_v', '0']]
    c1 = _gen_py(platform, tmp_path, 'det_8071', blocks, conns, out_dir=d1)
    c2 = _gen_py(platform, tmp_path, 'det_8071', blocks, conns, out_dir=d2)
    assert c1 == c2
    assert 'self.mc_eng = blocks.multiply_const_ff(100k, 1)' in c1
    assert "self.all_params['mc_eng']" not in c1
    assert "self.all_params['mc_dis']" not in c1
    assert "self.all_params['mc_byp'] = SimpleNamespace()" not in c1 and 'self.mc_byp =' not in c1
    assert 'self.vsrc_empty = blocks.vector_source_f(, True, 1, [])' in c1


def test_param_with_comment_stays_valid(platform, tmp_path):
    """A numeric param with a trailing '# comment' must still generate valid code."""
    tb = build_top_block(
        platform, tmp_path, 'comment_8071', {'N': '7', 'M': '4'},
        [('src', 'blocks_null_source', {'type': 'float', 'vlen': '1', 'num_outputs': '1'}),
         ('mc', 'blocks_multiply_const_vxx',
          {'type': 'float', 'vlen': '1', 'const': 'N % M # mod'}),
         ('snk', 'blocks_null_sink', {'type': 'float', 'vlen': '1', 'num_inputs': '1'})],
        [('src', '0', 'mc', '0'), ('mc', '0', 'snk', '0')])
    assert tb.mc.k() == pytest.approx(3.0)


def test_late_binding_blk_params_fallback(tmp_path):
    """Params inside deferred scopes (lambda) must fall back to raw."""
    (tmp_path / 'custom_lambda.block.yml').write_text(yaml.safe_dump({
        'id': 'custom_lambda', 'label': 'Custom Lambda', 'flags': ['python'],
        'parameters': [{'id': 'vlen', 'label': 'Vlen', 'dtype': 'int', 'default': '1'}],
        'templates': {'make': '(lambda: ${vlen})'},
        'file_format': 1,
    }))
    p = _make_platform(tmp_path)
    tb = build_top_block(p, tmp_path, 'lambda_8071', {}, [
        ('b1', 'custom_lambda', {'vlen': '1'}),
        ('b2', 'custom_lambda', {'vlen': '2'}),
    ])
    assert tb.b1() == 1
    assert tb.b2() == 2
