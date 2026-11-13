"""Friday agent: execution layer in which generated control, monitoring and
recovery programs run without any LLM call between reset and termination.

Built on ASPIRE v1 (``cap_harness``), which stays read-only. This package adds
what Friday needs on top of it: a lifecycle gate with action cancellation, a
whitelist projection of step feedback, and monitors declared by a MonitorSpec.
"""

FRAMEWORK_VERSION = "0.1.0"

__all__ = ["FRAMEWORK_VERSION"]
