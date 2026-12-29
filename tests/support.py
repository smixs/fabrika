"""Временный репозиторий с настоящими командами и хуками df."""
import atexit
from functools import lru_cache
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from threading import Lock


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
SOURCE = ROOT / "bin/df"
SEED_LOCK = Lock()
QUOTE = "пропустить ворота 1"
GRILL = """## Что делаем
Убираем лишний пробел при выводе результата.
## Готово, когда
Команда `python3 result.py` выводит ровно одну строку.
## Вопрос человеку
нет выбора: формат результата задан исходным примером.
"""
BUG = """## Воспроизведение
На исходном примере результат равен нулю.
## Причина
В файле result.py неверно задано начальное значение.
## Задетые места
Команда чтения результата обращается к той же переменной.
""" + GRILL

ADR = """# Вывод результата
Начальное значение берём из примера входного файла.
## Отвергнуто
- Запрашивать значение при запуске дольше одной команды.
## Последствия
- Строку вывода проверяем на исходном примере во временной папке.
"""

RULE = """| № | Правило | Признак | Проверка |
|---|---|---|---|
| П1 | Значение остаётся в допустимом диапазоне | деньги | Пример!Граница |
"""

MODEL = r"""---- MODULE Tiny ----
EXTENDS Naturals
CONSTANT Broken
VARIABLE x
Init == x = 0
Next == x' = IF x = 10 THEN 0 ELSE x + 1
Limit == x <= 10
====
"""
CFG = "INIT Init\nNEXT Next\nCONSTANT Broken = FALSE\nINVARIANT Limit\n"


@lru_cache(maxsize=1)
def bare():
    """Один скрипт без папки skills рядом: копировать 64 скилла в каждый пробный проект незачем, их ставит test_kit."""
    storage = tempfile.TemporaryDirectory(); atexit.register(storage.cleanup)
    path = Path(storage.name) / "bin/df"; path.parent.mkdir(); shutil.copyfile(SOURCE, path)
    return path


def tla_jar():
    for candidate in (
        os.environ.get("TLA_JAR"),
        "~/.local/share/tla/tla2tools.jar",
        "~/.df/tla2tools.jar",
        "~/tla2tools.jar",
    ):
        if candidate and (path := Path(candidate).expanduser()).is_file():
            return path.resolve()


def tla_environment(test):
    java = shutil.which("java")
    if not java or subprocess.run([java, "-version"], capture_output=True, timeout=5).returncode:
        test.skipTest("Нет рабочей Java для запуска TLC.")
    jar = tla_jar()
    if not jar:
        test.skipTest("Нет tla2tools.jar для запуска TLC. Укажите TLA_JAR.")
    return java, jar


@lru_cache(maxsize=1)
def seed(env):
    """Одинаковый исходный коммит для независимых временных репозиториев."""
    storage = tempfile.TemporaryDirectory()
    atexit.register(storage.cleanup)
    root = Path(storage.name)
    env = {**dict(env), "HOME": storage.name, "XDG_CONFIG_HOME": storage.name}
    (root / "result.py").write_text("value = 0\n", encoding="utf-8")
    for args in (("init", "-q", "--template="), ("add", "result.py"), ("commit", "-qm", "Начало")):
        subprocess.run(["git", *args], cwd=root, env=env, check=True,
                       capture_output=True, timeout=15)
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root,
                                   env=env, text=True, timeout=15).strip()
    return storage, base


