"""User read schema.

`UserRead` is defined in ``app.schemas.auth`` (where the token response also
references it). This module re-exports it so consumers can import from a
stable location.
"""

from app.schemas.auth import UserRead

__all__ = ["UserRead"]
