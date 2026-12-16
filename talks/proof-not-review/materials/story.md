# The story of the talk (our own example and plan)

## The bug we use as the example
We asked the agent to add a retry for when the warehouse load times out. Tests passed and we merged.
The ETL job sends last night's batch to the warehouse. The warehouse is slow, but not dead.
The timer rings and the job sends a retry. Both writes land, so every row is in the table twice.
Tests check the paths someone thought of. The double load is on a path nobody thought of.

## How the check works
Write the rule in one sentence: a batch is never loaded twice.
The agent writes a model: a short file of the job's steps, next to the code.
A model checker walks every path of the model. Many paths end in the same state, and it checks each state once.
When a path breaks the rule, the checker hands back that path, step by step.
The fix is an idempotency key: every load carries a batch_id, and the warehouse skips a batch_id it already has.

## How a proof works
A proof shows the rule holds at the start, and that every step keeps it holding, whichever step and in whatever order. So it holds on every path, of any length.

## What changed
The agent now writes the model and the proof. You don't need to know TLA+ or Lean; you need to read one rule.

## The ask
Pick the one promise in your service that would hurt most to break, write it as one sentence, and send it to me this month.
I will pilot this with 2 or 3 teams, and turn what works into our own verify skill for Copilot and Claude Code.
