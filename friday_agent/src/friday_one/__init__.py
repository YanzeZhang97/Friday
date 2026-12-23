"""Friday 1.0: the orchestrator, the role tools and the claim ledger.

A sibling of :mod:`friday_agent`, and so outside the tree a bundle's code hash covers: what is here drives a task and
serves the roles' tools; what runs a program, records an episode and scores it stays in :mod:`friday_agent`, unchanged.
The design is ``design/FRIDAY-1.0-DESIGN.md`` of the development record.
"""

from __future__ import annotations

VERSION = "1.0.1rc1"
