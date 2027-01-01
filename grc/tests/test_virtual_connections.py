# SPDX-License-Identifier: GPL-3.0-or-later

from pathlib import Path

import pytest
from gnuradio import gr
from grc.core.platform import Platform


@pytest.fixture(scope="module")
def platform():
    root = Path(__file__).resolve().parents[2]
    platform = Platform(name="GRC", prefs=None, version="0.0.0", install_prefix=gr.prefix())
    platform.build_library([str(root / "grc/blocks"), str(root / "gr-blocks/grc")])
    return platform


def make_graph(platform, senders):
    graph = platform.make_flow_graph()

    def add(key, name):
        block = graph.new_block(key)
        block.params["id"].set_value(name)
        if "stream_id" in block.params:
            block.params["stream_id"].set_value("shared")
        block.rewrite()
        return block

    for i, key in enumerate(senders):
        sender = add(key, f"sender_{i}")
        sink = add("virtual_sink", f"vsink_{i}")
        graph.connect(sender.sources[0], sink.sinks[0])
    source = add("virtual_source", "vsource")
    receiver = add("blocks_message_debug" if senders[0] == "blocks_message_strobe"
                   else "blocks_null_sink", "receiver")
    graph.connect(source.sources[0], receiver.sinks[0])
    graph.rewrite()
    graph.validate()
    return graph, source


def test_shared_message_id(platform):
    graph, source = make_graph(platform, ["blocks_message_strobe"] * 2)
    assert not graph.get_error_messages()
    ports = source.sources[0].resolve_virtual_source()
    assert sorted(port.parent_block.name for port in ports) == ["sender_0", "sender_1"]


@pytest.mark.parametrize("senders", [
    ("blocks_null_source", "blocks_null_source"),
    ("blocks_null_source", "blocks_message_strobe"),
    ("blocks_message_strobe", "blocks_null_source"),
])
def test_duplicate_stream_id(platform, senders):
    graph, _ = make_graph(platform, senders)
    assert any('Stream ID "shared" is not unique' in error for error in graph.get_error_messages())


def test_disabled_sink_does_not_supply_id(platform):
    graph, _ = make_graph(platform, ["blocks_message_strobe"])
    assert not graph.get_error_messages()
    graph.get_block("vsink_0").state = "disabled"
    graph.rewrite()
    graph.validate()
    assert any('Stream ID "shared" is not found' in error for error in graph.get_error_messages())
