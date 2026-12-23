# The kit whose log keeps copies: what differs from the kit, and why it is admitted

The kit a campaign's programs have under `actor.kit_log: copies` (`friday_one/methods/actor.py`). It is the kit of
`friday_one/kit` with another `telemetry.py`; every other file is taken from there, by the digest listed here, and its
lines of admission are those of `friday_one/kit/ADMISSION.md`.

**Why.** The kit's log of 1.0 keeps the object it is given, answers whether it was kept and hands its entries out. So a
function that writes a note and one that reads it act on each other, and the identity of a claim
(`friday_one/forms.py`) has to take every function that writes a note for part of every claim that does. Here a note is
a copy, `kit_note` answers nothing and a program may not name the log: what a function notes is seen by code that calls
`kit_notes` and by no other. The rule of the identity that rests on it names these texts by their digest
(`forms.KIT_LOGS_KEPT_APART`; a test holds the two together).

## telemetry.py — the program's own record
- `KIT_NOTES`, `KIT_NOTES_LIMIT`, `kit_note`, `kit_notes`: as in the kit; (3) `200`, the bound of the record. `KIT_NOTES` is reserved: a program that names it is refused when it is checked, a library draft reads it as a name nothing gives.
- `kit_plain`: (1) "a fact is plain data" (the skill-model page); (2) the same copy written again; (3) `8`, the depth to which a value is copied (deeper it is kept as its text).
- `kit_conclude`: as in the kit.
