import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "app", *args],
                          cwd=ROOT, capture_output=True, check=False)


def test_stages(tmp_path):
    requirement = tmp_path / "requirement.md"
    requirement.write_text("添加书签", encoding="utf-8")
    plan = tmp_path / "plan.md"
    plan.write_text("## 待确认项\n| 1 | 是否排序 | 是 | 按标题 |", encoding="utf-8")
    patch = tmp_path / "changes.diff"
    patch.write_text("+bookmark", encoding="utf-8")
    proto = tmp_path / "page.html"
    proto.write_text('<input name="bookmark_title">', encoding="utf-8")
    result = cli("plan", requirement, "--prototype", proto)
    assert result.returncode == 0 and b"bookmark_title" in result.stdout
    result = cli("questions", plan)
    assert result.returncode == 0 and "是否排序".encode() in result.stdout
    result = cli("implement", requirement, "--plan", plan)
    assert result.returncode == 0 and "按标题".encode() in result.stdout
    result = cli("review", requirement, "--plan", plan, "--changes", patch)
    assert result.returncode == 0 and b"+bookmark" in result.stdout


def test_model_receives_utf8_and_exit_code(tmp_path):
    requirement = tmp_path / "requirement.md"
    requirement.write_text("书签", encoding="utf-8")
    result = cli("plan", requirement, "--model", sys.executable, "-c",
                 "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read()); sys.exit(7)")
    assert result.returncode == 7 and "书签".encode() in result.stdout


def test_automatic_coding_with_review_retry(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=source, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "--allow-empty", "-qm", "base"], cwd=source, check=True)
    agent = tmp_path / "agent.py"
    agent.write_text(
        "import json, sys\nfrom pathlib import Path\n"
        "stage, _, prompt = sys.stdin.buffer.read().decode().partition('\\n')\n"
        "output = Path('answer.py')\n"
        "if stage == 'PLAN': print('Implement answer.')\n"
        "elif stage == 'IMPLEMENT':\n"
        "    output.write_text('answer = 42' if 'fix value' in prompt else 'answer = 0')\n"
        "    print('Edited answer.py')\n"
        "else: print(json.dumps({'approved': output.read_text() == 'answer = 42', "
        "'feedback': 'fix value'}))\n", encoding="utf-8")
    requirement = tmp_path / "task.txt"
    requirement.write_text("Return the answer.", encoding="utf-8")
    output = tmp_path / "result"
    result = cli("run", requirement, "--repo", source, "--workspace", output,
                 "--agent", sys.executable, agent)
    assert result.returncode == 0, result.stderr
    assert (output / "answer.py").read_text() == "answer = 42"
    assert not (source / "answer.py").exists()
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=output,
                            capture_output=True, check=True)
    assert staged.stdout.strip() == b"answer.py"
