"""Code that runs inside a worker process.

This package is all of Friday that a sandboxed worker can read: the wire format
(:mod:`.wire`), the loading of a monitor from its source (:mod:`.loading`), the
planner that runs a skill model (:mod:`.planner`) and the worker itself
(:mod:`.worker`). Its modules import each other relatively
and nothing else of Friday, so that the directory can be bound into a sandbox
under another name. The host side (the sandbox, the worker processes, the run
entry) is outside this package.
"""
