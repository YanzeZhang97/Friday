# Running the learning loop from a clone

This is the operator's guide to a **campaign**: the Actor, Proposer and Curator learning loop over a sequence of
tasks, starting with an empty shared library. It continues `deploy/README.md` (install, services, checks). Everything
here goes through one entry point:

    deploy/friday campaign help

The loop itself is the frozen framework's (`friday_agent`, version 0.47.0): what a role is told, what is checked, what
is run, how a run is scored and what enters the library are decided there and nowhere in this folder. What this folder
adds is the operator's part, which until round 40 lived in scripts on one machine: making the run state, registering
an experiment, and taking the host's steps in the right order.

## What you supply, and what the repository gives

| You supply | Where it goes |
|---|---|
| An installed system (`deploy/friday install`, `doctor`) and, for real runs, the three services | `deploy/README.md` |
| Model access: the model client (`claude`) on the path of the settings (`FRIDAY_EXTRA_PATH`), logged in to its own configuration directory (`FRIDAY_CLAUDE_CONFIG_DIR`); `bwrap` for the role sandboxes | outside Git; never read by these tools |
| The weights of SAM3 | `deploy/README.md`, "Weights" |
| The evaluator's two host-side files | `campaign init --evaluator DIR`; below |
| The experiment's configuration and its authorization | `<campaign>/experiment.yaml`, `campaign authorize`; below |

| The repository gives | File |
|---|---|
| The entry point and its commands | `deploy/friday`, `deploy/lib/campaign.sh` |
| The run state of a new campaign, its ledger entries | `deploy/host/campaign_init.py` |
| The empty library and the registration of a sequence | `deploy/host/register.py`, `deploy/campaign.example.yaml` |
| The host's sheet of a task (things, goal, what it places, starts) | `deploy/host/sheet.py` |
| The simulator's adapter behind a Proposer's scene request | `deploy/host/scene_world_pool.py` |
| A look-only reset | `deploy/host/look.py` |
| The operator's steps, one at a time | `deploy/host/operate.py` |
| An addendum when the host's logic changes | `deploy/host/addendum.py` |
| The CPU acceptance of all of it, with its stand-ins | `deploy/checks/accept_loop.py`, `standin.py`, `make_loop_fixture.py` |

Nothing of a campaign is written into the checkout. A campaign lives in one directory you name
(`FRIDAY_CAMPAIGN_DIR`, in `deploy/config.env` or in the environment), outside the repository; `init` refuses a
directory inside it, and the framework refuses a run root inside it.

    <campaign>/campaign.json      what `init` did, with which checkout and framework
    <campaign>/experiment.yaml    your configuration of the experiment
    <campaign>/ledger.jsonl       the usage ledger (appended to by the framework alone)
    <campaign>/run-root/          host_only/, public/, workspaces/
    <campaign>/tools/             the two launchers a batch of runs calls, and what they print
    <campaign>/logs/              what the steps, the sessions and the batches printed
    <campaign>/operator.json      what was started and is not taken yet

## The evaluator's two host-side files

A run root needs two small files that are the host's and are not in the repository, because their values may reach
no role: `handling_reference.v4.json` (the registered reference of the evaluator, evaluation version 8) and
`motion_reference.json` (the episode runner refuses a development episode on a run root without it). Their digests
are pinned (`deploy/pins/pins.env`, `PIN_EVALUATOR_REFERENCE_SHA256`, `PIN_MOTION_REFERENCE_SHA256`), and `init`
checks both. They are the files rounds 35 to 40 and the reference episode ran with. Where to take them from:

- a machine that holds the unpacked reference: `<FRIDAY_REFERENCE_DIR>/<name>/root/host_only/`;
- the fixture of the CPU acceptance: its folder `evaluator/`;
- UIC: the run root of round 40.

Whether these two files should instead be versioned in the repository is an open question for the user: see "Open
decisions".

