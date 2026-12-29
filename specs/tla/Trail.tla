------------------------------- MODULE Trail --------------------------------
(* След агентов: захват задачи на срок, записи с вопросом, потерянный звонок.

   Действия модели -> код (.df/df):
     Claim(a)    df claim                       (cmd_claim, под замком файла)
     Release(a)  df release                     (cmd_release)
     Tick        идёт время; Die: агент умер
     Start(a)    PreToolUse по файлу задачи     (claim_conflict)
     Finish(a)   PostToolUse: чей захват сейчас (sync)
     Ask         df note --reply                (cmd_note)
     Call        звонок дошёл или потерялся
     Answer(a)   df note --answer               (cmd_note), виден через df next
     Pass        df check                       (open_questions)

   Допущения: одна машина, часы общие; запись под flock неделима; у каждого агента своя рабочая копия.
   Вне модели: две машины (это доска). *)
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

\* Инструмент кончился. Файл уже держит другой: запись не принимаем, она становится долгом.
Finish(x) ==
  /\ x \in busy /\ busy' = busy \ {x}
  /\ badWrite' = (badWrite \/ (MutNoFence /\ \E y \in Agents \ {x}: Holds(y)))
  /\ UNCHANGED <<owner, until, now, alive, asked, answered, heard, passed, badPass>>

Ask ==
  /\ ~asked /\ ~passed /\ "a" \in alive /\ asked' = TRUE /\ \E got \in BOOLEAN: heard' = got
  /\ UNCHANGED <<owner, until, now, alive, busy, badWrite, answered, passed, badPass>>

\* Что видит второй агент в df next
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

\* ------------------------------ Правила ------------------------------
OneOwner           == \A x, y \in Agents: (Holds(x) /\ Holds(y)) => x = y
OnlyOwnerWrites    == ~badWrite
UnansweredVisible  == (asked /\ ~answered) => ENABLED Answer
NoPassWithQuestion == ~badPass
DeadCanBeReplaced  == ("a" \notin alive /\ owner = {"a"} /\ now >= until) => ENABLED Claim("b")
=============================================================================
