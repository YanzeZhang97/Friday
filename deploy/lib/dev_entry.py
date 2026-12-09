"""friday_agent.development with PyRoki at another address than the one its code names. Used by deploy/friday only
when the setting FRIDAY_PYROKI_URL is not http://127.0.0.1:8116.

The episode runner of framework 0.46.1 passes the constant ``DEFAULT_PYROKI_URL`` of its own module to the episode
(SAM3 and the motion service are read from the environment, PyRoki is not). The source of a frozen framework is not
changed for a deployment, because the identity of every frozen bundle counts the hash of that source. This file sets
the one name before the module's own ``main`` runs, and nothing else: the arguments, the environment and every other
value are what ``python -m friday_agent.development`` would have.
"""

import os
import sys

from friday_agent import development

address = os.environ.get("FRIDAY_PYROKI_URL")
if address:
    development.DEFAULT_PYROKI_URL = address
sys.exit(development.main())
