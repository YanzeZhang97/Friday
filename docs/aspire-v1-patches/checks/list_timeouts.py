"""List the trajectory calls of one recorded run that ended in an error (reads the trace only).

For every `execute-trajectory` call with an error: the error code, the steps it used, the
adapter's `joint_error_rad`, and the joint velocities in the call's final observation.
Then the run's outcome fields.  No simulator, no GPU, no services; writes nothing.

Usage: list_timeouts.py <run directory>
"""
import glob, json, os, sys
run = sys.argv[1]
def arr(ref):
    if "$array_inline" in ref:
        return [float(x) for x in ref["$array_inline"]]
    import numpy as np
    return [float(x) for x in np.load(os.path.join(run, ref["$array"]), allow_pickle=False)]
n_exec = n_err = 0
for d in sorted(glob.glob(os.path.join(run, "trace", "calls", "call-*-execute-trajectory"))):
    o = json.load(open(os.path.join(d, "output.json")))
    n_exec += 1
    err = o.get("error") or {}
    code = err.get("code")
    if code:
        n_err += 1
        fo = o.get("final_observation")
        v = arr(fo["robot_state"]["joint_velocities"]["primary"]) if fo else None
        det = err.get("details") or {}
        print(os.path.basename(d), "|", code, "| steps", o.get("steps_executed"), "| joint_error_rad", det.get("joint_error_rad"),
              "| velocities", ["%+.3f" % x for x in v] if v else None)
        if code != "timeout":
            print("     message:", str(err.get("message"))[:300], "| details keys:", sorted(det.keys())[:12])
print("execute-trajectory calls:", n_exec, "| with an error:", n_err)
oc = json.load(open(os.path.join(run, "outcome.json")))
print("outcome:", {k: oc.get(k) for k in ("task_success", "termination_reason", "steps_executed", "max_steps")})
