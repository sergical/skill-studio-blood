"""Holds the program's TOML reader against Python's tomllib: each text below is the wants file of a
throwaway home. The program may refuse a file tomllib reads, and those are listed. It must never read a
file tomllib refuses. Run by flow.sh as: toml_cases.py HOME PROGRAM"""
import tomllib, subprocess, os, sys
home, binp = sys.argv[1], sys.argv[2]
cases = [
 'a = 1', 'a = 01', 'a = +1', 'a = -0', 'a = 1_0', 'a = _1', 'a = 1_', 'a = 1__0', 'a = 0x1F', 'a = 0x', 'a = 0X1', 'a = 0o17', 'a = 0o8', 'a = 0b101', 'a = 0b2',
 'a = +0x1', 'a = 1.0', 'a = 1.', 'a = .5', 'a = 1e5', 'a = 1E5', 'a = 1e+5', 'a = 1e', 'a = 1.5e-3', 'a = 1_0.0_1', 'a = 1._0', 'a = inf', 'a = +inf', 'a = -nan', 'a = Inf',
 'a = true', 'a = True', 'a = false', 'a = nope', 'a = 1979-05-27', 'a = 1979-5-27', 'a = 1979-05-27T07:32:00Z', 'a = 1979-05-27 07:32:00', 'a = 1979-05-27T07:32:00-07:00',
 'a = 1979-05-27T07:32:00.999', 'a = 07:32:00', 'a = 07:32', 'a = 07:32:00Z', 'a = 1979-05-27T', 'a = 1979-05-27t07:32:00z', 'a = 00.5', 'a = 0e0', 'a = 0.0', 'a = -0.0',
 'a = "x"', "a = 'x'", 'a = "x\\n"', 'a = "x\\q"', 'a = "x\\/"', 'a = "\\u0041"', 'a = "\\U00000041"', 'a = "x', 'a = """x"""', 'a = """x""""', 'a = """x"""""', 'a = """x""""""',
 'a = """\nx\\\n   y"""', "a = '''x'''", "a = '''\nx\n'''", 'a = "a\tb"', 'a = [1, 2]', 'a = [1, 2,]', 'a = [1,, 2]', 'a = [\n1,\n# c\n2\n]', 'a = [[1], ["x"]]', 'a = {b = 1}', 'a = {b = 1,}',
 'a = {b = 1\n}', 'a = {}', 'a = { b = 1, c = {d = 2} }', 'a = {b = 1, b = 2}', 'a = {b.c = 1, b.d = 2}', 'a = {b = 1}\na.c = 2', 'a = {b = 1}\n[a]', 'a = {b = 1}\n[a.c]', 'a = 1\na = 2',
 'a = 1\n[a]', 'a = 1\n[a.b]', '[a]\n[a]', '[a]\nb = 1\n[a.b]', '[a.b]\n[a]', '[a.b]\n[a]\nb = 1', '[a]\nb.c = 1\n[a.b]', '[a]\nb.c = 1\n[a.b.d]', 'a.b = 1\na.c = 2', 'a.b = 1\na.b.c = 2',
 '[[a]]\n[[a]]', '[[a]]\n[a]', '[a]\n[[a]]', 'a = []\n[[a]]', 'a = [{b=1}]\n[[a]]', '[[a]]\nb = 1\n[[a.c]]\n[[a]]', '[[a.b]]\n[a]\nc = 1', '[[a.b]]\n[a]\nb = 1', '[a]\nb = []\n[[a.b]]',
 '[a.b.c]\n[[a.b]]', '[[a.b]]\n[a.b.c]\n[[a.b]]\n[a.b.c]', '"a" = 1\na = 2', '"a b" = 1', '"" = 1', "'' = 1", '"a".b = 1', 'a . b = 1', 'a = 1 # c', 'a = 1 b = 2', '[a] b = 1', '[a]]', '[[a]',
 '[ a ]', '[ [a] ]', '[a.]', '[.a]', '[]', '= 1', 'a', 'a =', 'a = 1\r\nb = 2\r\n', '"a\\u0062" = 1\nab = 2', 'a = "x" "y"', 'a = [1 2]', 'a = {b = 1 c = 2}', 'a.b = 1\n[a]\nc = 2', '[a]\nc = 2\n[a.b]\n[a.b.c]',
 'a = 1979-05-27T07:32:00+0700', 'a = 2026-13-01', 'a = 1_000.5', "a = 'x\ny'", 'a = "x\ny"', '[a]\nb = {c = 1}\n[a.b.d]', '[[a]]\nb = {c = 1}\n[a.b]', 'a = [{b = 1}, {b = 2}]', 'a = [{b = 1}, {b = 1, b = 2}]',
 'a = 2026-02-30', 'a = 2024-02-29', 'a = 2025-02-29', 'a = 2026-00-10', 'a = 24:00:00', 'a = 10:60:00', 'a = 10:00:61', 'a = 2026-01-01T10:00:00+25:00', 'a = 2026-01-01T10:00:00.5-07:00',
 'a = [[1, [2]], []]', 'a = [[]]\n[[a]]', 'x = {a = 1, a.b = 2}', 'x = {a = {b = 1}}', 'a.c = 2\na = {b = 1}', 'a = [1]\na.b = 2', '[a]\nb = [1]\n[a.b.c]', '[[a]]\n[a.b]\n[[a]]\n[a.b]', '[[a]]\n[a.b]\n[a.b]',
 'a = {b = [1, {c = 2}]}', '[a]\nb = 1\n[a.c]\n[a.d]', 'a = "\\b\\t\\n\\f\\r\\"\\\\"', "a = 'c:\\x'", 'a = "c:\\x"',
]
# Valid TOML this program refuses on purpose: forms newer than TOML 1.0, and the \U escape.
refused_on_purpose = ['a = 07:32', 'a = "\\U00000041"', 'a = {b = 1,}', 'a = {b = 1\n}']
wrong = []
for c in cases:
    try: tomllib.loads(c); valid = True
    except Exception: valid = False
    open(os.path.join(home, ".agents/wants.toml"), "w", newline="").write(c + "\n")
    out = subprocess.run([binp, "apply", "--preview"], cwd=home, env={"HOME": home}, capture_output=True, text=True).stdout
    reads = "is not TOML this program can read" not in out
    if reads != valid and not (valid and c in refused_on_purpose): wrong.append(("reads a file tomllib refuses: " if reads else "refuses: ") + repr(c))
if wrong: print("\n".join(wrong))
sys.exit(1 if wrong else 0)
