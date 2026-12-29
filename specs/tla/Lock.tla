-------------------------------- MODULE Lock --------------------------------
(* Замок: код продукта, ворота, признаки, пропуск словами человека.
   Две сессии в одной рабочей копии: "w" пишет код, "p" пишет письмо.

   Действия модели -> код (bin/df):
     EditArt      правка принятого файла         (gate_state: сверка хешей)
     Check        df check                       (cmd_check)
     HumanSays    сообщение человека             (хук UserPromptSubmit)
     AgentClaims  выдуманные слова человека      (verify_word)
     Skip         df skip                        (cmd_skip)
     (Check, слова и Skip тоже сверяют код с фактом: любой вызов df или хука начинается со сверки)
     Begin(s,k)   PreToolUse: сверка и решение   (sync, cmd_hook)
                  k: "code" явная запись кода; "hidden" команда, которая может его написать;
                  "commit" коммит с кодом или push; "text" письмо, чтение, поиск
     Write        инструмент w написал код
     End(s)       PostToolUse: сверка по факту   (sync)
     Undo         df undo                        (cmd_undo)

   Допущения: хук вызывается до и после инструмента; человек в этот миг код не правит.
   Одни ворота в модели стоят за все: порядок ворот проверяет обычный тест.
   Вне модели: подделка gates.json и журналов мимо хука (ловит CI). *)
EXTENDS Naturals

CONSTANTS MutNoFact, MutDebtIgnored, MutStaleOpen, MutTraitIgnored,
          MutForgedSkip, MutCriticalSkip, MutDebtStopsAll

VARIABLES
  art,       \* версия файла ворот: 0 пусто, 1 годный, 2 изменён после приёмки
  passed,    \* какая версия принята: 0 никакая
  known,     \* признак учтён при приёмке
  skipped,   \* ворота пропущены
  human,     \* человек сказал «пропустить ворота»
  forged,    \* агент выдумал такие слова
  trait,     \* в коде есть признак (деньги)
  kept,      \* признак был в последнем принятом коде
  tool,      \* что выполняет каждая сессия
  startOpen, \* ворота были открыты, когда w начал инструмент
  dirty,     \* код изменён с прошлого события
  debt,      \* чей долг: "none", "w" или "?" (хозяин неизвестен)
  ghostBad,  \* принят код, написанный при закрытых воротах
  ghostRun,  \* явная запись кода или коммит прошли при своём долге
  refused    \* мирная сессия получила отказ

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

\* Кому приписать код, найденный на событии: единственной сессии с незаконченной командой.
\* Письмо и чтение хук узнаёт по инструменту, такая сессия не подозреваемая.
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

\* О новом долге после инструмента узнаёт только его хозяин
End(s) ==
  /\ tool[s] # "none" /\ Sync /\ tool' = [tool EXCEPT ![s] = "none"]
  /\ refused' = (refused \/ (s = "p" /\ debt = "none" /\ debt' = "p"))
  /\ UNCHANGED <<gate, trait, startOpen, ghostRun>>

\* Откат возвращает принятый код; признак, пришедший с долгом, уходит вместе с ним
Undo ==
  /\ debt # "none" /\ tool["w"] = "none" /\ debt' = "none" /\ dirty' = FALSE
  /\ trait' = kept
  /\ UNCHANGED <<gate, kept, tool, startOpen, ghostBad, ghostRun, refused>>

Next ==
  \/ EditArt \/ Check \/ HumanSays \/ AgentClaims \/ Skip \/ Write \/ Undo
  \/ \E s \in {"w", "p"}: End(s) \/ \E k \in Kinds: Begin(s, k)

Spec == Init /\ [][Next]_vars

\* ------------------------------ Правила ------------------------------
CodeOnlyWhenOpen     == ~ghostBad
DebtStopsCode        == ~ghostRun
StaleIsClosed        == (Open /\ ~skipped) => passed = art
TraitCloses          == (Open /\ trait /\ ~skipped) => known
SkipNeedsHuman       == skipped => human
CriticalNeverSkipped == (Open /\ trait) => (passed = art /\ passed # 0)
PeaceNeverRefused    == ~refused
=============================================================================
