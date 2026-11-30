"""Assemble the four sample PVs back into one sample. Pure logic."""

SAMPLE_FIELDS = ("LATENCY", "FAILS", "MESSAGE", "STATE")


class SampleAssembler:
    """PVs of one check share a timestamp. Monitor events of different PVs can
    interleave, especially right after a (re)connection."""

    def __init__(self) -> None:
        self._pending: dict[str, tuple[float, dict]] = {}

    def forget(self, target_id: str) -> None:
        self._pending.pop(target_id, None)

    def add(self, target_id: str, field: str, value, severity: str,
            timestamp: float) -> dict | None:
        """Return the sample once all fields with the same timestamp arrived."""
        current, fields = self._pending.get(target_id, (timestamp, {}))
        if timestamp < current:
            return None  # part of a sample that was already superseded
        if timestamp > current:
            fields = {}
        fields[field] = (value, severity)
        self._pending[target_id] = (timestamp, fields)
        if len(fields) < len(SAMPLE_FIELDS):
            return None
        latency, quality = fields["LATENCY"]
        sample = {
            "targetId": target_id,
            "state": fields["STATE"][0],
            "latencyMs": None if quality == "INVALID" else latency,
            "fails": fields["FAILS"][0],
            "message": fields["MESSAGE"][0],
            "timestamp": timestamp,
        }
        self._pending[target_id] = (timestamp, {})
        return sample
