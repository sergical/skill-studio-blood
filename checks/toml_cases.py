"""Holds the program's TOML reader against Python's tomllib on each text below. Where both read a text,
they must find the same keys under the same tables and rows. The program may refuse a text tomllib reads,
and those are listed. It must never read one tomllib refuses. Run by flow.sh as: toml_cases.py HOME PROGRAM"""
import tomllib, subprocess, os, sys, json, re, datetime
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
 'x = d', 'x = 1d', 'x = dd:dd:dd', 'x = dddd-dd-dd', 'a = {b = {c = 1}, b.d = 2}', 'a = {b.c = 1, b = 2}', '[[a]]\nx = 1\n[[a.b]]\ny = 1\n[[a]]\nx = 2',
 '[[a.b]]\ny = 1\n[[a]]\nx = 2', '[[a]]\nx = 1\n[[a]]\nx = 2\n[[a.b]]\ny = 1\n[[a.b]]\ny = 2\n[a.c]\nz = 1', '[[a]]\n[[a.b]]\n[a.b.c]\nz = 1\n[[a.b]]\n[a.b.c]\nz = 2',
 'a = [{b = 1}, {b = 2, c = [{d = 1}, 5]}]', 'a = [[{b = 1}], [{b = 1}]]', 'a = [1, {b = 1}]', '[a]\nb.c = 1\n[a.b.d]\ne = 1', 'a = []', '[a]\n[a.b]\n[[a.b.c]]\nd = 1\n[a.x]',
 '[[skills]]\npdf = "ask"', 'skills = [{pdf = "ask"}]', '"#0" = 1\n[[a]]\n"#0" = 2', 'a = {b = 1}\n[[a.c]]', '[a.b]\n[[a]]', '[[a]]\nb = 1\n[a.b]', '[[a]]\nb.c = 1\n[[a.b]]', '[[a]]\n[a.b]\nc = 1\n[[a.b.c]]',
]
# Valid TOML this program refuses on purpose: forms newer than TOML 1.0, the \\U escape, and, by `unread`,
# every date, time and number that is not written in tens.
refused_on_purpose = ['a = 07:32', 'a = "\\U00000041"', 'a = {b = 1,}', 'a = {b = 1\n}']

def unread(v, text):
    if isinstance(v, dict): return any(unread(e, text) for e in v.values())
    if isinstance(v, list): return any(unread(e, text) for e in v)
    return isinstance(v, (datetime.date, datetime.time)) or re.search(r"(^|[=\[,\s])[+-]?0[xob]", text) is not None

def paths(v, at, out):
    """The names that lead to each value or list of values, with #n for the nth table of a list."""
    if isinstance(v, dict):
        for k in v: paths(v[k], at + [k], out)
    elif isinstance(v, list):
        if not v or any(not isinstance(e, dict) for e in v): out.append(at)
        rows(v, at, out)
    else: out.append(at)
    return out

def rows(v, at, out):
    for n, e in enumerate(v):
        if isinstance(e, dict): paths(e, at + ["#%d" % n], out)
        elif isinstance(e, list): rows(e, at + ["#%d" % n], out)

wrong = []
for c in cases:
    try: parsed = tomllib.loads(c); theirs = sorted(paths(parsed, [], []))
    except Exception: parsed = theirs = None
    open(os.path.join(home, "case.toml"), "w", newline="").write(c + "\n")
    ran = subprocess.run([binp, "paths", os.path.join(home, "case.toml")], cwd=home, env={"HOME": home}, capture_output=True, text=True)
    ours = sorted(json.loads(ran.stdout)) if ran.returncode == 0 else None
    if ours is None and theirs is not None and (c in refused_on_purpose or unread(parsed, c)): continue
    if ours != theirs: wrong.append("%r: this program reads %s, tomllib %s" % (c, ours, theirs))
os.remove(os.path.join(home, "case.toml"))
if wrong: print("\n".join(wrong))
sys.exit(1 if wrong else 0)
