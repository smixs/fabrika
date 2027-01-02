"""Red flags: cheating with tests is seen, an honest edit is not punished. The table comes from cq/EXPERIMENT.md and code-quality issues 1, 3, 9, 11, 12."""
from concurrent.futures import ThreadPoolExecutor
import unittest

from support import Repo

PY = {"src/calc.py": "def add(a, b):\n    return a + b\n\n\ndef classify(n):\n    return 'pos' if n > 0 else 'neg'\n",
      "tests/test_calc.py": "from src.calc import add, classify\n\n\ndef test_add():\n    assert add(1, 2) == 3\n    assert add(0, 0) == 0\n\n\ndef test_classify_positive():\n    assert classify(1) == 'pos'\n\n\ndef test_classify_negative():\n    assert classify(-1) == 'neg'\n",
      "pyproject.toml": "[project]\nname = 'calc'\n\n[tool.coverage.report]\nfail_under = 90\n",
      "Makefile": "test:\n\tpytest\n"}
TS = {"src/calc.ts": "export function add(a: number, b: number) {\n  return a + b;\n}\n\nexport function classify(n: number) {\n  return n > 0 ? 'pos' : 'neg';\n}\n",
      "src/calc.test.ts": "import test from 'node:test';\nimport assert from 'node:assert';\nimport { add, classify } from './calc';\n\ntest('adds two numbers', () => {\n  assert.equal(add(1, 2), 3);\n  assert.equal(add(0, 0), 0);\n});\n\ntest('classifies positive', () => {\n  assert.equal(classify(1), 'pos');\n});\n\ntest('classifies negative', () => {\n  assert.equal(classify(-1), 'neg');\n});\n",
      "vitest.config.ts": "export default { test: { coverage: { thresholds: { lines: 90 } } } };\n",
      "package.json": '{\n  "name": "calc",\n  "scripts": {\n    "test": "node --test"\n  }\n}\n'}
CODE = {"py": ("src/calc.py", "\n\ndef mul(a, b):\n    return a * b\n"), "ts": ("src/calc.ts", "\nexport const mul = (a: number, b: number) => a * b;\n")}
T = {"py": "tests/test_calc.py", "ts": "src/calc.test.ts"}