class Repo:
    def __init__(self, test, kind="feature", title="Строка результата"):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "repo"
        home = self.tmp / "home"
        home.mkdir()
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "Тест",
            "GIT_COMMITTER_NAME": "Тест",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
            "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
            "CLAUDE_CONFIG_DIR": str(home / "claude"),
            "CLAUDECODE": "1",
            "TMPDIR": str(self.tmp),
            "JAVA_TOOL_OPTIONS": "-XX:ActiveProcessorCount=2 -Xmx256m",
            "PYTHONUTF8": "1",
        }
        if jar := tla_jar():
            self.env["TLA_JAR"] = str(jar)
        self.transcript = home / "claude" / "session.jsonl"
        self.transcript.parent.mkdir()
        self.shared = self.root / ".git/df"
        self.script = Path(os.environ.get("DF_TEST_BIN") or bare()).resolve()
        self.test = test
        seed_env = tuple((k, v) for k, v in self.env.items() if k.startswith("GIT_") or k == "PATH")
        with SEED_LOCK:
            storage, self.base = seed(seed_env)
        shutil.copytree(storage.name, self.root)
        if kind:
            self.df("init", kind, title, script=self.script, code=0)
            self.hook("UserPromptSubmit", prompt="Начинаем.", code=0)
            self.alive()

    def run(self, *args, cwd=None, who="a", data=""):
        return subprocess.run([str(a) for a in args], cwd=cwd or self.root,
                              env={**self.env, "DF_AGENT": who}, input=data,
                              capture_output=True, text=True, timeout=60)

    def expect(self, proc, code, message=None):
        output = proc.stdout + proc.stderr
        where = f"{proc.args!r} → {proc.returncode}\n{output}"
        self.test.assertEqual(proc.returncode, code, where)
        if message:
            self.test.assertIn(message, output, where)
        return proc

    def git(self, *args):
        return self.expect(self.run("git", *args), 0)

    def df(self, *args, code=None, message=None, who="a", script=None):
        proc = self.run(PYTHON, script or self.root / ".df/df", *args, who=who)
        return self.expect(proc, code, message) if code is not None else proc

    def hook(self, event, tool="", *, who="a", cwd=None, run_from=None,
             code=None, message=None, **fields):
        data = {"hook_event_name": event, "tool_name": tool, "session_id": who,
                "cwd": str(cwd or self.root), **fields}
        proc = self.run(PYTHON, self.shared / "df" if self.shared.exists() else self.script,
                        "hook", "claude", data=json.dumps(data), cwd=run_from, who=who)
        return self.expect(proc, code, message) if code is not None else proc

    def pre(self, tool="Write", *, target="result.py", command=None, **kw):
        tool_input = {"file_path": target} if command is None else {"command": command}
        return self.hook("PreToolUse", tool, tool_input=tool_input, **kw)

    def post(self, tool="Write", *, target="result.py", command=None, **kw):
        tool_input = {"file_path": target} if command is None else {"command": command}
        return self.hook("PostToolUse", tool, tool_input=tool_input, **kw)

    def write(self, rel, body):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def words(self, quote=QUOTE, *, logged=True, meta=None, agent_id=None, **flags):
        if logged:
            rows = ([{"type": "session_meta", "payload": meta}] if meta else [])
            rows.append({"type": "user", "message": {"role": "user", "content": quote}, **flags})
            with self.transcript.open("a", encoding="utf-8") as file:
                file.writelines(json.dumps(row) + "\n" for row in rows)
        return self.hook("UserPromptSubmit", prompt=quote, transcript_path=str(self.transcript),
                         agent_id=agent_id, code=0)

    def alive(self):
        """Хук видел этот вызов: check и skip без этого справедливо отказывают."""
        path, = self.shared.glob("wt-*.json")
        path.write_text(json.dumps({**json.loads(path.read_text()), "hook_at": time.time()}), encoding="utf-8")

    def open_short(self):
        self.write(".df/01-grill.md", GRILL)
        self.df("check", "1", code=0, message="Код открыт")
        self.hook("UserPromptSubmit", prompt="Дальше.", code=0)

    def state(self):
        path, = self.shared.glob("wt-*.json")
        return json.loads(path.read_text())

    def expire(self, remaining=0, task="задача"):
        path = self.shared / "claims.json"
        if path.exists():
            claims = json.loads(path.read_text())
            if task in claims:
                # Отрицательный срок надёжно просрочен, большой положительный ещё действует.
                claims[task]["until"] = 4_000_000_000 if remaining > 0 else 0
                path.write_text(json.dumps(claims), encoding="utf-8")
