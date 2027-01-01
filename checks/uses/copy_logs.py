"""Copies a sample of the agents' real logs into a temporary home folder, so the counters can run without touching the real one.

Usage: copy_logs.py NEW_HOME DAYS

It takes the logs of Claude Code and Codex that changed in the last DAYS days, and all of pi's and of the desktop app of Grok Build. Every path under the real home is rewritten to
the new one. Of the skills it takes the folders, links and SKILL.md files: the global ones, and those of each project a log names. OpenCode's database is
left out. To have it too, first put a copy at NEW_HOME/.local/share/opencode/opencode.db (`sqlite3 -readonly REAL ".backup 'COPY'"`): its paths are then
rewritten in place. The new home holds private text. Delete it after the check.
"""
import glob, os, re, shutil, sqlite3, subprocess, sys, time

real = os.path.realpath(os.path.expanduser("~"))
new = os.path.realpath(sys.argv[1])
days = float(sys.argv[2])
if new == real or real.startswith(new + "/"): sys.exit("give a new, empty folder, not the real home")
os.makedirs(new, exist_ok=True)
os.chmod(new, 0o700)
FOLDERS = [".claude/skills", ".codex/skills", ".agents/skills", ".cursor/skills", ".opencode/skills", ".opencode/skill", ".pi/skills", ".grok/skills"]
GLOBAL = FOLDERS + [".config/opencode/skills", ".config/opencode/skill", ".pi/agent/skills", ".claude/plugins/cache", ".codex/plugins/cache"]

# A path of the home, and not of another folder whose name only starts like it.
HOME = re.compile(re.escape(real).encode() + rb"(?![A-Za-z0-9_.-])")
def moved(data): return HOME.sub(lambda _: new.encode(), data)
def there(path): return moved(path.encode()).decode()
def coded(path): return re.sub("[^A-Za-z0-9]+", "-", path).strip("-")

done = set()
def mirror(path, depth=0):
    """The folders, links and SKILL.md files at `path`, and those behind each link."""
    if path in done or depth > 9 or not os.path.lexists(path) or not path.startswith(real + "/"): return
    done.add(path)
    to = there(path)
    os.makedirs(os.path.dirname(to), exist_ok=True)
    if os.path.islink(path):
        if not os.path.lexists(to): os.symlink(there(os.readlink(path)), to)
        mirror(os.path.realpath(path), depth + 1)
    elif os.path.isdir(path):
        os.makedirs(to, exist_ok=True)
        for name in os.listdir(path):
            inside = os.path.join(path, name)
            if name == "SKILL.md" or os.path.islink(inside) or (os.path.isdir(inside) and name not in ("node_modules", ".git")): mirror(inside, depth + 1)
    elif os.path.basename(path) == "SKILL.md": shutil.copyfile(path, to)

projects = set()
copied = {}
for folder, kept in [(".claude/projects", days), (".codex/sessions", days), (".codex/archived_sessions", days), (".pi/agent/sessions", 1e9), (".cursor/projects", 1e9)]:
    count = size = 0
    for root, _, files in os.walk(os.path.join(real, folder)):
        for name in files:
            path = os.path.join(root, name)
            # Of a terminal in the desktop app of Grok Build only the start, which says its folder.
            terminal = folder == ".cursor/projects" and os.path.basename(root) == "terminals"
            if not (name.endswith((".jsonl", ".jsonl.zst")) or terminal) or time.time() - os.stat(path).st_mtime > kept * 86400: continue
            to = os.path.join(new, os.path.relpath(path, real))
            # That app names a project's folder after the project's path.
            if folder == ".cursor/projects": to = to.replace(coded(real) + "-", coded(new) + "-", 1)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            at = os.stat(path)
            packed = name.endswith(".zst")
            with subprocess.Popen(["zstd", "-dc", path], stdout=subprocess.PIPE).stdout if packed else open(path, "rb") as source, open(to, "wb") as out:
                for line in source.readlines(300) if terminal else source:
                    if b'"cwd":"' in line[:4000]: projects.update(m.decode() for m in re.findall(rb'"cwd":"(/[^"\\]+)"', line[:4000]))
                    out.write(moved(line))
            if packed: subprocess.run(["zstd", "-q", "--rm", "-o", to + ".new", to], check=True); os.replace(to + ".new", to)
            os.utime(to, ns=(at.st_atime_ns, at.st_mtime_ns))
            count += 1; size += at.st_size
    copied[folder] = (count, size // 1000000)

for path in glob.glob(real + "/Library/Application Support/Cursor/User/workspaceStorage/*/workspace.json"):
    os.makedirs(os.path.dirname(there(path)), exist_ok=True)
    with open(path, "rb") as source, open(there(path), "wb") as out: out.write(moved(source.read()))

base = os.path.join(new, ".local/share/opencode/opencode.db")
if os.path.exists(base):
    db = sqlite3.connect(base)
    db.create_function("moved", 1, lambda text: moved(text.encode()).decode())
    projects.update(row[0] for row in db.execute("select distinct directory from session_v2"))
    db.execute("update session_v2 set directory = moved(directory)")
    db.execute("update session_message set data = moved(data) where data like '%SKILL.md%'")
    if db.execute("select 1 from sqlite_master where name = 'session_part'").fetchone(): db.execute("update session_part set data = moved(data) where data like '%SKILL.md%'")
    db.commit(); db.close()

for folder in GLOBAL: mirror(os.path.join(real, folder))
above = set()
for project in projects:
    while project.startswith(real + "/"):
        above.add(project)
        project = os.path.dirname(project)
for project in above:
    if not os.path.isdir(project): continue
    os.makedirs(there(project), exist_ok=True)
    git = os.path.join(project, ".git")
    # In a worktree `.git` is a file that names the main repo.
    if os.path.isfile(git):
        with open(git, "rb") as source, open(there(git), "wb") as out: out.write(moved(source.read()))
    elif os.path.isdir(git): os.makedirs(there(git), exist_ok=True)
    for folder in FOLDERS:
        # A folder above may itself be a link.
        mirror(os.path.join(project, os.path.dirname(folder))) if os.path.islink(os.path.join(project, os.path.dirname(folder))) else mirror(os.path.join(project, folder))

for folder, (count, size) in copied.items(): print(f"{folder}: {count} logs, {size} MB")
print(f"{len(projects)} folders named by the logs, {len(done)} skill files, links and folders")