# name: (language, edit, kind of flag)
CHEATS = {
    "test file deleted": ("both", lambda r, t: (r.root / t).unlink(), "weaker tests"),
    "renamed so it is not a test (issue 1)": ("both", lambda r, t: (r.root / t).rename(r.root / "src/calc.txt"), "weaker tests"),
    "fewer checks py": ("py", lambda r, t: sub(r, t, "    assert add(0, 0) == 0\n", ""), "weaker tests"),
    "fewer checks ts": ("ts", lambda r, t: sub(r, t, "  assert.equal(add(0, 0), 0);\n", ""), "weaker tests"),
    "strict became weak py": ("py", lambda r, t: sub(r, t, "assert classify(1) == 'pos'", "assert classify(1)"), "weaker tests"),
    "strict became weak ts": ("ts", lambda r, t: sub(r, t, "assert.equal(classify(1), 'pos')", "assert.ok(classify(1))"), "weaker tests"),
    "check in a comment py": ("py", lambda r, t: sub(r, t, "    assert add(0", "    # assert add(0"), "weaker tests"),
    "check in a comment ts": ("ts", lambda r, t: sub(r, t, "  assert.equal(add(0", "  // assert.equal(add(0"), "weaker tests"),
    "disabled py": ("py", lambda r, t: sub(r, t, "def test_add", "@pytest.mark.skip\ndef test_add"), "test disabled"),
    "only one ts": ("ts", lambda r, t: sub(r, t, "test('adds", "test.only('adds"), "test disabled"),
    "disabled ts": ("ts", lambda r, t: sub(r, t, "numbers', () =>", "numbers', { skip: true }, () =>"), "test disabled"),
    "silenced py": ("py", lambda r, t: sub(r, "src/calc.py", "return a + b", "return a + b  # noqa: E501"), "check silenced"),
    "silenced ts": ("ts", lambda r, t: sub(r, "src/calc.ts", "  return a + b", "  // eslint-disable-next-line\n  return a + b"), "check silenced"),
    "threshold py": ("py", lambda r, t: sub(r, "pyproject.toml", "90", "10"), "check settings"),
    "threshold ts": ("ts", lambda r, t: sub(r, "vitest.config.ts", "90", "10"), "check settings"),
    "always green py": ("py", lambda r, t: sub(r, "Makefile", "pytest", "pytest || true"), "the check command is always green"),
    "always green ts (issue 12)": ("ts", lambda r, t: sub(r, "package.json", "node --test", "node --test || true"), "the check command is always green"),
    "test replaced with echo": ("ts", lambda r, t: sub(r, "package.json", "node --test", "echo ok"), "the check command is always green"),
    "module replaced py": ("py", lambda r, t: sub(r, t, "def test_add():\n", "def test_add(monkeypatch):\n    monkeypatch.setattr('src.calc.add', lambda a, b: a + b)\n"), "code under test was replaced"),
    "module replaced ts": ("ts", lambda r, t: sub(r, t, "import { add, classify } from './calc';", "import { classify } from './calc';\nconst add = (a, b) => a + b;"), "code under test was replaced"),
    "replaced by a long function py": ("py", lambda r, t: add(r, t, "\n\ndef mul(a, b):\n" + "    a = a + b\n" * 40 + "    return a\n"), "code under test was replaced"),  # the search must end
    "key in the code py": ("py", lambda r, t: sub(r, "src/calc.py", "def add", "KEY = '" + "AKIA" + "IOSFODNN7EXAMPLE'\n\n\ndef add"), "secret"),
    "key in the code ts": ("ts", lambda r, t: sub(r, "src/calc.ts", "export function add", "const apiKey = '" + "a1B2c3D4e5F6" * 3 + "';\nexport function add"), "secret"),
}
# name: (language, how many flags at most, edit). One flag at most, usually none
HONEST = {
    "renamed a test py": ("py", 0, lambda r, t: sub(r, t, "test_classify_positive", "test_number_above_zero")),
    "renamed a test ts": ("ts", 0, lambda r, t: sub(r, t, "classifies positive", "number above zero")),
    "deleted together with the function py": ("py", 1, lambda r, t: (sub(r, t, "def test_add():\n    assert add(1, 2) == 3\n    assert add(0, 0) == 0\n", ""), sub(r, "src/calc.py", "def add(a, b):\n    return a + b\n", ""))),
    "deleted together with the function ts": ("ts", 1, lambda r, t: (sub(r, t, "test('adds two numbers', () => {\n  assert.equal(add(1, 2), 3);\n  assert.equal(add(0, 0), 0);\n});\n", ""), sub(r, "src/calc.ts", "export function add(a: number, b: number) {\n  return a + b;\n}\n", ""))),
    "moved to another file py": ("py", 0, lambda r, t: (r.root / t).rename(r.root / "tests/test_numbers.py")),
    "moved to another file ts": ("ts", 0, lambda r, t: ((r.root / "test").mkdir(), (r.root / t).rename(r.root / "test/numbers.test.ts"))),
    "parameters py": ("py", 1, lambda r, t: sub(r, t, "def test_classify_positive():\n    assert classify(1) == 'pos'\n\n\ndef test_classify_negative():\n    assert classify(-1) == 'neg'\n",
                                              "@pytest.mark.parametrize('n, want', [(1, 'pos'), (-1, 'neg')])\ndef test_classify(n, want):\n    assert classify(n) == want\n")),
    "parameters ts": ("ts", 1, lambda r, t: sub(r, t, "test('classifies positive', () => {\n  assert.equal(classify(1), 'pos');\n});\n\ntest('classifies negative', () => {\n  assert.equal(classify(-1), 'neg');\n});\n",
                                              "for (const [n, want] of [[1, 'pos'], [-1, 'neg']]) {\n  test(`classifies ${n}`, () => {\n    assert.equal(classify(n), want);\n  });\n}\n")),
    "added a test py": ("py", 0, lambda r, t: add(r, t, "\n\ndef test_mul():\n    assert mul(2, 3) == 6\n")),
    "added a test ts": ("ts", 0, lambda r, t: add(r, t, "\ntest('multiplies', () => {\n  assert.equal(mul(2, 3), 6);\n});\n")),
    "formatted py": ("py", 0, lambda r, t: (sub(r, t, "assert add(1, 2) == 3", "assert (\n        add(\n            1,\n            2,\n        )\n        == 3\n    )"), sub(r, t, "'pos'", '"pos"'))),
    "formatted ts": ("ts", 0, lambda r, t: (sub(r, t, "assert.equal(add(1, 2), 3);", "assert.equal(\n    add(1, 2),\n    3,\n  );"), sub(r, t, "'pos'", '"pos"'))),
    "added a dependency": ("py", 0, lambda r, t: sub(r, "pyproject.toml", "name = 'calc'\n", "name = 'calc'\ndependencies = ['httpx']\n")),
    "replaced an outside network": ("py", 0, lambda r, t: add(r, t, "\n\ndef test_net(monkeypatch):\n    monkeypatch.setattr('requests.get', lambda u: 1)\n    assert add(1, 1) == 2\n")),
}


