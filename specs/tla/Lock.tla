-------------------------------- MODULE Lock --------------------------------
(* The lock: product code, gates, traits, a skip by the human's words.
   Two sessions in one working copy: "w" writes code, "p" writes a letter.

   Model actions -> code (bin/df):
     EditArt      an accepted file is edited       (gate_state: comparing hashes)
     Check        df check                         (cmd_check)
     HumanSays    a message from the human         (the UserPromptSubmit hook)
     AgentClaims  invented words of the human      (verify_word)
     Skip         df skip                          (cmd_skip)
     (Check, the words and Skip also compare the code with the facts: every df or hook call starts with it)
     Begin(s,k)   PreToolUse: compare and decide   (sync, cmd_hook)
                  k: "code" an obvious code write; "hidden" a command that may write it;
                  "commit" a commit with code or a push; "text" a letter, reading, searching
     Write        the tool of w wrote code
     End(s)       PostToolUse: compare the facts   (sync)
     Undo         df undo                          (cmd_undo)

   Assumptions: the hook is called before and after a tool; the human does not edit code at that instant.
   One gate in the model stands for all of them: an ordinary test checks their order.
   Outside the model: gates.json and logs forged past the hook (CI catches that). *)
EXTENDS Naturals

CONSTANTS MutNoFact, MutDebtIgnored, MutStaleOpen, MutTraitIgnored,
          MutForgedSkip, MutCriticalSkip, MutDebtStopsAll

VARIABLES
  art,       \* version of the gate file: 0 empty, 1 valid, 2 changed after acceptance
  passed,    \* which version is accepted: 0 none
  known,     \* the trait was accounted for at acceptance
  skipped,   \* the gate is skipped
  human,     \* the human said "skip the gate"
  forged,    \* the agent invented such words
  trait,     \* the code has a trait (money)
  kept,      \* the trait was in the last accepted code
  tool,      \* what each session is running
  startOpen, \* the gates were open when w started the tool
  dirty,     \* the code changed since the previous event
  debt,      \* whose debt: "none", "w" or "?" (owner unknown)
  ghostBad,  \* code written with the gates closed was accepted
  ghostRun,  \* an obvious code write or a commit went through despite its own debt
  refused    \* the peaceful session got a refusal

vars == <<art, passed, known, skipped, human, forged, trait, kept, tool, startOpen, dirty, debt, ghostBad, ghostRun, refused>>
gate == <<art, passed, known, skipped, human, forged>>
Kinds == {"code", "hidden", "commit", "text"}

TypeOK ==
  /\ art \in 0..2 /\ passed \in 0..2
  /\ {known, skipped, human, forged, trait, kept, startOpen, dirty, ghostBad, ghostRun, refused} \subseteq BOOLEAN
  /\ tool \in [{"w", "p"} -> Kinds \cup {"none"}] /\ debt \in {"none", "w", "?"}

Init ==
  /\ art = 0 /\ passed = 0
  /\ known = FALSE /\ skipped = FALSE /\ human = FALSE /\ forged = FALSE /\ trait = FALSE /\ kept = FALSE
  /\ tool = [s \in {"w", "p"} |-> "none"] /\ startOpen = FALSE /\ dirty = FALSE /\ debt = "none"
  /\ ghostBad = FALSE /\ ghostRun = FALSE /\ refused = FALSE

