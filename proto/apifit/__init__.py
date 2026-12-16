"""Offline API compatibility checks and wire messages."""

from .contracts import catalog
from .engine import fit
from .mapping import Incompatible

__all__ = ["Incompatible", "catalog", "fit"]
