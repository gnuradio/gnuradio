from types import SimpleNamespace

import pytest

from grc.core.params import dtypes


def _id_param(value):
    block = SimpleNamespace(name=value)
    flowgraph = SimpleNamespace(iter_enabled_blocks=lambda: [block])
    return SimpleNamespace(value=value, key='id', parent_block=block,
                           parent_flowgraph=flowgraph)


@pytest.mark.parametrize('value', ['samp_rate', 'x1', 'häufig'])
def test_valid_ids_pass(value):
    dtypes.validate_block_id(_id_param(value), [])


@pytest.mark.parametrize('value', ['|', '|abc', '1x', '_x', 'a b', 'a²'])
def test_invalid_ids_fail(value):
    with pytest.raises(dtypes.ValidateError):
        dtypes.validate_block_id(_id_param(value), [])


@pytest.mark.parametrize('value', ['', 'my_func', 'x1'])
def test_valid_names_pass(value):
    dtypes.validate_name(SimpleNamespace(value=value), [])


@pytest.mark.parametrize('value', ['|', '|abc', '1x', 'a²'])
def test_invalid_names_fail(value):
    with pytest.raises(dtypes.ValidateError):
        dtypes.validate_name(SimpleNamespace(value=value), [])
