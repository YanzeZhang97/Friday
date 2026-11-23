# Lessons (session 0021)

1. **A gate that reads a fresh frame needs its verdict in the first lines of the account.**
   - **Rule.** When a fallback hangs on a perception gate, the account must name that gate's verdict first, in a few words. Whatever reads the account may cut it.
   - **Applies when** a decision depends on several gates and the record keeps only an account text.
   - **Evidence.** Drawer 0231/0238/0239: the digest cut the reason at "de...". I could rule out every gate but one only by comparing with 0223/0214 from the same starts.
   - **Refuted by** a run whose failure the account's first 300 characters still do not explain.
2. **When the framework adds the check I asked for, put the check before my own evidence, and keep my evidence as the last resort.**
   - **Rule.** Order the fallbacks so that a planner's answer about the very path comes first (`check_motion`), and my own cell counts come only after that answer is missing.
   - **Applies when** an unchecked fallback exists and a checked one becomes available.
   - **Evidence.** The footprint-gated descent worked 5 times (drawer 0214/0223, bottle 0217/0235/0240) and stopped 3 times (0231/0238/0239).
   - **Refuted by** `motion_check` rows that are `unknown` exactly where `motion_plan` rows were.
3. **Stop asking a request that no record shows answered.**
   - **Rule.** A request variant that was never answered in any record is replaced by a different request, not repeated.
   - **Evidence.** A45: `absent: 1` with the bottle carried was never validated, in 8 more runs.
   - **Refuted by** one validated `absent: 1` carried request.
4. **Name the fallback's preconditions as one function, and call it from every fallback.**
   - **Rule.** Whether an unchecked motion may follow a checked one (no cancel, no short end, no refused check) is one predicate (`unchecked_allowed`) shared by all fallbacks.
   - **Applies when** two fallbacks evolved separately.
   - **Evidence.** The retrace (0019) never looked at a cancel; the place descent (0020) did.
   - **Refuted by** a fallback row after a cancel in a run of this hand-over.
5. **Pairs of runs from the same start under two hand-overs separate the program from the service** (kept from 0020).
   - **Evidence.** 0222/0223: 0019 `held`, 0020 placed. 0230/0231: both `held`, so the 0020 gate failed there.
