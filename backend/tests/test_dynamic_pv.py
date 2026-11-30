"""Design assumption: a PV added to a running caproto server can be found.

Registering a target at runtime depends on this. It is not something a classic
EPICS IOC (static record database) offers, so it is verified explicitly.
"""

import asyncio

import caproto as ca
from caproto.asyncio.server import Context as ServerContext
from caproto.threading.client import Context as ClientContext


def read_from_client(name: str) -> int:
    client = ClientContext()
    try:
        pv, = client.get_pvs(name)
        pv.wait_for_connection(timeout=10)
        return int(pv.read(timeout=10).data[0])
    finally:
        client.disconnect()


def test_pv_added_after_startup_is_reachable(ca_environment):
    async def scenario():
        pvdb = {"DYN:first": ca.ChannelInteger(value=1)}
        server = asyncio.create_task(ServerContext(pvdb).run())
        try:
            assert await asyncio.to_thread(read_from_client, "DYN:first") == 1
            pvdb["DYN:added"] = ca.ChannelInteger(value=2)
            assert await asyncio.to_thread(read_from_client, "DYN:added") == 2
        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(scenario())
