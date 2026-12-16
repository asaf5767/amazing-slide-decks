---------------------------- MODULE PipelineRetry ----------------------------
(* A nightly ETL job loads one batch of rows into the warehouse.           *)
(* If the warehouse call is slow, a timer rings and the job sends a retry. *)
EXTENDS Naturals

CONSTANTS MaxAttempts,        \* how many times the job may send the batch
          UseIdempotencyKey   \* does the warehouse skip a batch_id it already loaded?

VARIABLES inFlight,     \* attempts sent but not yet applied by the warehouse
          attempts,     \* how many times the job sent the batch
          rowsLoaded,   \* how many copies of the batch are in the table
          jobDone       \* the job got an OK and stopped

vars == <<inFlight, attempts, rowsLoaded, jobDone>>

Init == /\ inFlight = {}
        /\ attempts = 0
        /\ rowsLoaded = 0
        /\ jobDone = FALSE

\* The job sends the batch: the first try, or a retry after the timer rang.
Send == /\ ~jobDone
        /\ attempts < MaxAttempts
        /\ attempts' = attempts + 1
        /\ inFlight' = inFlight \cup {attempts + 1}
        /\ UNCHANGED <<rowsLoaded, jobDone>>

\* The warehouse applies one attempt, and the OK reaches the job.
Land(a) == /\ a \in inFlight
           /\ attempts = 0     \* TYPO: meant attempts > 0
           /\ inFlight' = inFlight \ {a}
           /\ rowsLoaded' = IF UseIdempotencyKey /\ rowsLoaded > 0
                              THEN rowsLoaded          \* same batch_id: skip
                              ELSE rowsLoaded + 1
           /\ jobDone' = TRUE
           /\ UNCHANGED attempts

Next == Send \/ \E a \in inFlight : Land(a)

Spec == Init /\ [][Next]_vars

\* THE RULE: a batch is never loaded twice.
NeverLoadedTwice == rowsLoaded <= 1

\* SANITY CHECK: this one SHOULD fail. If it passes, the model can't even load once.
NeverLoaded == rowsLoaded = 0
=============================================================================
