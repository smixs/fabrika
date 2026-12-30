"""Run: python3 tests/mutants.py [rules]. One break, one ordinary test."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from support import PYTHON, SOURCE


# A rule, the only replacement in a line, the test that must turn red.
CASES = (
    ("R1", 'if code_cmd and not st["now"]:', "if False:",
     "LockTest.test_write"),
    ("R1", "keep(pr, accepted); debt.update(new)", "keep(pr, accepted)",
     "LockTest.test_python_write_leaves_debt"),
    ("R2", "if code_cmd and my:", "if False:",
     "LockTest.test_debt_blocks_next_write"),
    ("R2", 'bad = set(code) & set(st["debt"])', "bad = set()",
     "LockTest.test_debt_blocks_commit_and_push"),
    ("R12", "if code_cmd and my:", 'if st["debt"]:',
     "PeaceTest.test_peace_with_foreign_debt"),
    ("R12", 'while k == "nl" and ends:', "while False:",
     "PeaceTest.test_peace_with_foreign_debt"),
    ("R3", "if sha(pr.text(f)) != h:", "if False:",
     "LockTest.test_artifact_change_closes_gates"),
    ("R3", 'if not (g and g.get("seal") == seal(g)):', "if not g:",
     "LockTest.test_changed_seal_closes_gates"),
    ("R4", 'if n in (2, 3) and new:', 'if False:',
     "LockTest.test_new_trait_closes_gates"),
    ("R4", "if f in GUARDED or f in old:", "if f in GUARDED:",
     "LockTest.test_files_before_work_are_not_its_code"),
    ("R4", "or not diff <= acts:", "or False:",
     "ModelStubTest.test_model_switch_outside_system"),
    ("R5", 'found = "the program\'s log has no such message"', 'found = ""',
     "LockTest.test_forged_quote"),
    ("R5", 'if o.get("promptSource") in ("sdk", "system") or o.get("isMeta"):', "if False:",
     "LockTest.test_claude_print"),
    ("R6", "    if crit:", "    if False:",
     "LockTest.test_skip_when_money"),
    ("R7", 'if x["by"] != who and (t == rest[0]',
     'if False and (t == rest[0]',
     "TrailTest.test_single_claim"),
    ("R8", "accepted = (fresh - foreign - guarded if", "accepted = (fresh - guarded if",
     "TrailTest.test_foreign_write"),
    ("R9", 'x["n"] in asked or not x.get("reply")', 'False or not x.get("reply")',
     "TrailTest.test_question_visible_without_call"),
    ("R10", 'for x in open_questions(pr, g["work"]["id"])]', 'for x in ()]',
     "TrailTest.test_cannot_pass_with_question"),
    ("R11", 'if c["until"] > time.time()', 'if True',
     "TrailTest.test_replace_dead_owner"),
    ("B", "cur.update({f: base[f] for f in broken if f in base})", "pass",
     "BreakTest.test_neighbour_has_no_debt_and_killed_process_heals"),
    ("B", 'b["t"] = 0; save(p, b); heal_break(pr)', "pass",
     "BreakTest.test_caught"),
    ("B", 'if q.exists() else b"") == bad:', 'if q.exists() else b"") != 0:',
     "BreakTest.test_foreign_edit_over_break_survives"),
    ("D", "if n not in done]", "if False]",
     "PathTest.test_new_project_needs_spec_tasks_and_radius"),
    ("D", "in (w, 2 * w, 3 * w)", "> 0",
     "PathTest.test_screen_needs_shots_and_consent"),
    ("D", 'if "screen" in from_code or', "if",
     "PathTest.test_markup_in_code_asks_for_mock"),
    ("C", 'elif not r["red"] and not fresh:', "elif False:",
     "AcceptTest.test_check_that_never_failed_proves_nothing"),
    ("C", "elif GREEN.search(r[\"cmd\"]):", "elif False:",
     "AcceptTest.test_check_that_never_failed_proves_nothing"),
    ("R", 'any(a.startswith(who + "/") for a in authors):', "False:",
     "AcceptTest.test_session_of_writing_subagent_is_author"),
    ("R", "elif who in authors or", "elif",
     "AcceptTest.test_author_cannot_accept_himself"),
    ("R", "all_=not light)]", "all_=False)]",
     "AcceptTest.test_ci_wants_every_file_accepted"),
    ("R", '"weak": blind or prog in authors.values() or not authors}', '"weak": False}',
     "AcceptTest.test_author_cannot_accept_himself"),
    ("R", "    if keys:", "    if False:",
     "AcceptTest.test_key_stops_commit_until_human"),
    ("S11", 'n = first_closed(pr, g, st["traits"], 10); e =', "n = 0; e =",
     "ShipTest.test_order_word_version_back"),
    ("S11", 'if not yes(w["text"].lower()) else', "if False else",
     "ShipTest.test_order_word_version_back"),
    ("S11", 'raise Stop(back(f"version {ver} did not come up: {bad}", last.get("version", ""), ver))', "pass",
     "ShipTest.test_wrong_version_goes_back_itself"),
    ("S12", 'if not e and r.get("watched", 0) < due:', "if False:",
     "ShipTest.test_order_word_version_back"),
    ("S11", '"ship")[0] if n != 3 and', '"ship")[0] if False and',
     "ReturnTest.test_changed_finish_line_is_checked_again"),
    ("S11", 'threshold(pr) + unanswered(pr, g)', 'threshold(pr)',
     "ReturnTest.test_question_and_new_flag_stop_before_deploy"),
    ("S11", 'if w is not ws[-1] else', "if False else",
     "ReturnTest.test_only_clear_yes_ships"),
    ("S11", 'and w.get("wt") == pr.state_file.name]; w =', "]; w =",
     "ReturnTest.test_word_belongs_to_its_copy"),
    ("S11", "and not (gone and has(gone)):", ":",
     "ReturnTest.test_rollback_tells_truth"),
    ("S11", 'if a == ["back"] and not bad:', 'if a == ["back"]:',
     "ReturnTest.test_rollback_tells_truth"),
    ("R", 'if {"run", "mutant"} & set(a[1:3]):', "if False:",
     "ReturnTest.test_code_written_by_run_has_author"),
    ("R", 'if ci is True else record_run(pr, f"done-{n}", cmd)[0]', 'if ci is True or f"done-{n}" in g["runs"] else record_run(pr, f"done-{n}", cmd)[0]',
     "ReturnTest.test_acceptor_runs_command_himself"),
    ("C", "e and fail(pr, n)", "pass",
     "ReturnTest.test_red_check_takes_permission_back"),
    ("D", 'if n not in done], [f, ".df/06-spec.md"]', "if n not in done], [f]",
     "ReturnTest.test_grown_spec_closes_tasks"),
    ("B", "if heal_break(pr):                     # someone", "if False:  # someone",
     "ReturnTest.test_break_never_leaks_into_next_run"),
    ("S11", "w = ready()", 'w = said(pr, g, " ".join(a), ship_yes, "")',
     "ReturnTest.test_recheck_that_writes_code"),
    ("R5", 'not a secret", quote, re.I) else', 'not a secret", t, re.I) else',
     "ReturnTest.test_not_a_secret_does_not_forgive_debt"),
    ("D", 'if not ci and w.get("t", 0) <', 'if False and w.get("t", 0) <',
     "PathTest.test_screen_needs_shots_and_consent"),
    ("R", 'who = sub if sub and prog == "codex"', 'who = sub if False and prog == "codex"',
     "ReturnTest.test_codex_subagent_is_seen_as_acceptor"),
    ("D", 'elif not agrees(w.get("text", q)) or not agrees(q):', 'elif False:',
     "ReturnTest.test_refused_mock_and_lost_shots"),
    ("S11", "SHIP.fullmatch(c[-1])", "any(map(SHIP.fullmatch, c))",
     "ReturnTest.test_only_clear_yes_ships"),
    ("F", "if z < s or len(b[2]) < len(a[2]):", "if False:",
     "FlagsTest.test_cheats"),
    ("F", 'if head[-1:] != [b"missing"]', "if False",
     "FlagsTest.test_cheats"),
    ("F", "ratio() > 0.6", "ratio() > 1",
     "FlagsTest.test_honest"),
    ("S11", 'for v in (ten, g["gates"].get("9", {}))', "for v in (ten,)",
     "ReturnTest.test_word_before_the_version_it_ships"),
    ("S11", 'int(git(pr.root, "log", "-1", "--format=%ct")) + 1', "0",
     "ReturnTest.test_word_before_commit_when_all_is_skipped"),
    ("S11", 'if seen >= w["t"]:', "if False:",
     "ReturnTest.test_word_a_moment_before_acceptance"),
    ("S11", '"t": old.get("t", time.time())', '"t": time.time()',
     "ReturnTest.test_second_acceptance_of_same_code_keeps_the_word"),
    ("F", "for x in a)) and into", "for x in a))",
     "ReturnTest.test_guarded_files_only_named"),
    ("F", "деньги|\\bсписа", "деньги|списа",
     "ReturnTest.test_words_that_only_look_alike"),
    ("F", '" " in c or "/" in c', "0",
     "ReturnTest.test_words_that_only_look_alike"),
    ('O', '        if g["work"]["type"] == "light":', '        if False:',
     'PathTest.test_ordinary_edit_is_free'),
    ('R17', 'find_traits(d) & CRITICAL', 'set()',
     'PathTest.test_critical_code_needs_acceptance'),
    ('R17', 'code_changes(pr, "--cached"), "--cached")', 'code_changes(pr, "HEAD"), "HEAD")',
     'PathTest.test_commit_is_judged_by_index'),
    ('R17', 'if push else unaccepted(', 'if push or g["work"]["type"] == "new" else unaccepted(',
     'PathTest.test_full_path_needs_acceptance_too'),
    ('R17', 'return {f for f in out if not CRITICAL & set(', 'return {f for f in out if not set() & set(',
     'PathTest.test_old_critical_code_can_be_accepted'),
    ('R17', 'e += [] if ch else [', 'e += [] if True else [',
     'PathTest.test_old_critical_code_can_be_accepted'),
    ('R17', 'if f in named or not', 'if not',
     'PathTest.test_commit_is_judged_by_index'),
    ('R14', 'and since != w["base"]:', 'and False:',
     'PathTest.test_release_takes_all_since_last_one'),
    ('F', '"", bc, flags=re.S)))', '"", "", flags=re.S) + bc))',
     'PathTest.test_test_helper_is_not_a_fake'),
    ('F', 'if n in used or not re.search(', 'if True or not re.search(',
     'PathTest.test_test_helper_is_not_a_fake'),
    ('F', 'if n in used or not re.search(', 'if not re.search(',
     'PathTest.test_test_helper_is_not_a_fake'),
    ('R17', '    if late:', '    if False:',
     'PathTest.test_critical_code_needs_acceptance'),
    ('R17', '{} if old and "10" in old["gates"] else st.get("authors", {})', '{}',
     'PathTest.test_critical_code_needs_acceptance'),
    ('R17', 'if seen.get(f) != sha(text(f)) and (', 'if f not in seen and (',
     'PathTest.test_critical_code_needs_acceptance'),
    ('R17', 'promises(pr, t if g["work"]["type"] == "light" else', 'promises(pr, "" if g["work"]["type"] == "light" else',
     'PathTest.test_critical_code_needs_acceptance'),
    ('R17', 'if x[0] == "!") else', 'if False) else',
     'PathTest.test_human_names_critical_files'),
    ('R17', '{"money"} if f in named else set()', 'set()',
     'PathTest.test_human_names_critical_files'),
    ('R19', 'who = who or blind and me()', 'who = who or None',
     'AnyHarnessTest.test_program_without_hooks'),
    ('R19', 'if in_agent() or not sys.stdin.isatty():', 'if not sys.stdin.isatty():',
     'AnyHarnessTest.test_program_without_hooks'),
    ('R19', '"weak": blind or prog', '"weak": prog',
     'AnyHarnessTest.test_program_without_hooks'),
    ('R18', 'out = cwd, re.findall(r"~?/[\\w.@/-]+", cmd)', 'out = cwd, []',
     'PathTest.test_neighbour_project_is_seen'),
    ('R18', '"~"); out.append(at)', '"~")',
     'PathTest.test_neighbour_project_is_seen'),
    ('R18', '            if lone:', '            if False:',
     'PathTest.test_neighbour_project_is_seen'),
    ('R18', 'if not (pr.shared / "on").exists() and (pr.df', 'if False and (pr.df',
     'PathTest.test_neighbour_project_is_seen'),
    ('O', '["type"] if g["work"]["type"] in TYPES else "feature"', '["type"]',
     'PathTest.test_work_of_old_type_goes_on'),
    ('O', '"base": origin(pr, a[0], ', '"base": origin(pr, "", ',
     'PathTest.test_release_takes_all_since_last_one'),
    ('O', 'and not self.shadow.exists() and not', 'and not',
     'PathTest.test_work_begins_and_ends'),
    ('F', '|(?<!["\'`])\\b(?:x|f)?(?:test', '|\\b(?:x|f)?(?:test',
     'ReturnTest.test_words_that_only_look_alike'),
    ("R20", "h.startswith((c, RU[c]))", "h.startswith(c)", "PathTest.test_russian_papers_open_the_code"),
    ("R20", "|{RU.get(title, title)})", ")", "PathTest.test_russian_papers_open_the_code"),
    ("R20", r'(?!.*(?:\bне\b|" + NOT + "))', r"(?!.*\bне\b)", "PathTest.test_english_review_is_accepted"),
    ("R20", r'|запрещ|" + NOT)', r'|запрещ")', "PathTest.test_english_words_of_human"),
    ("R20", ' and not re.search(r"\\w", FILLER.sub(" ", s))', "", "PathTest.test_only_a_plain_yes_is_consent"),
    ("R20", "['’]t\\b|", "'t\\b|", "PathTest.test_english_review_is_accepted"),
    ("R20", "if re.fullmatch(rf\"(?:(?:да|ок", "if re.search(rf\"(?:(?:да|ок", "PathTest.test_english_refusal_is_never_a_yes"),
    ("R20", '"\\n".join(x for x in c if x not in hit)', '""', "PathTest.test_english_refusal_is_never_a_yes"),
    ("R20", 'GONE.fullmatch(w["text"])', 'GONE.match(w["text"])', "PathTest.test_english_refusal_is_never_a_yes"),
    ("R20", " or len(table(found)) - 1 > len(fs):", ":", "PathTest.test_english_review_is_accepted"),
    ("R20", "[\\s.]*\", found, re.I)", ".*\", found, re.I | re.S)", "PathTest.test_english_review_is_accepted"),
    ("R20", '"\\n".join(found), flags', '"".join(found[:1]), flags', "PathTest.test_english_review_is_accepted"),
    ("R20", 'sha(Path(__file__).read_bytes()) + ', "", "AcceptTest.test_update_from_the_russian_version"),
    ("R20", 'not {q["id"], q["old"]} & set', 'not {q["id"]} & set', "AcceptTest.test_update_from_the_russian_version"),
    ("R20", 'said.get(q["old"], "")', '""', "AcceptTest.test_update_from_the_russian_version"),
    ("R20", """, f"\\tворота {n}\\t«{r['quote']}»")""", ",)", "AcceptTest.test_update_from_the_russian_version"),
    # breaks made at random: the suite of the day let them through
    ("E", 'if w["type"] == "feature" and since', 'if w["type"] == "feature" or since', "EdgesTest.test_only_a_release_counts_from_the_last_release"),
    ("E", 'sorted(news - set(st.get("near") or []))]', 'sorted(news)]', "EdgesTest.test_a_hint_is_said_once"),
    ("E", 'argv[0] in ("help", "-h", "--help")', 'argv[0] not in ("help", "-h", "--help")', "EdgesTest.test_help_is_not_an_error_and_a_typo_is"),
    ("E", 'me() and environment()[0] != "unknown"', 'me() and environment()[0] == "unknown"', "EdgesTest.test_nobody_answers_their_own_question"),
    ("E", 'if prog in seen else ""', 'if prog not in seen else ""', "EdgesTest.test_doctor_says_when_the_hook_fired"),
    ("E", 'if not pr.gates() and git(', 'if not pr.gates() or git(', "EdgesTest.test_undo_without_gates_does_not_ask_for_them"),
    ("E", '.exists() and not git(pr.root, "ls-files", ".df/gates.json"', '.exists() or not git(pr.root, "ls-files", ".df/gates.json"', "EdgesTest.test_deleted_gates_are_not_a_fresh_project"),
    ("E", 'or name == "git" and a[1:2] and', 'or name != "git" and a[1:2] and', "EdgesTest.test_reading_is_not_changing_the_code"),
    ("E", "for m in ok] or [0])", "for m in ok] and [0])", "EdgesTest.test_repeated_break_that_slips_by_is_an_error"),
    ("E", "keep_ = keep_ or [", "keep_ = keep_ and [", "EdgesTest.test_note_numbers_do_not_start_over_with_new_work"),
    ("E", "all(a[i + 1:i + 2] and a[i + 1] in READS", "all(a[i + 1:i + 2] or a[i + 1] in READS", "EdgesTest.test_reading_is_not_changing_the_code"),
    ("E", 'if en in r["trait"].lower() or RU', 'if en not in r["trait"].lower() or RU', "EdgesTest.test_a_rule_covers_only_its_own_trait"),
    ("E", 'if not human and any(was[f] != "ok"', 'if not human or any(was[f] != "ok"', "LockTest.test_stash_keeps_owner"),
    ("E", 'git(top, "rev-parse", "--verify", "HEAD", ok=True)', 'git(top, "rev-parse", "HEAD", ok=True)', "EdgesTest.test_a_folder_without_commits_gets_one_step_and_nothing_else"),
)

if os.name == "nt":                            # these tests are skipped on the other systems
    CASES += (
        ("R1", "stamp = lambda s: s.st_mtime_ns if WIN else", "stamp = lambda s: s.st_ctime_ns if WIN else",
         "WindowsTest.test_edit_of_the_same_length_is_seen"),
        ("R1", '.replace(os.sep, "/")', "", "WindowsTest.test_paths_of_git_bash_and_powershell"),
        ("R1", '"Monitor", "PowerShell")', '"Monitor")', "WindowsTest.test_paths_of_git_bash_and_powershell"),
        ("R2", "*/WindowsApps/*) p=python;;", "*/WindowsApps/*) p=python3;;", "WindowsTest.test_hooks_without_real_python3"),
        ("B", "WaitForSingleObject(h, 0) == 258", "WaitForSingleObject(h, 0) == 0", "WindowsTest.test_live_break_is_not_interrupted"),
        ("B", ', git(pr.root, "hash-object", "--path", f, "--", str(box / f), ok=True))', ",)", "WindowsTest.test_undo_with_autocrlf"),
        ("R18", r'r"\1:/", x) if WIN else x', r'r"\1:/", x) if False else x', "WindowsTest.test_paths_of_git_bash_and_powershell"),
    )


def run(test, script):
    return subprocess.run(
        [PYTHON, "-m", "unittest", {"Fla": "test_flags.", "Bre": "test_break.", "Pat": "test_path.", "Acc": "test_accept.", "Any": "test_accept.", "Shi": "test_ship.", "Ret": "test_return.", "Win": "test_windows.", "Edg": "test_edges."}.get(test[:3], "test_lock.") + test],
        cwd=Path(__file__).resolve().parent,
        env={**os.environ, "DF_TEST_BIN": str(script)},
        capture_output=True, encoding="utf-8", timeout=60,
    )


def check(case, source, folder):
    number, (rule, old, new, test) = case
    baseline = run(test, SOURCE)
    if baseline.returncode or not re.search(r"(?m)^OK$", baseline.stderr):
        return "The original test did not pass", baseline.stdout + baseline.stderr
    if source.count(old) != 1 or old == new or "\n" in old.strip("\n"):
        return "The replacement does not change exactly one line", ""
    broken = source.replace(old, new, 1)
    mutant = Path(folder) / f"df-{number}"
    compile(broken, str(mutant), "exec")
    mutant.write_text(broken, encoding="utf-8")
    done = run(test, mutant)
    if done.returncode == 1 and f"FAIL: {test.split('.')[-1]} " in done.stderr and re.search(r"FAILED \(failures=\d+\)", done.stderr):
        return "Caught", ""
    return "Missed", done.stdout + done.stderr


def main():
    source = SOURCE.read_text(encoding="utf-8")
    missed = 0
    print("| # | Rule | Test | Result |\n|---|---|---|---|", flush=True)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=3) as pool:
        cases = [(n, c) for n, c in enumerate(CASES, 1) if len(sys.argv) < 2 or c[0] in sys.argv[1:]]
        for (number, (rule, _, _, test)), (result, detail) in zip(cases, pool.map(lambda c: check(c, source, tmp), cases)):
            missed += result != "Caught"
            print(f"| {number} | {rule} | {test} | {result} |", flush=True)
            if detail:
                print(detail, file=sys.stderr)
    return int(bool(missed))


if __name__ == "__main__":
    raise SystemExit(main())
