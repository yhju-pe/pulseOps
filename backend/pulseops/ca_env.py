"""Channel Access network defaults.

MVP keeps all CA traffic on the loopback interface: nothing is broadcast to the
LAN and Windows Firewall is not involved. ``setdefault`` means any EPICS_*
variable already set by the user (or by a test) wins.
"""

import os

LOCAL_DEFAULTS = {
    # client side: where to search for PVs
    "EPICS_CA_ADDR_LIST": "127.0.0.1",
    "EPICS_CA_AUTO_ADDR_LIST": "NO",
    # server side: where to listen and where to send beacons
    "EPICS_CAS_INTF_ADDR_LIST": "127.0.0.1",
    "EPICS_CAS_BEACON_ADDR_LIST": "127.0.0.1",
    "EPICS_CAS_AUTO_BEACON_ADDR_LIST": "NO",
}


def apply_local_defaults() -> None:
    """Must run before a caproto server or client context is created."""
    for key, value in LOCAL_DEFAULTS.items():
        os.environ.setdefault(key, value)
