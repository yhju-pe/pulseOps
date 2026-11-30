"""PV names and channel types. See docs/PV-SPEC.md."""

from collections.abc import Awaitable, Callable

import caproto as ca

from .status import Status

DEFAULT_PREFIX = "PULSE:"
TEXT_MAX_BYTES = 256
TARGETS_MAX_BYTES = 4096

STATE_STRINGS = tuple(status.name for status in Status)
ENABLED_STRINGS = ("Disabled", "Enabled")
INCIDENT_STRINGS = ("NONE", "OPEN", "ACKED")


def target_pv(prefix: str, target_id: str, field: str) -> str:
    return f"{prefix}{target_id}:{field}"


def system_pv(prefix: str, field: str) -> str:
    return f"{prefix}SYS:{field}"


class _ReadOnly:
    """Clients may only read. The IOC itself still writes with ``write()``."""

    def check_access(self, hostname, username):
        return ca.AccessRights.READ


class ReadOnlyEnum(_ReadOnly, ca.ChannelEnum):
    pass


class ReadOnlyDouble(_ReadOnly, ca.ChannelDouble):
    pass


class ReadOnlyInteger(_ReadOnly, ca.ChannelInteger):
    pass


class ReadOnlyBytes(_ReadOnly, ca.ChannelByte):
    pass


class CommandEnum(ca.ChannelEnum):
    """A writable enum that runs a callback for every new value."""

    def __init__(self, *, on_put: Callable[[str], Awaitable[None]], **kwargs):
        super().__init__(**kwargs)
        self._on_put = on_put

    async def verify_value(self, data):
        # data is an index (0/1) or an enum string, depending on the client.
        value = await super().verify_value(data)
        if value not in self.enum_strings:
            raise ValueError(f"invalid value: {data!r}")
        await self._on_put(value)
        return value


class CommandInteger(ca.ChannelInteger):
    """A writable integer that runs a callback for every write."""

    def __init__(self, *, on_put: Callable[[int], Awaitable[None]], **kwargs):
        super().__init__(**kwargs)
        self._on_put = on_put

    async def verify_value(self, data):
        value = int(data[0] if hasattr(data, "__len__") else data)
        await self._on_put(value)
        return value


def encode_text(text: str, max_bytes: int = TEXT_MAX_BYTES) -> bytes:
    """UTF-8 bytes, cut to the PV size without splitting a character."""
    return text.encode("utf-8")[:max_bytes].decode("utf-8", "ignore").encode("utf-8")


def text_channel(text: str = "", max_bytes: int = TEXT_MAX_BYTES) -> ReadOnlyBytes:
    """CA strings are limited to 40 bytes, so long text uses a CHAR waveform."""
    return ReadOnlyBytes(value=encode_text(text, max_bytes), max_length=max_bytes)
