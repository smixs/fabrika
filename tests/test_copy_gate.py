"""The gate of the ux skill: it finds words and tricks that make people think, and stays quiet about the rest."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

GATE = Path(__file__).resolve().parent.parent / "skills/ux/scripts/copy_gate.py"


class CopyGateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root = Path(tmp.name).resolve()

    def put(self, name, text):
        p = self.root / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding="utf-8")

    def run_(self, *args):
        return subprocess.run([sys.executable, "-B", str(GATE), *args], cwd=self.root, capture_output=True, encoding="utf-8")

    def found(self, text, name="a.html"):
        self.put(name, text); r = self.run_(name, "--json"); self.assertIn(r.returncode, (0, 1), r.stderr); rows = json.loads(r.stdout)["found"]
        self.assertEqual(r.returncode, int(any(x["level"] == "FIX" for x in rows))); return [(x["what"], x["line"]) for x in rows]

    def test_words_nobody_reads(self):
        for words, what in (("Welcome to <b>our</b> site", "a greeting nobody reads"), ("In this section you can see orders", "the page explains itself"), ("Unlock the full potential of sales", "a slogan instead of a fact"), ("Showing 6 of 6", "a counter over a short list"),
                            ("Добро пожаловать на сайт", "a greeting nobody reads"), ("Здесь вы можете выбрать тариф", "the page explains itself"), ("Все (6)", "a counter over a short list")):
            with self.subTest(words):
                self.assertEqual(self.found(f"<main>\n<p>{words}</p>\n</main>"), [(what, 2)])
        self.assertEqual(self.found("<p>Showing 6 of 60</p><p>All (45)</p><p>You are welcome to call at any time</p>"), [])

    def test_code_comments_and_scripts_are_not_words(self):
        self.assertEqual(self.found("<!-- Welcome to our site -->\n<script>x = 'Welcome to our site'</script>\n<code>Welcome to our site</code>\n<title>Welcome to our site</title>"), [])
        self.assertEqual(self.found("// Welcome to our site\n/* Unlock the power */\nexport const A = () => <p>Hi</p>; // Welcome to our site", "a.tsx"), []); self.assertEqual(self.found("<p>A&#10;B</p>\n<p>Welcome to our site</p>"), [("a greeting nobody reads", 2)])

    def test_content_that_waits_for_a_script(self):
        hole = "content is hidden until a script shows it"
        self.assertEqual(self.found(".card {\n  color: red;\n  opacity: 0;\n}", "a.css"), [(hole, 3)]); self.assertEqual(self.found("<style>\n.hero h1 { visibility: hidden }\n</style>"), [(hole, 2)]); self.assertEqual(self.found('<section style="opacity: 0">x</section>'), [(hole, 1)])
        for fine in (".card { opacity: 0.5 }", ".card:hover { opacity: 0 }", ".modal .card { opacity: 0 }", ".js .reveal { opacity: 0 }", ".card { opacity: 0; animation: show 1s forwards }", "@keyframes a { from { opacity: 0 } to { opacity: 1 } }", "/* .card { opacity: 0 } */", ".arrow { opacity: 0 }", "@layer ui { .modal { .card { opacity: 0 } } }", ".card { & .tooltip { opacity: 0 } }", "@media print { .card { opacity: 0 } }", ".card { @media print { opacity: 0 } }", ".card::after { content: '} .card { opacity: 0 }' }"):
            with self.subTest(fine):
                self.assertEqual(self.found(fine, "a.css"), [])

        self.assertEqual(self.found("@layer ui {\n.card { color: red;\n  opacity: 0;\n  & h2 { color: blue } }\n}", "a.css"), [(hole, 3)]); self.assertEqual(self.found("<style>.card { opacity: 0 }</style>".join(("<!-- ", " -->"))), [])
        self.assertEqual(self.found('<main className="opacity-0">Orders</main>', "a.tsx"), [(hole, 1)]); self.assertEqual(self.found('<p className={open ? "opacity-100" : "opacity-0"}>x</p><section style="fill-opacity: 0">x</section><p aria-hidden="true" className="opacity-0">x</p>', "a.tsx"), [])

    def test_a_field_that_zooms_the_phone(self):
        zoom = "the phone zooms the page"
        self.assertEqual(self.found(".form input { font-size: 14px }", "a.css"), [(zoom, 1)]); self.assertEqual(self.found("select { font-size: .9rem }", "a.css"), [(zoom, 1)]); self.assertEqual(self.found("input[name='a b'] { font-size: 9px }", "a.css"), [(zoom, 1)]); self.assertEqual(self.found('<Input />\n<input className="p-2 text-sm" />', "a.tsx"), [(zoom, 2)])
        self.assertEqual(self.found("input { font-size: 16px } .input-hint { font-size: 13px } input[type=checkbox] { font-size: 12px }", "a.css"), []); self.assertEqual(self.found('<input className="text-base md:text-sm" /><input type="checkbox" className="text-sm" />', "a.tsx"), [])

        for bad in ('<input onChange={e => save(e)} className="text-sm" />', '<input class="text-[12px]">', '<input style="font-size: 12px">', "<textarea style={{ fontSize: 13 }} />", '<input\n  className="text-xs" />'):
            with self.subTest(bad):
                self.assertEqual(self.found(bad, "a.tsx"), [(zoom, 1)])
        for fine in ('<input type = "button" class="text-sm">', '<input class="text-base" placeholder="text-sm">', '<input className="text-base md:!text-sm" />', '<Label className="text-sm" />', '<input className="text-base" value={\'class="text-sm"\'} />', '// <style>.card { opacity: 0 }</style>', '<input style="font-size: 1em">', '<input style={{fontSize: 12 * 2}} />', '<main style={{opacity: 0 + 1}}>x</main>', '<input class="text-sm" style="font-size: 20px">'):
            with self.subTest(fine):
                self.assertEqual(self.found(fine, "a.tsx"), [])
        self.assertEqual(self.found("input + label { font-size: 12px } input::placeholder { font-size: 14px } @media (min-width: 1200px) { input { font-size: 14px } } input { @media (min-width: 60rem) { font-size: 14px } } body > input { font-size: 1em } input.a[type = \"checkbox\"] { font-size: 9px } input { @media print { font-size: 9px } }", "a.css"), []);
        self.assertEqual(self.found("@media (min-width: 320px) and (max-width: 480px) { input { font-size: 12px } }\ninput:not([type=checkbox]) { font-size: 12px }\ninput" + ".active" * 60 + " { font-size: 12px }", "a.css"), [(zoom, 1), (zoom, 2), (zoom, 3)]); self.assertEqual(self.found("input {\n &:focus { font-size: 14px } }", "a.css"), [(zoom, 2)])

    def test_big_and_broken_files_end_soon(self):
        started = time.time()
        for name, text in (("a.css", "/*" + "abc\n" * 25000 + "*/"), ("a.css", "a{" + " " * 90000), ("a.tsx", "<div>" + " " * 90000 + "{x}</div>"), ("a.html", "<!--" * 20000), ("a.tsx", "<a {" * 20000), ("a.css", "a,b{\n" * 3000), ("a.css", "input" + ".a" * 40 + " + label { font-size: 12px }")):
            self.found(text, name)
        self.assertLess(time.time() - started, 20)

    def test_said_twice_a_wall_and_the_look(self):
        self.assertEqual(self.found("<h2>Delivery in sixty minutes</h2>\n<p>\n  Delivery in  sixty minutes</p>"), [("said twice", 3)])
        self.assertEqual(self.found("<td>Paid by the client</td><td>Paid by the client</td>" + "<li>Add this to the cart</li>" * 5), [])          # a table and a list of cards repeat by nature
        self.assertEqual(self.found("<p>" + "word " * 61 + "</p>\n<p>" + "text " * 60 + "</p>"), [("a wall of text", 1)])
        self.assertEqual([w for w, _ in self.found("a { font-family: Inter } b { font-family: 'Lora', serif } i { font-family: Oswald } p { font-family: var(--x) }", "a.css")], ["too many fonts"])
        self.assertEqual(self.found(".tab { transition: all .2s }", "a.css"), [("everything is animated", 1)]); self.assertEqual(self.found(".tab { transition: opacity .2s }", "a.css"), [])

    def test_which_files_are_read(self):
        bad = "<p>Welcome to our site</p>"
        for name in ("a.html", "node_modules/a.html", ".next/a.html", "a.test.tsx", "notes.md"):
            self.put(name, bad)
        self.put("locales/en.json", '{"hi": "Welcome to our site"}'); self.put("data.json", '{"hi": "Welcome to our site"}'); self.put("built.css", ".card{opacity:0}" * 400)
        r = json.loads(self.run_("--json").stdout); self.assertEqual(r["unread"], ["built.css: a built file, nobody edits it by hand"]); self.assertEqual(sorted(x["file"].replace("\\", "/") for x in r["found"]), ["a.html", "locales/en.json"])

    def test_nothing_to_read_is_not_success(self):
        self.assertEqual(self.run_().returncode, 2); self.assertEqual(self.run_("gone.html").returncode, 2)
        (self.root / "a.html").write_bytes(b"\xff\xfe"); r = self.run_(); self.assertEqual(r.returncode, 2); self.assertIn("NOT READ a.html", r.stderr)
        self.put("b.html", "<p>Order</p>"); r = self.run_(); self.assertEqual(r.returncode, 0); self.assertIn("NOT READ a.html", r.stdout)

    def test_a_long_list_is_cut_and_says_so(self):
        self.put("a.html", "<p>Welcome to our site</p>\n" * 12); r = self.run_(); self.assertIn("and 2 more, see --all", r.stdout); self.assertNotIn("more, see", self.run_("--all").stdout)


if __name__ == "__main__":
    unittest.main()
