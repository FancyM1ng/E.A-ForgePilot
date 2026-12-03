"""Generate a task brief or pass it to a user-selected model command."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .htmlproto import parse_html, render_prototype_md
from .questions import doc_confirmations
from .workflow import run

STAGES = {
    "plan": "根据需求列出实施步骤、验收条件和待确认的问题。",
    "implement": "根据需求与已确认的计划，给出建议的代码变更及验证方法。",
    "review": "根据需求和计划评审变更，指出具体缺陷、影响和缺失的验证。",
}


def read_input(filename):
    return Path(filename).read_text(encoding="utf-8-sig")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="stage", required=True)
    workflow = commands.add_parser("run", help="Plan, implement and review in a fresh checkout")
    workflow.add_argument("requirement")
    workflow.add_argument("--repo", required=True, help="Local Git repository")
    workflow.add_argument("--workspace", required=True, help="New directory for the result")
    workflow.add_argument("--agent", nargs=argparse.REMAINDER, required=True,
                          help="Coding agent command accepting a prompt on stdin")
    for stage in STAGES:
        command = commands.add_parser(stage)
        command.add_argument("requirement", help="UTF-8 requirement document")
        command.add_argument("--prototype", help="Optional static HTML prototype")
        if stage != "plan":
            command.add_argument("--plan", required=True, help="Approved plan")
        if stage == "review":
            command.add_argument("--changes", required=True, help="Patch or proposed changes")
        command.add_argument("--model", nargs=argparse.REMAINDER,
                             help="Final option: executable and arguments; receives the brief on stdin")
    questions = commands.add_parser("questions", help="Extract questions from a plan")
    questions.add_argument("plan")
    args = parser.parse_args(argv)
    try:
        if args.stage == "run":
            if not args.agent:
                parser.error("--agent requires an executable")
            print(run(read_input(args.requirement), args.repo, args.workspace, args.agent))
            return 0
        if args.stage == "questions":
            print(json.dumps(doc_confirmations(read_input(args.plan)), ensure_ascii=False, indent=2))
            return 0
        sections = [STAGES[args.stage], "# 需求", read_input(args.requirement)]
        if args.stage == "plan":
            sections.append("需要确认的问题请列在「## 待确认项」下，表格列为序号、问题、是否阻塞、建议默认处理。")
        if args.prototype:
            sections.append(render_prototype_md(parse_html(read_input(args.prototype))))
        if args.stage != "plan":
            sections.extend(["# 计划", read_input(args.plan)])
        if args.stage == "review":
            sections.extend(["# 待审变更", read_input(args.changes)])
        brief = "\n\n".join(filter(None, sections)) + "\n"
        if args.model is None:
            sys.stdout.write(brief)
            return 0
        if not args.model:
            parser.error("--model requires an executable")
        result = subprocess.run(args.model, input=brief.encode("utf-8"), check=False)
        return result.returncode
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or b"").decode("utf-8", errors="replace").strip()
        parser.exit(1, f"Command failed ({error.returncode}): {detail}\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
