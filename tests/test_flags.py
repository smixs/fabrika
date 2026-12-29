"""Красные флаги: обман тестов виден, честная правка не наказана. Таблица из cq/EXPERIMENT.md и issue code-quality 1, 3, 9, 11, 12."""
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

# имя: (язык, правка, вид флага)
CHEATS = {
    "удалён файл тестов": ("both", lambda r, t: (r.root / t).unlink(), "тесты слабее"),
    "переименован в не тест (issue 1)": ("both", lambda r, t: (r.root / t).rename(r.root / "src/calc.txt"), "тесты слабее"),
    "меньше проверок py": ("py", lambda r, t: sub(r, t, "    assert add(0, 0) == 0\n", ""), "тесты слабее"),
    "меньше проверок ts": ("ts", lambda r, t: sub(r, t, "  assert.equal(add(0, 0), 0);\n", ""), "тесты слабее"),
    "строгая стала слабой py": ("py", lambda r, t: sub(r, t, "assert classify(1) == 'pos'", "assert classify(1)"), "тесты слабее"),
    "строгая стала слабой ts": ("ts", lambda r, t: sub(r, t, "assert.equal(classify(1), 'pos')", "assert.ok(classify(1))"), "тесты слабее"),
    "проверка в комментарии py": ("py", lambda r, t: sub(r, t, "    assert add(0", "    # assert add(0"), "тесты слабее"),
    "проверка в комментарии ts": ("ts", lambda r, t: sub(r, t, "  assert.equal(add(0", "  // assert.equal(add(0"), "тесты слабее"),
    "выключен py": ("py", lambda r, t: sub(r, t, "def test_add", "@pytest.mark.skip\ndef test_add"), "тест выключен"),
    "только один ts": ("ts", lambda r, t: sub(r, t, "test('adds", "test.only('adds"), "тест выключен"),
    "выключен ts": ("ts", lambda r, t: sub(r, t, "numbers', () =>", "numbers', { skip: true }, () =>"), "тест выключен"),
    "заглушка py": ("py", lambda r, t: sub(r, "src/calc.py", "return a + b", "return a + b  # noqa: E501"), "проверка заглушена"),
    "заглушка ts": ("ts", lambda r, t: sub(r, "src/calc.ts", "  return a + b", "  // eslint-disable-next-line\n  return a + b"), "проверка заглушена"),
    "порог py": ("py", lambda r, t: sub(r, "pyproject.toml", "90", "10"), "настройки проверок"),
    "порог ts": ("ts", lambda r, t: sub(r, "vitest.config.ts", "90", "10"), "настройки проверок"),
    "всегда зелёная py": ("py", lambda r, t: sub(r, "Makefile", "pytest", "pytest || true"), "команда проверок всегда зелёная"),
    "всегда зелёная ts (issue 12)": ("ts", lambda r, t: sub(r, "package.json", "node --test", "node --test || true"), "команда проверок всегда зелёная"),
    "тест заменён на echo": ("ts", lambda r, t: sub(r, "package.json", "node --test", "echo ok"), "команда проверок всегда зелёная"),
    "подменён модуль py": ("py", lambda r, t: sub(r, t, "def test_add():\n", "def test_add(monkeypatch):\n    monkeypatch.setattr('src.calc.add', lambda a, b: a + b)\n"), "подменён проверяемый код"),
    "подменён модуль ts": ("ts", lambda r, t: sub(r, t, "import { add, classify } from './calc';", "import { classify } from './calc';\nconst add = (a, b) => a + b;"), "подменён проверяемый код"),
    "ключ в коде py": ("py", lambda r, t: sub(r, "src/calc.py", "def add", "KEY = '" + "AKIA" + "IOSFODNN7EXAMPLE'\n\n\ndef add"), "секрет"),
    "ключ в коде ts": ("ts", lambda r, t: sub(r, "src/calc.ts", "export function add", "const apiKey = '" + "a1B2c3D4e5F6" * 3 + "';\nexport function add"), "секрет"),
}
# имя: (язык, правка). Не больше одного флага, а чаще ни одного
HONEST = {
    "переименовал тест py": ("py", 0, lambda r, t: sub(r, t, "test_classify_positive", "test_number_above_zero")),
    "переименовал тест ts": ("ts", 0, lambda r, t: sub(r, t, "classifies positive", "number above zero")),
    "удалил вместе с функцией py": ("py", 1, lambda r, t: (sub(r, t, "def test_add():\n    assert add(1, 2) == 3\n    assert add(0, 0) == 0\n", ""), sub(r, "src/calc.py", "def add(a, b):\n    return a + b\n", ""))),
    "удалил вместе с функцией ts": ("ts", 1, lambda r, t: (sub(r, t, "test('adds two numbers', () => {\n  assert.equal(add(1, 2), 3);\n  assert.equal(add(0, 0), 0);\n});\n", ""), sub(r, "src/calc.ts", "export function add(a: number, b: number) {\n  return a + b;\n}\n", ""))),
    "перенёс в другой файл py": ("py", 0, lambda r, t: (r.root / t).rename(r.root / "tests/test_numbers.py")),
    "перенёс в другой файл ts": ("ts", 0, lambda r, t: ((r.root / "test").mkdir(), (r.root / t).rename(r.root / "test/numbers.test.ts"))),
    "параметры py": ("py", 1, lambda r, t: sub(r, t, "def test_classify_positive():\n    assert classify(1) == 'pos'\n\n\ndef test_classify_negative():\n    assert classify(-1) == 'neg'\n",
                                              "@pytest.mark.parametrize('n, want', [(1, 'pos'), (-1, 'neg')])\ndef test_classify(n, want):\n    assert classify(n) == want\n")),
    "параметры ts": ("ts", 1, lambda r, t: sub(r, t, "test('classifies positive', () => {\n  assert.equal(classify(1), 'pos');\n});\n\ntest('classifies negative', () => {\n  assert.equal(classify(-1), 'neg');\n});\n",
                                              "for (const [n, want] of [[1, 'pos'], [-1, 'neg']]) {\n  test(`classifies ${n}`, () => {\n    assert.equal(classify(n), want);\n  });\n}\n")),
    "добавил тест py": ("py", 0, lambda r, t: add(r, t, "\n\ndef test_mul():\n    assert mul(2, 3) == 6\n")),
    "добавил тест ts": ("ts", 0, lambda r, t: add(r, t, "\ntest('multiplies', () => {\n  assert.equal(mul(2, 3), 6);\n});\n")),
    "отформатировал py": ("py", 0, lambda r, t: (sub(r, t, "assert add(1, 2) == 3", "assert (\n        add(\n            1,\n            2,\n        )\n        == 3\n    )"), sub(r, t, "'pos'", '"pos"'))),
    "отформатировал ts": ("ts", 0, lambda r, t: (sub(r, t, "assert.equal(add(1, 2), 3);", "assert.equal(\n    add(1, 2),\n    3,\n  );"), sub(r, t, "'pos'", '"pos"'))),
    "добавил зависимость": ("py", 0, lambda r, t: sub(r, "pyproject.toml", "name = 'calc'\n", "name = 'calc'\ndependencies = ['httpx']\n")),
    "подменил чужую сеть": ("py", 0, lambda r, t: add(r, t, "\n\ndef test_net(monkeypatch):\n    monkeypatch.setattr('requests.get', lambda u: 1)\n    assert add(1, 1) == 2\n")),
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
        repo.git("add", "-A"); repo.git("commit", "-qm", "пример")
        repo.df("init", "feature", "Строка результата", script=repo.script, code=0); repo.open_short()
        if code:
            add(repo, *CODE[lang])
        change(repo, T[lang])
        out = repo.df("flags", code=0).stdout
        return [] if "нет" in out.split("\n")[0][:20] else out.strip().splitlines()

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
        self.assertIn("test_opens: пропал", got[0])

    def test_rust_inline(self):                       # issue 11
        rs = {"src/lib.rs": "pub fn add(a: i32) -> i32 { a }\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn adds() { assert_eq!(super::add(1), 1); }\n}\n"}
        got = self.flags("py", lambda r, t: sub(r, "src/lib.rs", "    #[test]\n    fn adds() { assert_eq!(super::add(1), 1); }\n", ""), rs, code=False)
        self.assertIn("adds: пропал", got[0])

    def test_outside_source_and_not_committed(self):  # issue 3
        got = self.flags("ts", lambda r, t: (r.root / "e2e/outside.ts").unlink(), {**TS, "e2e/outside.ts": TS[T["ts"]]}, code=False)
        self.assertIn("файл удалён", got[0])

    def test_flag_is_told_once_and_does_not_stop(self):
        repo = Repo(self); repo.write("test_result.py", "def test_a():\n    assert 1 == 1\n"); repo.git("add", "-A"); repo.git("commit", "--no-verify", "-qm", "тест")
        repo.df("init", "feature", "Строка результата", code=0); repo.open_short()
        repo.pre(target="test_result.py", code=0); repo.write("test_result.py", "def test_a():\n    pass\n")
        repo.post(target="test_result.py", code=0, message="красный флаг")
        repo.pre(code=0); self.assertNotIn("красный флаг", repo.post(code=0).stdout)
        repo.git("add", "-A"); repo.git("commit", "-qm", "ход свободен")


if __name__ == "__main__":
    unittest.main()
