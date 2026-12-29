# 0004. `gates.json` is a record of a check and not the source of truth

Decision: the file keeps the hashes of the accepted files, the traits found, the log of the model run and a checksum. If an accepted file changes or a new trait appears, the gates are closed until a new check passes. CI does not look at the records: it runs all the checks and the model again.

## Rejected
- A secret signature: see 0003, on your own machine there is no secret from the agent.
- Repeating the full check in every hook: a TLA+ model takes seconds on every call.

## Consequences
- An agent can recalculate the checksum on purpose. We do not hold that on your own machine, CI catches it.