## Starting a campaign

    export FRIDAY_CAMPAIGN_DIR=$HOME/friday-campaigns/e41        # or in deploy/config.env

    deploy/friday campaign init --evaluator DIR --by "who"
    $EDITOR $FRIDAY_CAMPAIGN_DIR/experiment.yaml                 # from deploy/campaign.example.yaml
    deploy/friday campaign authorize --by "who" --note "where the user's authorization is recorded"
    deploy/friday campaign register show                         # what would be registered; nothing is written
    deploy/friday campaign register library                      # the empty library, version L0
    deploy/friday campaign register write                        # the registration of the sequence; once

`init` starts from nothing. It reads no earlier ledger, no registration of an earlier round, no run root and no
reference archive. It wants a framework tree that is a registered frozen version (the fingerprint of
`deploy/pins/pins.env`); `--rehearsal` makes a campaign on another tree and says so in its record.

`experiment.yaml` holds what the registration script of round 40 held in its own text: the tag and the number of the
experiment, who registers, where its authorization is recorded, the pool and the number of tasks, the versions of
the cycle's and the Actor's harness, the seeds of the draw (three numbers, or a text file whose SHA-256 gives them),
the development seeds, the limits of a task, the estimates and allowances of a session, and which public tools
nothing answers on this host. The template's numbers are the terms of round 40 and no authorization.

`register` reads three places and no other: that file, the framework that runs (its pool, its registered dimensions
of a comparison, its quality principles, the names of its public tools) and this campaign's own run state. The first
task is not chosen there: the first `campaign do` opens the sequence and draws it by the framework's rule
(`friday_agent.sequence.first_task`) from the registered seeds. Every later task is chosen by a session that is given
the library and the instructions that are left; its reasons stay on the host.

## The loop, one step at a time

    deploy/friday campaign status      # where things stand, and what is due
    deploy/friday campaign do          # take the step that is due, when it is a CPU step of the host

What is due is always the framework's word: the state of the sequence and the next step of the cycle of the task
that runs. `do` takes exactly one step and then returns. It never starts a model session, an episode or a rendering:
when one of those is due it says which, and you start it yourself.

    deploy/friday campaign looks   [--launch]            # resets and renderings on the GPU; no service
    deploy/friday campaign runs    [--launch] [--detach] # a batch of episodes: the GPU and the three services
    deploy/friday campaign session [--launch]            # a session of a role: the model client

Each of the three does nothing without `--launch` but say what it would start. After a launch, `campaign do` takes
the result (the hand-over, the runs, the looks). Nothing loops by itself.

    deploy/friday campaign close                         # the cycle the driver has stopped, and the boundary after its task

`do` closes no cycle. When the driver says `stop` it gives a reason, and some reasons are no end of a task: the host
refused a step, a candidate awaits the user's approval, no session is left or affordable. `close` is the operator's
step once the reason is read; a closed cycle is not opened again.

| The framework says | `campaign do` | Then you |
|---|---|---|
| the sequence is not open | opens it and draws the first task | |
| a task is next and has no sheet | writes the host's sheet and registers its development cases (CPU, the benchmark's own environment) | |
| the looks at its starts are not on record | nothing | `looks --launch` |
| a task is next, with sheet and looks | registers its cycle by the framework's rule and opens it | |
| a session of a role | prepares its isolated workspace | `session --launch`, then `do` takes the hand-over |
| a batch of runs | writes the script of the batch | `runs --launch`, then `do` takes the runs |
| a look at a scene the host made | names it | `looks --launch`, then `do` takes it |
| the host's decision, a recheck, a retest, the Curator's checks | `settle`, `recheck_plan`, `retest_plan`, `checks_plan` | |
| the cycle has stopped, with a reason | nothing: it tells the reason | read it; `campaign close` closes the cycle and puts the boundary after the task |
| the boundary is on record | prepares the session that chooses the next task | `session --launch`, then `do` |

