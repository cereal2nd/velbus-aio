"""Manager REST calls for edge color property PUT."""

from __future__ import annotations

import tempfile

import pytest

from fake_manager import FakeManager
from velbusaio.bus.manager.edge_color_payload import ambient_payload, feedback_payload
from velbusaio.bus.manager.effects import ManagerSendContext, apply_command_effect
from velbusaio.command_effects import SetEdgeColorProperty, SetLed
from velbusaio.controller import Velbus


@pytest.mark.asyncio
async def test_ambient_property_put(open_manager: FakeManager) -> None:
    cache = tempfile.mkdtemp()
    dsn = f"manager://{open_manager.host}:{open_manager.port}"
    velbus = Velbus(dsn=dsn, cache_dir=cache)
    try:
        await velbus.connect()
        await velbus.start()
        backend = velbus.manager_backend
        assert backend is not None
        ctx = ManagerSendContext(backend=backend)
        payload = ambient_payload("left", 255, 128, 64, 100)
        await apply_command_effect(
            5,
            SetEdgeColorProperty("EdgeColorBgLeft", payload),
            ctx,
        )
        puts = [r for r in open_manager.requests if r.method == "PUT"]
        assert puts
        assert "EdgeColorBgLeft" in puts[-1].path
        assert puts[-1].body["EdgeColorBgLeft"]["leftEdge"] is True
    finally:
        await velbus.stop()


@pytest.mark.asyncio
async def test_feedback_then_led(open_manager: FakeManager) -> None:
    cache = tempfile.mkdtemp()
    dsn = f"manager://{open_manager.host}:{open_manager.port}"
    velbus = Velbus(dsn=dsn, cache_dir=cache)
    try:
        await velbus.connect()
        await velbus.start()
        backend = velbus.manager_backend
        assert backend is not None
        ctx = ManagerSendContext(backend=backend)
        payload = feedback_payload("steady", 0, 255, 0, 50)
        await apply_command_effect(
            5,
            SetEdgeColorProperty("EdgeColorFeedback", payload, channel=1),
            ctx,
        )
        await apply_command_effect(5, SetLed(channel=1, mode="on"), ctx)
        puts = [r for r in open_manager.requests if r.method == "PUT"]
        assert any("EdgeColorFeedback" in r.path for r in puts)
        assert any(r.path.endswith("/properties/Led") for r in puts)
    finally:
        await velbus.stop()
