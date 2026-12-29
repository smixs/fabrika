"""Запуск: python3 tests/mutants.py [правила]. Одна поломка, один обычный тест."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from support import PYTHON, SOURCE


# Правило, единственная замена в строке, тест, который должен покраснеть.
CASES = (
    ("П1", 'if code_cmd and not st["now"]:', "if False:",
     "LockTest.test_write"),
    ("П1", "keep(pr, accepted); debt.update(new)", "keep(pr, accepted)",
     "LockTest.test_python_write_leaves_debt"),
    ("П2", "if code_cmd and my:", "if False:",
     "LockTest.test_debt_blocks_next_write"),
    ("П2", 'bad = set(code) & set(st["debt"])', "bad = set()",
     "LockTest.test_debt_blocks_commit_and_push"),
    ("П12", "if code_cmd and my:", 'if st["debt"]:',
     "PeaceTest.test_peace_with_foreign_debt"),
    ("П12", 'while k == "nl" and ends:', "while False:",
     "PeaceTest.test_peace_with_foreign_debt"),
    ("П3", "if sha(pr.text(f)) != h:", "if False:",
     "LockTest.test_artifact_change_closes_gates"),
    ("П3", 'if not (g and g.get("seal") == seal(g)):', "if not g:",
     "LockTest.test_changed_seal_closes_gates"),
    ("П4", 'if n in (2, 3) and new:', 'if False:',
     "LockTest.test_new_trait_closes_gates"),
    ("П4", "if f in GUARDED or f in old:", "if f in GUARDED:",
     "LockTest.test_files_before_work_are_not_its_code"),
    ("П4", "or not diff <= acts:", "or False:",
     "ModelStubTest.test_model_switch_outside_system"),
    ("П5", 'found = "в журнале программы такого сообщения нет"', 'found = ""',
     "LockTest.test_forged_quote"),
    ("П5", 'if o.get("promptSource") in ("sdk", "system") or o.get("isMeta"):', "if False:",
     "LockTest.test_claude_print"),
    ("П6", "    if crit:", "    if False:",
     "LockTest.test_skip_when_money"),
    ("П7", 'if x["by"] != who and (t == rest[0]',
     'if False and (t == rest[0]',
     "TrailTest.test_single_claim"),
    ("П8", "accepted = (fresh - foreign - guarded if", "accepted = (fresh - guarded if",
     "TrailTest.test_foreign_write"),
    ("П9", 'x["n"] in asked or not x.get("reply")', 'False or not x.get("reply")',
     "TrailTest.test_question_visible_without_call"),
    ("П10", 'for x in open_questions(pr, g["work"]["id"])]', 'for x in ()]',
     "TrailTest.test_cannot_pass_with_question"),
    ("П11", 'if c["until"] > time.time()', 'if True',
     "TrailTest.test_replace_dead_owner"),
    ("В", "cur.update({f: base[f] for f in broken if f in base})", "pass",
     "BreakTest.test_neighbour_has_no_debt_and_killed_process_heals"),
    ("В", 'b["t"] = 0; save(p, b); heal_break(pr)', "pass",
     "BreakTest.test_caught"),
    ("В", 'if q.exists() else b"") == bad:', 'if q.exists() else b"") != 0:',
     "BreakTest.test_foreign_edit_over_break_survives"),
    ("Д", "if n not in done]", "if False]",
     "PathTest.test_new_project_needs_spec_tasks_and_radius"),
    ("Д", "in (w, 2 * w, 3 * w)", "> 0",
     "PathTest.test_screen_needs_shots_and_consent"),
    ("Д", 'if "screen" in from_code or', "if",
     "PathTest.test_markup_in_code_asks_for_mock"),
    ("К", 'elif not r["red"] and not fresh:', "elif False:",
     "AcceptTest.test_check_that_never_failed_proves_nothing"),
    ("К", "elif GREEN.search(r[\"cmd\"]):", "elif False:",
     "AcceptTest.test_check_that_never_failed_proves_nothing"),
    ("П", 'any(a.startswith(who + "/") for a in authors):', "False:",
     "AcceptTest.test_session_of_writing_subagent_is_author"),
    ("П", "elif who in authors or", "elif",
     "AcceptTest.test_author_cannot_accept_himself"),
    ("П", "all_=not light)]", "all_=False)]",
     "AcceptTest.test_ci_wants_every_file_accepted"),
    ("П", '"weak": blind or prog in authors.values() or not authors}', '"weak": False}',
     "AcceptTest.test_author_cannot_accept_himself"),
    ("П", "    if keys:", "    if False:",
     "AcceptTest.test_key_stops_commit_until_human"),
    ("В11", 'n = first_closed(pr, g, st["traits"], 10); e =', "n = 0; e =",
     "ShipTest.test_order_word_version_back"),
    ("В11", 'if not yes(w["text"].lower()) else', "if False else",
     "ShipTest.test_order_word_version_back"),
    ("В11", 'raise Stop(back(f"версия {ver} не вышла: {bad}", last.get("version", ""), ver))', "pass",
     "ShipTest.test_wrong_version_goes_back_itself"),
    ("В12", 'if not e and r.get("watched", 0) < due:', "if False:",
     "ShipTest.test_order_word_version_back"),
    ("В11", '"ship")[0] if n != 3 and', '"ship")[0] if False and',
     "ReturnTest.test_changed_finish_line_is_checked_again"),
    ("В11", 'threshold(pr) + unanswered(pr, g)', 'threshold(pr)',
     "ReturnTest.test_question_and_new_flag_stop_before_deploy"),
    ("В11", 'if w is not ws[-1] else', "if False else",
     "ReturnTest.test_only_clear_yes_ships"),
    ("В11", 'and w.get("wt") == pr.state_file.name]; w =', "]; w =",
     "ReturnTest.test_word_belongs_to_its_copy"),
    ("В11", "and not (gone and has(gone)):", ":",
     "ReturnTest.test_rollback_tells_truth"),
    ("В11", 'if a == ["back"] and not bad:', 'if a == ["back"]:',
     "ReturnTest.test_rollback_tells_truth"),
    ("П", 'if {"run", "mutant"} & set(a[1:3]):', "if False:",
     "ReturnTest.test_code_written_by_run_has_author"),
    ("П", 'if ci is True else record_run(pr, f"done-{n}", cmd)[0]', 'if ci is True or f"done-{n}" in g["runs"] else record_run(pr, f"done-{n}", cmd)[0]',
     "ReturnTest.test_acceptor_runs_command_himself"),
    ("К", "e and fail(pr, n)", "pass",
     "ReturnTest.test_red_check_takes_permission_back"),
    ("Д", 'if n not in done], [f, ".df/06-spec.md"]', "if n not in done], [f]",
     "ReturnTest.test_grown_spec_closes_tasks"),
    ("В", 'if heal_break(pr):                     # чужая', 'if False:  # чужая',
     "ReturnTest.test_break_never_leaks_into_next_run"),
    ("В11", "w = ready()", 'w = said(pr, g, " ".join(a), ship_yes, "")',
     "ReturnTest.test_recheck_that_writes_code"),
    ("П5", 'not a secret", quote, re.I) else', 'not a secret", t, re.I) else',
     "ReturnTest.test_not_a_secret_does_not_forgive_debt"),
    ("Д", 'if not ci and w.get("t", 0) <', 'if False and w.get("t", 0) <',
     "PathTest.test_screen_needs_shots_and_consent"),
    ("П", 'who = sub if sub and prog == "codex"', 'who = sub if False and prog == "codex"',
     "ReturnTest.test_codex_subagent_is_seen_as_acceptor"),
    ("Д", 'elif not agrees(w.get("text", q)) or not agrees(q):', 'elif False:',
     "ReturnTest.test_refused_mock_and_lost_shots"),
    ("В11", "SHIP.fullmatch(c[-1])", "any(map(SHIP.fullmatch, c))",
     "ReturnTest.test_only_clear_yes_ships"),
    ("Ф", "if z < s or len(b[2]) < len(a[2]):", "if False:",
     "FlagsTest.test_cheats"),
    ("Ф", 'if head[-1:] != [b"missing"]', "if False",
     "FlagsTest.test_cheats"),
    ("Ф", "ratio() > 0.6", "ratio() > 1",
     "FlagsTest.test_honest"),
    ("В11", 'for v in (ten, g["gates"].get("9", {}))', "for v in (ten,)",
     "ReturnTest.test_word_before_the_version_it_ships"),
    ("В11", 'int(git(pr.root, "log", "-1", "--format=%ct")) + 1', "0",
     "ReturnTest.test_word_before_commit_when_all_is_skipped"),
    ("В11", 'if seen >= w["t"]:', "if False:",
     "ReturnTest.test_word_a_moment_before_acceptance"),
    ("В11", '"t": old.get("t", time.time())', '"t": time.time()',
     "ReturnTest.test_second_acceptance_of_same_code_keeps_the_word"),
    ("Ф", "for x in a)) and into", "for x in a))",
     "ReturnTest.test_guarded_files_only_named"),
    ("Ф", "деньги|\\bсписа", "деньги|списа",
     "ReturnTest.test_words_that_only_look_alike"),
    ("Ф", '" " in c or "/" in c', "0",
     "ReturnTest.test_words_that_only_look_alike"),
    ('О', '        if g["work"]["type"] == "light":', '        if False:',
     'PathTest.test_ordinary_edit_is_free'),
    ('П17', 'find_traits(d) & CRITICAL', 'set()',
     'PathTest.test_critical_code_needs_acceptance'),
    ('П17', 'code_changes(pr, "--cached"), "--cached")', 'code_changes(pr, "HEAD"), "HEAD")',
     'PathTest.test_commit_is_judged_by_index'),
    ('П17', 'if push else unaccepted(', 'if push or g["work"]["type"] == "new" else unaccepted(',
     'PathTest.test_full_path_needs_acceptance_too'),
    ('П17', 'return {f for f in out if not CRITICAL & set(', 'return {f for f in out if not set() & set(',
     'PathTest.test_old_critical_code_can_be_accepted'),
    ('П17', 'e += [] if ch else [', 'e += [] if True else [',
     'PathTest.test_old_critical_code_can_be_accepted'),
    ('П17', 'if f in named or not', 'if not',
     'PathTest.test_commit_is_judged_by_index'),
    ('П14', 'and since != w["base"]:', 'and False:',
     'PathTest.test_release_takes_all_since_last_one'),
    ('Ф', '"", bc, flags=re.S)))', '"", "", flags=re.S) + bc))',
     'PathTest.test_test_helper_is_not_a_fake'),
    ('Ф', 'if n in used or not re.search(', 'if True or not re.search(',
     'PathTest.test_test_helper_is_not_a_fake'),
    ('Ф', 'if n in used or not re.search(', 'if not re.search(',
     'PathTest.test_test_helper_is_not_a_fake'),
    ('П17', '    if late:', '    if False:',
     'PathTest.test_critical_code_needs_acceptance'),
    ('П17', '{} if old and "10" in old["gates"] else st.get("authors", {})', '{}',
     'PathTest.test_critical_code_needs_acceptance'),
    ('П17', 'if seen.get(f) != sha(text(f)) and (', 'if f not in seen and (',
     'PathTest.test_critical_code_needs_acceptance'),
    ('П17', 'promises(pr, t if g["work"]["type"] == "light" else', 'promises(pr, "" if g["work"]["type"] == "light" else',
     'PathTest.test_critical_code_needs_acceptance'),
    ('П17', 'if x[0] == "!") else', 'if False) else',
     'PathTest.test_human_names_critical_files'),
    ('П17', '{"money"} if f in named else set()', 'set()',
     'PathTest.test_human_names_critical_files'),
    ('П19', 'who = who or blind and me()', 'who = who or None',
     'AnyHarnessTest.test_program_without_hooks'),
    ('П19', 'if in_agent() or not sys.stdin.isatty():', 'if not sys.stdin.isatty():',
     'AnyHarnessTest.test_program_without_hooks'),
    ('П19', '"weak": blind or prog', '"weak": prog',
     'AnyHarnessTest.test_program_without_hooks'),
    ('П18', 'out = cwd, re.findall(r"~?/[\\w.@/-]+", cmd)', 'out = cwd, []',
     'PathTest.test_neighbour_project_is_seen'),
    ('П18', '"~")); out.append(at)', '"~"))',
     'PathTest.test_neighbour_project_is_seen'),
    ('П18', '            if lone:', '            if False:',
     'PathTest.test_neighbour_project_is_seen'),
    ('П18', 'if not (pr.shared / "on").exists() and (pr.df', 'if False and (pr.df',
     'PathTest.test_neighbour_project_is_seen'),
    ('О', '["type"] if g["work"]["type"] in TYPE_RU else "feature"', '["type"]',
     'PathTest.test_work_of_old_type_goes_on'),
    ('О', '"base": origin(pr, a[0], ', '"base": origin(pr, "", ',
     'PathTest.test_release_takes_all_since_last_one'),
    ('О', 'and not self.shadow.exists() and not', 'and not',
     'PathTest.test_work_begins_and_ends'),
    ('Ф', '|(?<!["\'`])\\b(?:x|f)?(?:test', '|\\b(?:x|f)?(?:test',
     'ReturnTest.test_words_that_only_look_alike'),
    ("П20", "h.startswith((c, EN[c]))", "h.startswith(c)", "PathTest.test_english_papers_open_the_code"),
    ("П20", "|{EN.get(title, title)})", ")", "PathTest.test_english_papers_open_the_code"),
    ("П20", r'(?!.*(?:\bне\b|" + NOT + "))', r"(?!.*\bне\b)", "PathTest.test_english_review_is_accepted"),
    ("П20", r'|запрещ|" + NOT)', r'|запрещ")', "PathTest.test_english_words_of_human"),
    ("П20", ' and not re.search(r"\\w", FILLER.sub(" ", s))', "", "PathTest.test_only_a_plain_yes_is_consent"),
    ("П20", "['’]t\\b|", "'t\\b|", "PathTest.test_english_review_is_accepted"),
    ("П20", "if re.fullmatch(rf\"(?:(?:да|ок", "if re.search(rf\"(?:(?:да|ок", "PathTest.test_english_refusal_is_never_a_yes"),
    ("П20", '"\\n".join(x for x in c if x not in hit)', '""', "PathTest.test_english_refusal_is_never_a_yes"),
    ("П20", 'GONE.fullmatch(w["text"])', 'GONE.match(w["text"])', "PathTest.test_english_refusal_is_never_a_yes"),
    ("П20", " or len(table(found)) - 1 > len(fs):", ":", "PathTest.test_english_review_is_accepted"),
    ("П20", "[\\s.]*\", found, re.I)", ".*\", found, re.I | re.S)", "PathTest.test_english_review_is_accepted"),
    ("П20", '"\\n".join(found), flags', '"".join(found[:1]), flags', "PathTest.test_english_review_is_accepted"),
)


def run(test, script):
    return subprocess.run(
        [PYTHON, "-m", "unittest", {"Fla": "test_flags.", "Bre": "test_break.", "Pat": "test_path.", "Acc": "test_accept.", "Any": "test_accept.", "Shi": "test_ship.", "Ret": "test_return."}.get(test[:3], "test_lock.") + test],
        cwd=Path(__file__).resolve().parent,
        env={**os.environ, "DF_TEST_BIN": str(script)},
        capture_output=True, text=True, timeout=60,
    )


def check(case, source, folder):
    number, (rule, old, new, test) = case
    baseline = run(test, SOURCE)
    if baseline.returncode or not re.search(r"(?m)^OK$", baseline.stderr):
        return "Исходный тест не прошёл", baseline.stdout + baseline.stderr
    if source.count(old) != 1 or old == new or "\n" in old.strip("\n"):
        return "Замена не меняет ровно одну строку", ""
    broken = source.replace(old, new, 1)
    mutant = Path(folder) / f"df-{number}"
    compile(broken, str(mutant), "exec")
    mutant.write_text(broken, encoding="utf-8")
    done = run(test, mutant)
    if done.returncode == 1 and f"FAIL: {test.split('.')[-1]} " in done.stderr and re.search(r"FAILED \(failures=\d+\)", done.stderr):
        return "Поймана", ""
    return "Пропущена", done.stdout + done.stderr


def main():
    source = SOURCE.read_text(encoding="utf-8")
    missed = 0
    print("| № | Правило | Тест | Результат |\n|---|---|---|---|", flush=True)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=3) as pool:
        cases = [(n, c) for n, c in enumerate(CASES, 1) if len(sys.argv) < 2 or c[0] in sys.argv[1:]]
        for (number, (rule, _, _, test)), (result, detail) in zip(cases, pool.map(lambda c: check(c, source, tmp), cases)):
            missed += result != "Поймана"
            print(f"| {number} | {rule} | {test} | {result} |", flush=True)
            if detail:
                print(detail, file=sys.stderr)
    return int(bool(missed))


if __name__ == "__main__":
    raise SystemExit(main())