What reaches a role is the framework's decision at each of these steps. A hand-over the framework's static check
refuses is corrected in a session the driver calls next; a run that does not meet the registered outcome goes back to
the Actor with its public record and the evaluator's word about both principles; the results of a Curator's checks
go back to the Curator; the Curator decides what to put forward, the host decides by its registered rule what enters
the library, and the next task's Actor is given every callable entry with the evidence it has and decides what to
use.

A session of the model costs tokens of the account the registration names. **Tell the user before a session, a
batch or a service is started**, as the project's notice rule asks. An episode or a check of a frozen arm runs from
the frozen copy of the framework version its frozen record names (`FRIDAY_FROZEN_TREES`).

The pieces `do` is made of can be called by themselves: `campaign seq STEP`, `campaign step STEP`,
`campaign sheet show|write ID`, `campaign look ...`, `campaign dev ...`, `campaign score RUN PLACED_FILE`,
`campaign print dev|score|step`.

### A relative scene request

A Proposer asks for a scene in words: a thing, a relation (`left_of`, `right_of`, `in_front_of`, `behind`, `on`,
`between`), a reference and, where it applies, `near` or `apart`. It gives no coordinate. When the host takes such a
proposal it sets the scene up in the benchmark's own simulator through `deploy/host/scene_world_pool.py`: the
registered start is restored for its seed, the thing is lowered to its first contact at each distance of the
registered ladder in turn, the scene is left to come to rest, and the framework reads from the adapter's account
whether it can stand behind it. A scene that stands is saved (`host_only/scenes/*.npy`) and registered as a
development case with the digest of that file, so that every later run restores the same state. A scene that does not
stand is told to the role in one coarse sentence; the places tried and the reasons stay in the cycle's directory on
the host.

To see what the host would make of a request, outside any session:

    deploy/friday campaign scene START request.json
    # request.json: {"place": "<a movable thing>", "relation": "in_front_of", "of": "<a reference>", "distance": "near"}

It uses the framework's own functions and the same adapter, writes nothing, and makes the scene twice to show that
the state is the same. Exit 0: feasible; 2: no request, or not feasible. What it prints is the host's.

### When the host's logic changes

A registration holds the digest of the host's logic: the framework's sources, the files of `deploy/` that drive a
campaign (`deploy/host/places.py` lists them), the two launchers and the adapter, each with its path. A step that
changes anything is refused once that digest is another one. `campaign addendum write "what changed, at whose word"`
names the new digest beside every open registration; it adds no term. Moving the checkout or the campaign's
directory changes the digest too.

## What the frozen framework fixes

These are rules of frozen 0.47.0 that a new campaign meets. None of them is changed here.

1. **One campaign configuration.** `friday_agent.campaign.validate_campaign` accepts a configuration only when it
   equals the approved W0 configuration in every value, and every entry point loads `friday_agent/configs/
   campaign-w0.yaml`. A new campaign therefore cannot have a configuration of its own: no name, no cumulative
   allowance, no account, no round and no window but the ones that file names. `campaign init` opens a **new, empty
   ledger of that configuration**: its first line names the W0 campaign and its allowance.
2. **Rounds in order, and none after the last.** A fresh ledger allows eight hours of development from its first
   reset or session. A longer window is a round of the configuration, and the ledger authorizes rounds "once, and
   it is the next one" (`UsageLedger.authorize_development_round`). To reach the round the three-task loops ran in
   (336 hours and 240 development episodes from its first reset or Actor session), `campaign authorize` enters every
   earlier round as not run on this ledger, which the ledger's own rule allows, and then authorizes that one. No
   round follows it: an experiment that needs more hours or more episodes than that cannot continue on this version.
3. **Accounts by name.** A scoped account can be registered only when the configuration names it. The one account
   without a token ceiling is the account of the three-task pilots, bounded by its numbers of tasks, revisions,
   questions and candidates. A ceiling of a new experiment's own cannot be registered or enforced; `experiment.yaml`
   records one, and the registration carries it, as a number the operator holds to.
