# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later

from argparse import Namespace
from os import path

from grc.compiler import main

RESOURCES = path.join(path.dirname(__file__), 'resources')


def generate(grc_file, output_dir):
    args = Namespace(
        output=str(output_dir),
        user_lib_dir=False,
        grc_files=[grc_file],
        run=False
    )
    main(args)


def test_cpp_hier_block_yml(tmp_path):
    """The C++ entry of a generated hier block must use the block's own API."""
    generate(path.join(RESOURCES, 'test_cpp_hb_nogui_workflow.grc'), tmp_path)

    yml = (tmp_path / 'test_cpp_hb_nogui_workflow.block.yml').read_text()

    assert 'test_cpp_hb_nogui_workflow::make()' in yml
    assert 'test_cpp_hb_nogui_workflow::sptr ${id};' in yml
    # Neither a free make_<id>() function nor a global <id>_sptr type exists
    assert 'make_test_cpp_hb_nogui_workflow(' not in yml
    assert 'test_cpp_hb_nogui_workflow_sptr' not in yml


def test_cpp_top_block_with_hier_block(tmp_path, monkeypatch):
    """A C++ top block must declare and instantiate a hier block correctly."""
    hier_dir = tmp_path / 'hier'
    hier_dir.mkdir()
    generate(path.join(RESOURCES, 'test_cpp_hb_nogui_workflow.grc'), hier_dir)

    monkeypatch.setenv('GRC_HIER_PATH', str(hier_dir))
    out_dir = tmp_path / 'out'
    out_dir.mkdir()
    generate(path.join(RESOURCES, 'cpp_hier_in_top.grc'), out_dir)

    hpp = (out_dir / 'cpp_hier_in_top' / 'cpp_hier_in_top.hpp').read_text()
    cpp = (out_dir / 'cpp_hier_in_top' / 'cpp_hier_in_top.cpp').read_text()

    assert 'test_cpp_hb_nogui_workflow::sptr test_cpp_hb_nogui_workflow_0;' in hpp
    assert ('this->test_cpp_hb_nogui_workflow_0 = '
            'test_cpp_hb_nogui_workflow::make();') in cpp