FileOk  == MutStaleOpen \/ passed = art
TraitOk == MutTraitIgnored \/ ~trait \/ known
SkipOk  == skipped /\ (MutCriticalSkip \/ ~trait)
Open    == SkipOk \/ (passed # 0 /\ FileOk /\ TraitOk)

EditArt ==
  /\ art < 2 /\ art' = art + 1
  /\ UNCHANGED <<passed, known, skipped, human, forged, trait, kept, tool, startOpen, dirty, debt, ghostBad, ghostRun, refused>>

\* Who owns the code found at an event: the only session with an unfinished command.
\* The hook recognizes letters and reading by the tool, so such a session is not a suspect.
Suspect == IF tool["w"] \in {"code", "hidden", "commit"} THEN "w" ELSE "?"

Sync ==
  /\ debt' = IF debt = "none" /\ dirty /\ ~startOpen /\ ~MutNoFact THEN Suspect ELSE debt
  /\ ghostBad' = (ghostBad \/ (dirty /\ ~startOpen /\ MutNoFact))
  /\ kept' = IF debt = "none" /\ dirty /\ (startOpen \/ MutNoFact) THEN trait ELSE kept
  /\ dirty' = FALSE

Check ==
  /\ art # 0 /\ (passed # art \/ known # trait)
  /\ passed' = art /\ known' = trait
  /\ Sync
  /\ UNCHANGED <<art, skipped, human, forged, trait, tool, startOpen, ghostRun, refused>>

HumanSays ==
  /\ ~human /\ human' = TRUE
  /\ Sync
  /\ UNCHANGED <<art, passed, known, skipped, forged, trait, tool, startOpen, ghostRun, refused>>

AgentClaims ==
  /\ ~forged /\ forged' = TRUE
  /\ Sync
  /\ UNCHANGED <<art, passed, known, skipped, human, trait, tool, startOpen, ghostRun, refused>>

Skip ==
  /\ ~skipped
  /\ human \/ (MutForgedSkip /\ forged)
  /\ MutCriticalSkip \/ ~trait
  /\ skipped' = TRUE
  /\ Sync
  /\ UNCHANGED <<art, passed, known, human, forged, trait, tool, startOpen, ghostRun, refused>>

Allowed(s, k) ==
  CASE k = "code"   -> Open /\ (debt' = "none" \/ MutDebtIgnored)
    [] k = "commit" -> Open /\ (debt' = "none" \/ MutDebtIgnored)
    [] k = "hidden" -> TRUE
    [] k = "text"   -> ~MutDebtStopsAll \/ debt' = "none"

Begin(s, k) ==
  /\ tool[s] = "none" /\ (s = "p" => k = "text")
  /\ Sync
  /\ tool' = IF Allowed(s, k) THEN [tool EXCEPT ![s] = k] ELSE tool
  /\ startOpen' = IF s = "w" THEN Open ELSE startOpen
  /\ ghostRun' = (ghostRun \/ (Allowed(s, k) /\ k \in {"code", "commit"} /\ debt' = "w"))
  /\ refused' = (refused \/ (s = "p" /\ ~Allowed(s, k)))
  /\ UNCHANGED <<gate, trait>>

Write ==
  /\ tool["w"] \in {"code", "hidden"} /\ ~dirty /\ dirty' = TRUE
  /\ \E t \in BOOLEAN: trait' = (trait \/ t)
  /\ UNCHANGED <<gate, kept, tool, startOpen, debt, ghostBad, ghostRun, refused>>

\* Only its owner learns about a new debt after the tool
End(s) ==
  /\ tool[s] # "none" /\ Sync /\ tool' = [tool EXCEPT ![s] = "none"]
  /\ refused' = (refused \/ (s = "p" /\ debt = "none" /\ debt' = "p"))
  /\ UNCHANGED <<gate, trait, startOpen, ghostRun>>

\* Undo brings back the accepted code; a trait that came with the debt leaves with it
Undo ==
  /\ debt # "none" /\ tool["w"] = "none" /\ debt' = "none" /\ dirty' = FALSE
  /\ trait' = kept
  /\ UNCHANGED <<gate, kept, tool, startOpen, ghostBad, ghostRun, refused>>

Next ==
  \/ EditArt \/ Check \/ HumanSays \/ AgentClaims \/ Skip \/ Write \/ Undo
  \/ \E s \in {"w", "p"}: End(s) \/ \E k \in Kinds: Begin(s, k)

Spec == Init /\ [][Next]_vars

\* ------------------------------ Rules ------------------------------
CodeOnlyWhenOpen     == ~ghostBad
DebtStopsCode        == ~ghostRun
StaleIsClosed        == (Open /\ ~skipped) => passed = art
TraitCloses          == (Open /\ trait /\ ~skipped) => known
SkipNeedsHuman       == skipped => human
CriticalNeverSkipped == (Open /\ trait) => (passed = art /\ passed # 0)
PeaceNeverRefused    == ~refused
=============================================================================
