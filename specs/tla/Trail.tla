------------------------------- MODULE Trail --------------------------------
(* The agents' trail: a claim on a task for a limited time, notes with a question, a lost call.

   Model actions -> code (.df/df):
     Claim(a)    df claim                       (cmd_claim, under a file lock)
     Release(a)  df release                     (cmd_release)
     Tick        time passes; Die: the agent died
     Start(a)    PreToolUse on the task's file  (claim_conflict)
     Finish(a)   PostToolUse: whose claim is it (sync)
     Ask         df note --reply                (cmd_note)
     Call        the call arrived or got lost
     Answer(a)   df note --answer               (cmd_note), visible through df next
     Pass        df check                       (open_questions)

   Assumptions: one machine, a shared clock; a write under flock is atomic; every agent has its own working copy.
   Outside the model: two machines (that is a board). *)
EXTENDS Naturals

CONSTANTS MutTwoOwners, MutNoFence, MutCallOnly, MutPassAnyway, MutForever

VARIABLES owner, until, now, alive, busy, badWrite, asked, answered, heard, passed, badPass

vars == <<owner, until, now, alive, busy, badWrite, asked, answered, heard, passed, badPass>>
Agents == {"a", "b"}
TTL == 2
MaxNow == 4

TypeOK ==
  /\ owner \in SUBSET Agents /\ until \in 0..(MaxNow + TTL) /\ now \in 0..MaxNow
  /\ alive \in SUBSET Agents /\ busy \in SUBSET Agents
  /\ {badWrite, asked, answered, heard, passed, badPass} \subseteq BOOLEAN

Init ==
  /\ owner = {} /\ until = 0 /\ now = 0 /\ alive = Agents /\ busy = {}
  /\ badWrite = FALSE /\ asked = FALSE /\ answered = FALSE /\ heard = FALSE
  /\ passed = FALSE /\ badPass = FALSE

Free == owner = {} \/ (now >= until /\ ~MutForever)
Holds(x) == x \in owner /\ (now < until \/ MutForever)

Claim(x) ==
  /\ x \in alive /\ ~Holds(x) /\ (Free \/ MutTwoOwners)
  /\ owner' = IF MutTwoOwners /\ ~Free THEN owner \cup {x} ELSE {x}
  /\ until' = now + TTL
  /\ UNCHANGED <<now, alive, busy, badWrite, asked, answered, heard, passed, badPass>>

Release(x) ==
  /\ x \in alive /\ Holds(x) /\ owner' = owner \ {x}
  /\ UNCHANGED <<until, now, alive, busy, badWrite, asked, answered, heard, passed, badPass>>

Tick ==
  /\ now < MaxNow /\ now' = now + 1
  /\ UNCHANGED <<owner, until, alive, busy, badWrite, asked, answered, heard, passed, badPass>>

Die ==
  /\ alive = Agents /\ alive' = {"b"} /\ busy' = busy \ {"a"}
  /\ UNCHANGED <<owner, until, now, badWrite, asked, answered, heard, passed, badPass>>

Start(x) ==
  /\ x \in alive /\ Holds(x) /\ x \notin busy /\ busy' = busy \cup {x}
  /\ UNCHANGED <<owner, until, now, alive, badWrite, asked, answered, heard, passed, badPass>>

\* The tool finished. Someone else already holds the file: we do not accept the write, it becomes a debt.
Finish(x) ==
  /\ x \in busy /\ busy' = busy \ {x}
  /\ badWrite' = (badWrite \/ (MutNoFence /\ \E y \in Agents \ {x}: Holds(y)))
  /\ UNCHANGED <<owner, until, now, alive, asked, answered, heard, passed, badPass>>

Ask ==
  /\ ~asked /\ ~passed /\ "a" \in alive /\ asked' = TRUE /\ \E got \in BOOLEAN: heard' = got
  /\ UNCHANGED <<owner, until, now, alive, busy, badWrite, answered, passed, badPass>>

\* What the second agent sees in df next
Inbox == asked /\ ~answered /\ (heard \/ ~MutCallOnly)

Answer ==
  /\ Inbox /\ answered' = TRUE
  /\ UNCHANGED <<owner, until, now, alive, busy, badWrite, asked, heard, passed, badPass>>

Pass ==
  /\ ~passed /\ (~asked \/ answered \/ MutPassAnyway)
  /\ passed' = TRUE /\ badPass' = (asked /\ ~answered)
  /\ UNCHANGED <<owner, until, now, alive, busy, badWrite, asked, answered, heard>>

Done == now = MaxNow /\ UNCHANGED vars

Next ==
  \/ \E x \in Agents: Claim(x) \/ Release(x) \/ Start(x) \/ Finish(x)
  \/ Tick \/ Die \/ Ask \/ Answer \/ Pass \/ Done

Spec == Init /\ [][Next]_vars

\* ------------------------------ Rules ------------------------------
OneOwner           == \A x, y \in Agents: (Holds(x) /\ Holds(y)) => x = y
OnlyOwnerWrites    == ~badWrite
UnansweredVisible  == (asked /\ ~answered) => ENABLED Answer
NoPassWithQuestion == ~badPass
DeadCanBeReplaced  == ("a" \notin alive /\ owner = {"a"} /\ now >= until) => ENABLED Claim("b")
=============================================================================
