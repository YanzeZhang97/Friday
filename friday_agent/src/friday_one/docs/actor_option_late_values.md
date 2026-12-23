**What a search can read.** A search executes nothing. The functions it calls see the facts of the moment: observed ones,
and those the steps before in the sequence predict. A value your `execute` writes into the module is there only after
that step ran, and `history` holds executed steps only. Every step after the first is provisional: after each executed
step the planner observes, searches again and binds the next step anew. So where a skill uses a value that only an
earlier step measures, its generator still returns a candidate on the predicted facts, with a role or a parameter that
names the value, and its `execute` reads the value, checks it, and returns `failed` with its evidence when it is missing.
