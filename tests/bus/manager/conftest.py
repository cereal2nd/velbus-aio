"""Fixtures for Signum Manager client tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
import json
from pathlib import Path
from typing import Any

from fake_manager import FakeManager
from house import House
import pytest_asyncio

_INSTALLATION = json.loads((Path(__file__).with_name("installation.json")).read_text())


@pytest_asyncio.fixture
async def open_manager() -> FakeManager:
    """Started fake manager with authentication disabled."""
    manager = FakeManager(_INSTALLATION)
    await manager.start()
    yield manager
    await manager.stop()


@pytest_asyncio.fixture
async def start_house(tmp_path: Path) -> AsyncIterator[Callable[..., Awaitable[House]]]:
    """Return a function that starts a house with the given modules."""
    houses: list[House] = []

    async def start(
        *modules: dict[str, Any], units: dict[str, dict[str, str]] | None = None
    ) -> House:
        house = House(*modules)
        house.manager.units = units or {}
        houses.append(house)
        await house.start(str(tmp_path))
        return house

    yield start
    for house in houses:
        await house.stop()
