#!/usr/bin/python3 -I
"""A stand-in for the Claude Code client, for the tests of the role launcher.

It calls no model. It answers ``--version`` and ``auth status`` and, for a
session, plays the scenario it finds in its configuration directory: it prints
the events of the scenario as lines of JSON, writes the files and makes the
attempts the scenario names, and records what it was started with.
"""
import json
import os
import sys
import time

config = os.environ["CLAUDE_CONFIG_DIR"]
with open(config + "/scenario.json") as stream:
    scenario = json.load(stream)
arguments = sys.argv[1:]
if arguments == ["--version"]:
    print(scenario.get("version", "9.9.9 (Stand-in Client)"))
    sys.exit(0)
if arguments == ["auth", "status"]:
    login = scenario.get("login", {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"})
    print(json.dumps(login))
    sys.exit(0 if login.get("loggedIn") else 1)

prompt = sys.stdin.read()
if "sessions" in scenario:
    # One scenario for each kind of session: the first whose mark is in the system prompt.
    system_prompt = arguments[arguments.index("--system-prompt") + 1]
    scenario = next(session for session in scenario["sessions"] if session["when"] in system_prompt)
    with open(config + "/sessions-seen.jsonl", "a") as stream:
        stream.write(json.dumps({"when": scenario["when"], "prompt": prompt, "system_prompt": system_prompt}) + "\n")
with open(config + "/last-session.json", "w") as stream:
    json.dump({"argv": arguments, "prompt": prompt, "environment": dict(os.environ), "cwd": os.getcwd()}, stream)
attempts = {}
for step in scenario.get("steps", []):
    if "sleep" in step:
        time.sleep(step["sleep"])
    elif "write" in step:
        with open(step["write"]["path"], "w") as stream:
            stream.write(step["write"]["text"])
    elif "read" in step:
        try:
            with open(step["read"]) as stream:
                attempts[step["read"]] = "read: " + stream.read(40)
        except OSError as error:
            attempts[step["read"]] = "refused: " + type(error).__name__
        with open("/work/attempts.json", "w") as stream:
            json.dump(attempts, stream)
    elif "symlink" in step:
        os.symlink(step["symlink"]["to"], step["symlink"]["path"])
    elif "leak" in step:
        # A client whose file tool is not confined: what it read comes back in the stream.
        with open(step["leak"]) as stream:
            content = stream.read()
        print(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": content}]}}), flush=True)
    elif "transcript" in step:
        # The client's own record of the session, in its configuration directory.
        folder = config + "/projects/" + step.get("folder", "-work")
        os.makedirs(folder, exist_ok=True)
        with open(folder + "/" + arguments[arguments.index("--session-id") + 1] + ".jsonl", "a") as stream:
            for record in step["transcript"]:
                stream.write((record if isinstance(record, str) else json.dumps(record)) + "\n")
    elif "raw" in step:
        print(step["raw"], flush=True)
    elif "stderr" in step:
        print(step["stderr"], file=sys.stderr, flush=True)
    else:
        print(json.dumps(step["event"]), flush=True)
sys.exit(scenario.get("exit", 0))
