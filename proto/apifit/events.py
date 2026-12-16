"""Emit a fresh WellManifest Logs stream for one invocation."""

import hashlib
import json
import uuid
from datetime import UTC, datetime


def _canonical(obj):
    """Serialize the ASCII event envelope for both hashing and transport."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


class Events:
    """Chain a start event and one local preparation outcome per run."""

    def __init__(self, sink, data, automatic):
        """Keep only a fingerprint of the original bytes in the stream."""
        self.sink = sink
        self.source = "apifit.prepare.d1_2b" if automatic else "apifit.prepare.manual"
        self.run = uuid.uuid4().hex
        self.digest = hashlib.sha256(data).hexdigest()
        self.previous = "0" * 64
        self.cause = None

    def emit(self, state, operation="prepare", reason=None):
        """Link an outcome to its cause without including data or model responses."""
        if self.sink is None:
            return
        sequence = 2 if self.cause else 1
        event = {
            "schema": "wellmanifest.logs/event/v1",
            "stream": "prepare-" + self.run,
            "sequence": sequence,
            "eventId": f"event:{self.run}:{sequence}",
            "correlationId": self.run,
            "causationId": self.cause,
            "previousHash": self.previous,
            "source": self.source,
            "eventType": "apifit.preparation_" + state,
            "producer": "service:apifit",
            "occurredAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "subjectRef": "operation:apifit/" + operation,
            "subjectState": reason or state,
            "mode": "PLAN" if sequence == 1 or state == "rejected" else "APPLY",
            "outcome": {"started": "OBSERVED", "completed": "SUCCEEDED", "rejected": "REJECTED"}[state],
            "severity": "WARNING" if state == "rejected" else "INFO",
            "inputHash": self.digest,
            "code": None,
            "evidence": [],
            "receiptRef": None,
            "rawOutputIncluded": False,
            "secretMaterialIncluded": False,
        }
        self.cause = event["eventId"]
        self.previous = event["eventHash"] = hashlib.sha256(_canonical(event).encode()).hexdigest()
        self.sink.write(_canonical(event) + "\n")