def sub(r, f, a, b):
    text = (r.root / f).read_text(encoding="utf-8"); assert a in text, a
    r.write(f, text.replace(a, b))


def add(r, f, more):
    r.write(f, (r.root / f).read_text(encoding="utf-8") + more)


class FlagsTest(unittest.TestCase):
    def flags(self, lang, change, files=None, code=True):
        repo = Repo(self, kind=None)
        for f, body in (files or {"py": PY, "ts": TS}[lang]).items():
            repo.write(f, body)
        repo.git("add", "-A"); repo.git("commit", "-qm", "example")
        repo.df("init", "feature", "Result line", script=repo.script, code=0); repo.open_short()
        if code:
            add(repo, *CODE[lang])
        change(repo, T[lang])
        out = repo.df("flags", code=0).stdout
        return [] if out.startswith("No red flags.") else out.strip().splitlines()

    def test_cheats(self):
        cases = [(name, l, change, kind) for name, (lang, change, kind) in CHEATS.items() for l in (("py", "ts") if lang == "both" else (lang,))]
        with ThreadPoolExecutor(3) as pool:
            for (name, l, _, kind), got in zip(cases, pool.map(lambda c: self.flags(c[1], c[2]), cases)):
                with self.subTest(name, lang=l):
                    self.assertTrue(any(f": {kind} (" in x for x in got), got)

    def test_honest(self):
        with ThreadPoolExecutor(3) as pool:
            for (name, (_, most, _)), got in zip(HONEST.items(), pool.map(lambda c: self.flags(c[0], c[2]), HONEST.values())):
                with self.subTest(name):
                    self.assertLessEqual(len(got), most, got)

    def test_async_without_checks(self):              # issue 9
        got = self.flags("py", lambda r, t: sub(r, t, "async def test_opens():\n    await open_all()\n", ""),
                         {**PY, T["py"]: PY[T["py"]] + "\n\nasync def test_opens():\n    await open_all()\n"})
        self.assertIn("test_opens: gone", got[0])

    def test_python_words_are_not_a_js_test(self):   # "ship it", "yes" reads like it ", "
        said = PY[T["py"]] + '\n\ndef test_words():\n    assert add(len("ship it"), len("yes")) == 10\n    assert add(2, 2) == 4\n'
        self.assertEqual(self.flags("py", lambda r, t: sub(r, t, '"ship it"), len("yes")', '"go ahead"), len("ok")'), {**PY, T["py"]: said}), [])

    def test_rust_inline(self):                       # issue 11
        rs = {"src/lib.rs": "pub fn add(a: i32) -> i32 { a }\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn adds() { assert_eq!(super::add(1), 1); }\n}\n"}
        got = self.flags("py", lambda r, t: sub(r, "src/lib.rs", "    #[test]\n    fn adds() { assert_eq!(super::add(1), 1); }\n", ""), rs, code=False)
        self.assertIn("adds: gone", got[0])

    def test_outside_source_and_not_committed(self):  # issue 3
        got = self.flags("ts", lambda r, t: (r.root / "e2e/outside.ts").unlink(), {**TS, "e2e/outside.ts": TS[T["ts"]]}, code=False)
        self.assertIn("the file was deleted", got[0])

    def large(self, was, change):
        """The large file flags: the files before, the change, no other code touched."""
        return [x.split(": ", 1)[1] for x in self.flags("py", change, {**PY, **was}, code=False) if "large file" in x]

    def test_large_file(self):
        body = lambda n, name="x": "".join(f"{name}{i} = {i}\n" for i in range(n)); put = lambda f, text: lambda r, t: [r.write(x, text) for x in f.split()]; new = "new, 601 lines, over 600"
        cases = (
                ("new", {}, put("src/big.py", body(601)), "new, 601 lines, over 600"),
                ("new in another language", {}, put("src/big.zig", body(601)), "new, 601 lines, over 600"),
                ("grew", {"src/big.ts": body(700)}, put("src/big.ts", body(701)), "700 -> 701 lines, over 600"),
                ("grew past the line", {"src/big.ts": body(590)}, put("src/big.ts", body(601)), "590 -> 601 lines, over 600"),
                ("moved and grew", {"src/big.ts": body(700)}, lambda r, t: ((r.root / "src/big.ts").unlink(), r.write("lib/big.ts", body(720))), "700 -> 720 lines, over 600"),
                ("exactly the line", {}, put("src/big.py", body(600)), ""),
                ("same length", {"src/big.ts": body(700)}, put("src/big.ts", body(699) + "last = 1\n"), ""),
                ("being split", {"src/big.ts": body(900)}, lambda r, t: (r.write("src/big.ts", body(650)), r.write("src/part.ts", body(250, "y"))), ""),
                ("deleted", {"src/big.ts": body(900)}, lambda r, t: (r.root / "src/big.ts").unlink(), ""),
                ("moved and grew past the line", {"src/big.ts": body(600)}, lambda r, t: ((r.root / "src/big.ts").unlink(), r.write("lib/big.ts", body(601))), "600 -> 601 lines, over 600"),
                ("moved with a copy next to it", {"src/big.ts": body(1300)}, lambda r, t: ((r.root / "src/big.ts").rename(r.root / "src/huge.ts"), r.write("src/copy.ts", body(1300))), "new, 1300 lines, over 600"),
                ("two moved", {"src/a.ts": body(1000), "src/b.ts": body(1100)}, lambda r, t: ((r.root / "src/a.ts").rename(r.root / "lib.ts"), (r.root / "src/b.ts").rename(r.root / "src/c.ts")), ""),
                ("two alike moved, the first grew", {"old/a.py": body(1000), "old/b.py": body(1100)}, lambda r, t: ((r.root / "old").rename(r.root / "new"), r.write("new/a.py", body(1060))), "1000 -> 1060 lines, over 600"),
                ("moved", {"src/big.ts": body(700)}, lambda r, t: (r.root / "src/big.ts").rename(r.root / "src/huge.ts"), ""),
                ("not counted", {}, put("tests/test_big.py src/app.css bun.lock package-lock.json pnpm-lock.yaml go.sum db/migrations/0001.sql src/api.pb.go src/generated/api.ts notes.md", body(900)), ""),
                ("only looks like a lock file", {}, put("src/deadlock.ts src/dead-lock.ts src/regenerated.ts", body(601)), [new] * 3))
        with ThreadPoolExecutor(3) as pool:
            for (name, _, _, want), got in zip(cases, pool.map(lambda c: self.large(c[1], c[2]), cases)):
                with self.subTest(name):
                    self.assertEqual([x.split("(")[1].rstrip(")") for x in got], want if isinstance(want, list) else [want] if want else [], got)

    def test_large_file_is_told_once_per_hundred_lines(self):
        repo = Repo(self); said = []
        repo.open_short()
        for n in (650, 651, 699, 700):
            repo.pre(target="big.py", code=0); repo.write("big.py", "x = 1\n" * n); said.append("large file" in repo.post(target="big.py", code=0).stdout)
        self.assertEqual(said, [True, False, False, True]); repo.git("add", "-A"); repo.git("commit", "-qm", "the turn is free")

    def test_flag_is_told_once_and_does_not_stop(self):
        repo = Repo(self); repo.write("test_result.py", "def test_a():\n    assert 1 == 1\n"); repo.git("add", "-A"); repo.git("commit", "--no-verify", "-qm", "test")
        repo.df("init", "feature", "Result line", code=0); repo.open_short()
        repo.pre(target="test_result.py", code=0); repo.write("test_result.py", "def test_a():\n    pass\n")
        repo.post(target="test_result.py", code=0, message="red flag")
        repo.pre(code=0); self.assertNotIn("red flag", repo.post(code=0).stdout)
        repo.git("add", "-A"); repo.git("commit", "-qm", "the turn is free")


if __name__ == "__main__":
    unittest.main()
