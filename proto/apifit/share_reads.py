"""Bind share preview read offers to a trusted scoped operation registry.

Run `python -m apifit.share_reads REGISTRY VERIFIED_SCOPE OFFERS` with the
resolver's JSON operation list. Pass `-` for the registry or offers on stdin.
The host provides the verified scope and its own registry. This module returns
registered addresses. The service verifies the current authorization on use.
"""

import argparse
import json

from .__main__ import _load
from .engine import _digest
from .mapping import Incompatible, require
from .scoped_route import TRANSPORTS, _lookup


def _selection(scope, offer):
    require(
        isinstance(offer, dict) and offer.keys() == {"resource", "action", "effect"},
        "invalid_read_offer",
    )
    require(offer["effect"] == "read", "read_only_required")
    require(
        all(isinstance(offer[key], str) and 0 < len(offer[key]) <= 1024 for key in ("resource", "action")),
        "invalid_read_offer",
    )
    return scope, offer["resource"], offer["action"]


def bind_share_reads(registry, scope, offers):
    """Resolve the complete list or refuse it with a value-free diagnostic."""
    try:
        require(isinstance(offers, list) and 1 <= len(offers) <= 32, "invalid_read_offers")
        require(isinstance(scope, str), "invalid_scope")
        selection = [_selection(scope, offer) for offer in offers]
        require(len(set(selection)) == len(selection), "duplicate_read_offer")
        rows = registry.get("operations")
        require(isinstance(rows, list) and 1 <= len(rows) <= 256, "invalid_registry")

        addresses = {}
        for operation in rows:
            address = operation["address"]
            key = (address["scope"], address["urn"], address["uri"])
            require(key not in addresses, "duplicate_scoped_operation")
            addresses[key] = address

        bound = []
        for key in selection:
            address = addresses.get(key)
            require(address is not None, "unknown_scoped_operation")
            operation = _lookup(registry, address)
            bindings = operation["bindings"]
            require(isinstance(bindings, dict) and bindings and bindings.keys() <= set(TRANSPORTS),
                    "unavailable_transport")
            bound.append(dict(address))
        return {
            "schema": "apifit/share-read-bindings/v1",
            "scope": scope,
            "addresses": bound,
            "registrySha256": _digest(registry),
            "executed": False,
        }
    except Incompatible:
        raise
    except (AttributeError, KeyError, TypeError, RecursionError, ValueError):
        raise Incompatible("invalid_share_read_binding") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("registry")
    parser.add_argument("scope")
    parser.add_argument("offers")
    args = parser.parse_args()
    try:
        require((args.registry, args.offers).count("-") <= 1, "multiple_stdin")
        result = bind_share_reads(_load(args.registry), args.scope, _load(args.offers))
    except Incompatible as exc:
        code = exc.code
    except (OSError, ValueError, RecursionError):
        code = "invalid_document"
    else:
        print(json.dumps(result, ensure_ascii=False))
        return 0
    print(json.dumps({"schema": "apifit/error/v1", "executed": False, "error": {"code": code}}))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
