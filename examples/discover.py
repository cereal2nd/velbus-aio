#!/usr/bin/env python

import asyncio

from velbusaio.discovery import VelbusDiscoveryProtocol


async def main() -> None:
    loop = asyncio.get_running_loop()
    await loop.create_datagram_endpoint(
        lambda: VelbusDiscoveryProtocol(("192.168.1.255", 32767)),
        local_addr=("0.0.0.0", 1900),
    )
    await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