4. **Who registered.** The framework's command line gives no way to say who operates: the registration of a task's
   cycle and the sequence's log say "Agent B (operator)" whoever runs them. The files `init`, `register` and
   `sheet` write say who did (`by`).
5. **Addresses.** The script of a batch asks the ports 8114, 8116 and 8118 on 127.0.0.1 before every run, and the
   episode runner asks PyRoki at a constant address (`deploy/lib/dev_entry.py` gives it another one). The three
   services of a campaign listen where they did in round 40.

See "Open decisions" for what is recommended.

## CPU acceptance of the loop

    deploy/friday accept-loop --fixture DIR [--must-not-contain PATH ...] [--keep]

One command, on the CPU, with no model, no service and no GPU. It makes a scratch campaign from nothing under
`FRIDAY_STATE_DIR/accept-loop/` and takes it through `deploy/friday campaign ...` as an operator would: the run
state, the registered draw, the sheet, a first program, the run that fails and its way back to the Actor, the
revision and the freeze, a relative scene request through `campaign scene` and as a Proposer's paired test, the
Curator's hand-over and the released library, the boundary, the choice of the next task, and the workspace of the
second task's fresh Actor with that library in it. It prints one line for each check and one line at the end:

    accept-loop: PASS: N checks, 0 failed; ...

Three things are stood in for, and `deploy/checks/standin.py` says what each is: the **model sessions** (a
hand-over written where a session would leave one), the **simulator's runs with the three services** (a recorded run
of the fixture under the name the driver planned, with the host's recorded evaluation of it) and the **looks** (the
fixture's recorded look). Every record a stand-in leaves says that it is one. Real, on the CPU: the entry point,
every step of the host, the framework's checks of every hand-over, the benchmark's simulator behind the sheet and
the scene request, the ledger and the library.

**The fixture** is a folder of records of one task of an earlier sequence, about 40 MB, kept outside Git because it
holds the host's side of two runs. `SHA256SUMS` inside lists every file; the acceptance checks them first. It is
made from a run root by `deploy/checks/make_loop_fixture.py`. The one made at UIC from round 40 is
`friday-loop-fixture-p40a-t33`.

`--must-not-contain PATH ...` names places nothing the walk writes may mention: another checkout, an old run root,
a tools folder of another machine.

A PASS does not show: a real session of any role; a real episode, a real look, or the evaluator scoring a record
made on this machine (`deploy/friday reference run` shows those for one known episode); the Curator's active
verification (an adapted copy, matched runs, the results returned to the Curator, a repair, a retest, a recheck) and
the one session of the Proposer a Curator may ask for; a counterexample found by a Proposer's trial; a second
question that is asked; a third task. The commands for those steps are the same ones (`do`, `session`, `runs`); they
follow how round 40 was operated by hand and are not exercised by this acceptance.

## Verifying a commit on another machine

    git fetch && git checkout <commit>
    deploy/friday doctor
    deploy/friday accept-cpu                               # the framework and the reference, as before
    deploy/friday accept-loop --fixture <the fixture folder>

On GCP the evaluator's two files are also in the unpacked reference, should a campaign be made by hand:
`deploy/friday campaign init --evaluator "$FRIDAY_REFERENCE_DIR/<name>/root/host_only"`.

## Open decisions

For the user. Nothing below is implemented or assumed.

1. **A campaign configuration of its own** (rules 1 to 3 above). Recommended for the next framework version: let
   `validate_campaign` accept a second form beside W0, a configuration that names its own campaign, allowance,
   accounts and rounds and is checked for form, loaded from a file the operator names (`--campaign`, which the
   episode commands already take and the cycle's and the sequence's command lines do not), with W0's own file held
   to its approved values as now. Until then a new experiment can run only as a new ledger of the W0 configuration
   on the terms of the three-task pilots, as `campaign authorize` writes them.
2. **The evaluator's two files**: host-side with pinned digests (as here), or versioned in the repository.
3. **Who operates** (rule 4) and **the service addresses** (rule 5): small changes of the next framework version.
