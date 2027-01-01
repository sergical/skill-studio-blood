"""Prepare a test of a skill that is installed nowhere. Usage: eval.py PROGRAM.

When this fails, `claude plugin eval` cannot run what the program prepared, the agent under test can read
what it is graded by, or a person is told a wrong number of paid runs. It starts no agent."""
import json, pathlib, subprocess, sys, tempfile

program = pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as top:
    home = pathlib.Path(top).resolve()
    def write(name, text): (home / name).parent.mkdir(parents=True, exist_ok=True); (home / name).write_text(text)
    def ask(*args, code=0):
        got = subprocess.run([program, *args, "--json"], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
        assert got.returncode == code, got.stdout + got.stderr
        return json.loads(got.stdout)
    write("draft/SKILL.md", "---\nname: greet\ndescription: Write a greeting.\n---\nRun `scripts/hi.sh`.\n")
    write("draft/scripts/hi.sh", "echo hi\n"); (home / "draft/scripts/hi.sh").chmod(0o755)
    for case in ("hello", "short/bye"):
        write(f"draft/evals/{case}/prompt.md", "Greet my friend.\n")
        write(f"draft/evals/{case}/graders/a.md", "---\ntype: llm\n---\nPASS if it greets.\n")
    write("draft/evals/results/old/report.html", "private")
    args = ("eval", "./draft", "my test", "--model", "opus,sonnet", "--runs", "2")
    plan = ask(*args, "--preview")["data"]
    assert not (home / "my test").exists()
    made = ask(*args)["data"]
    assert made == dict(plan, preview=False)
    there = {str(p.relative_to(home / "my test")) for p in (home / "my test").rglob("*") if p.is_file()}
    assert there == set(made["files"]) == {".claude-plugin/plugin.json", "skills/greet/SKILL.md", "skills/greet/scripts/hi.sh",
        "evals/hello/prompt.md", "evals/hello/graders/a.md", "evals/short/bye/prompt.md", "evals/short/bye/graders/a.md"}, there
    assert (home / "my test/skills/greet/scripts/hi.sh").stat().st_mode & 0o111
    # Two cases, two models, two times, with and without.
    assert made["cases"] == ["hello", "short/bye"] and made["total"] == 16 and len(made["commands"]) == 2
    assert f"'{home}/my test' --model sonnet --runs 2 " in made["commands"][1]
    # Cases that lie elsewhere in the skill stay out of it too, also behind a link.
    (home / "draft/qa").mkdir(); (home / "draft/evals").rename(home / "draft/qa/tests"); (home / "draft/tests").symlink_to("qa/tests")
    other = ask("eval", "./draft", "other", "--cases", "draft/tests")["data"]
    assert sorted(other["files"]) == sorted(made["files"]), other
    before = (home / "my test/skills/greet/SKILL.md").stat().st_mtime_ns
    ask(*args, code=1)
    assert (home / "my test/skills/greet/SKILL.md").stat().st_mtime_ns == before
print("ok: a test of a draft is prepared whole, without its graders in the skill, its runs are counted, and a folder that is there stays")
