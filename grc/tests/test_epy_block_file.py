import pytest

from grc.core.utils import epy_block_io

# embedded python block code that uses __file__ at import time (issue #6642)
SOURCE = '''
import os
HERE = os.path.dirname(os.path.abspath(__file__))

import numpy as np
from gnuradio import gr


class blk(gr.sync_block):
    def __init__(self):
        gr.sync_block.__init__(self, name='file test',
                               in_sig=[np.float32], out_sig=[np.float32])

    def work(self, input_items, output_items):
        output_items[0][:] = input_items[0]
        return len(output_items[0])
'''


def test_file_defined_with_path():
    blk_io = epy_block_io.extract(SOURCE, '/tmp/fg_epy_block_0.py')
    assert blk_io.name == 'file test'


def test_file_undefined_without_path():
    with pytest.raises(ValueError):
        epy_block_io.extract(SOURCE)
