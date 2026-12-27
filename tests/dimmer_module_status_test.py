"""Tests for the 0xEE status of the multi channel 20 series dimmers."""

from __future__ import annotations

import logging

import pytest

import velbusaio.bus  # noqa: F401  # avoid pre-existing channels/module import cycle when run standalone
from velbusaio.channels import Dimmer
from velbusaio.command_registry import commandRegistry
from velbusaio.const import PRIORITY_LOW
from velbusaio.messages.dimmer_module_status import DimmerModuleStatusMessage
from velbusaio.messages.dimmer_status import DimmerStatusMessage
from velbusaio.module import Module

ADDRESS = 0x12
# module type -> number of dimmer channels
MODULE_TYPES = {0x06: 4, 0x24: 2, 0x4B: 8}


class _Controller:
    """Minimal controller used to initialize a module."""

    def add_connect_callback(self, meth) -> None:
        """Ignore connect callbacks."""


async def _writer(msg) -> None:
    """Ignore outgoing messages."""


async def _make_module(module_type: int) -> Module:
    module = Module(ADDRESS, module_type)
    await module.initialize(_writer, _Controller())
    await module._load_default_channels()  # noqa: SLF001
    return module


def _status(*data: int) -> DimmerModuleStatusMessage:
    msg = DimmerModuleStatusMessage(ADDRESS)
    msg.populate(PRIORITY_LOW, ADDRESS, False, bytes(data))
    return msg


def _dimmers(module: Module) -> dict[int, Dimmer]:
    return {
        num: channel
        for num, channel in module.get_channels().items()
        if isinstance(channel, Dimmer)
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", MODULE_TYPES)
async def test_registry_maps_0xee(module_type):
    """The multi channel dimmers parse 0xEE as a bitmask message."""
    await _make_module(module_type)
    await _make_module(0x07)

    assert commandRegistry.get_command(0xEE, module_type) is DimmerModuleStatusMessage
    assert commandRegistry.get_command(0xEE, 0x07) is DimmerStatusMessage


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", MODULE_TYPES)
async def test_status_preserves_dim_level(module_type):
    """The frame from issue #226 (channel 1 on) must not change the level."""
    module = await _make_module(module_type)
    channel = _dimmers(module)[1]
    await channel.update({"state": 200})

    await module.on_message(_status(0x01, 0, 0, 0, 0, 0, 0))

    assert channel.get_channel_info()["state"] == 200
    assert channel.is_inhibit() is False


@pytest.mark.asyncio
@pytest.mark.parametrize(("module_type", "count"), MODULE_TYPES.items())
async def test_status_sets_and_clears_flags(module_type, count, caplog):
    """Each bit applies to its own channel, and missing channels are skipped."""
    module = await _make_module(module_type)
    dimmers = _dimmers(module)
    assert sorted(dimmers) == list(range(1, count + 1))
    last = 1 << (count - 1)

    with caplog.at_level(logging.ERROR):
        await module.on_message(_status(0, 0x01, last, 0x02, last, 0, 0))

    assert not caplog.records
    for num, channel in dimmers.items():
        assert channel.is_inhibit() is (num == 1)
        assert channel.is_forced_on() is (num == count)
        assert channel.is_forced_off() is (num == 2)
        assert channel.get_channel_info()["disabled"] is (num == count)

    await module.on_message(_status(0, 0, 0, 0, 0, 0, 0))

    for channel in dimmers.values():
        assert channel.is_inhibit() is False
        assert channel.is_forced_on() is False
        assert channel.is_forced_off() is False
        assert channel.get_channel_info()["disabled"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", MODULE_TYPES)
async def test_status_updates_selected_program(module_type):
    """The program selection is taken from the last data byte."""
    module = await _make_module(module_type)
    await module._load_properties()  # noqa: SLF001

    await module.on_message(_status(0, 0, 0, 0, 0, 0, 0x02))

    program = module.get_properties()["selected_program"]
    assert program.get_selected_program() == "winter"
