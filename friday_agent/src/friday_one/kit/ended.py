# How a tool call ended, as plain data. Every function reads a result the public tools return and decides nothing.


def kit_word(value):
    """A status, an error code or a kind as plain text (a text enumeration gives its value); None stays None."""
    if value is None:
        return None
    if isinstance(value, str):
        return "" + value
    return str(value)


def kit_ended(result):
    """How one tool call ended: ok, status, code, reason, message, steps, truncated, cancelled, monitor_request, tracking.

    Works on every result of the public tools that has `ok` (an ExecutionResult, a PlanResult, a SegmentationSet,
    an IKResult, ...). What a result does not carry is None.
    """
    told = {"ok": False, "status": None, "code": None, "reason": None, "message": None, "steps": None,
            "truncated": False, "cancelled": False, "monitor_request": None, "tracking": None}
    if result is None:
        told["message"] = "no result"
        return told
    try:
        told["ok"] = result.ok is True
    except Exception:
        told["message"] = "the value has no `ok`: " + str(result)[:200]
        return told
    try:
        told["status"] = kit_word(result.status)
    except Exception:
        told["status"] = None
    try:
        told["steps"] = int(result.steps_executed)
    except Exception:
        told["steps"] = None
    try:
        told["truncated"] = result.truncated is True
    except Exception:
        told["truncated"] = False
    error = None
    try:
        error = result.error
    except Exception:
        error = None
    if error is not None:
        try:
            told["code"] = kit_word(error.code)
        except Exception:
            told["code"] = None
        try:
            told["message"] = str(error.message)
        except Exception:
            told["message"] = str(error)[:400]
        details = {}
        try:
            details = error.details
        except Exception:
            details = {}
        if details is not None:
            try:
                told["reason"] = kit_word(details.get("reason"))
                told["monitor_request"] = details.get("monitor_request")
            except Exception:
                told["reason"] = None
    told["cancelled"] = told["code"] == "cancelled"
    diagnostics = None
    try:
        diagnostics = result.diagnostics
    except Exception:
        diagnostics = None
    if diagnostics is not None:
        try:
            tracking = diagnostics.get("tracking")
            if tracking is not None:
                told["tracking"] = {"outcome": kit_word(tracking.get("outcome")), "lag_rad": tracking.get("lag_rad"),
                                    "steps": tracking.get("steps")}
        except Exception:
            told["tracking"] = None
    return told


def kit_episode_over(result):
    """Whether the episode is over after this call: the result says so (`truncated`), and no further step is sent."""
    return kit_ended(result)["truncated"]


def kit_verdict(result, part):
    """The verdict a check or a plan carries in `diagnostics[part]` (part: "motion" or "release"): status, kind, details.

    `status` is `validated`, `refused` or `unknown` as the tool documents it; None when the result carries no verdict.
    """
    told = {"status": None, "kind": None, "details": {}}
    if result is None:
        return told
    try:
        found = result.diagnostics.get(part)
    except Exception:
        found = None
    if found is None:
        return told
    try:
        told["status"] = kit_word(found.get("status"))
        told["kind"] = kit_word(found.get("kind"))
        told["details"] = dict(found)
    except Exception:
        told["details"] = {}
    return told
