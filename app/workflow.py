"""Run a coding task in a fresh checkout of a local repository."""

import json
import subprocess
from pathlib import Path


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True).stdout


def ask(command, workspace, prompt):
    result = subprocess.run(command, cwd=workspace, input=prompt.encode("utf-8"),
                            stdout=subprocess.PIPE, check=True)
    reply = result.stdout.decode("utf-8").strip()
    if not reply:
        raise ValueError("The coding agent returned an empty response.")
    return reply


def snapshot(workspace, base):
    git(workspace, "add", "-A")
    return git(workspace, "diff", "--cached", "--no-ext-diff", "--binary", base)


def run(requirement, repo, workspace, agent):
    repo = Path(repo).resolve(strict=True)
    workspace = Path(workspace).resolve()
    if workspace.is_relative_to(repo):
        raise ValueError("Choose a new workspace outside the source repository.")
    base = git(repo, "rev-parse", "--verify", "HEAD").decode().strip()
    workspace.mkdir(parents=True, exist_ok=False)
    git(workspace, "clone", "--no-local", "--no-checkout", "--", str(repo), ".")
    git(workspace, "remote", "remove", "origin")
    git(workspace, "checkout", "-b", "task/implementation", base)
    plan = ask(agent, workspace, f"PLAN\nInspect the checkout without editing it. "
               f"Write an implementation plan with acceptance checks.\n\n{requirement}")
    if snapshot(workspace, base):
        raise ValueError("Planning changed the checkout. Inspect the workspace.")
    task = f"Requirement:\n{requirement}\n\nPlan:\n{plan}"
    feedback = ""
    for _ in range(3):
        ask(agent, workspace, f"IMPLEMENT\nEdit the actual files in this checkout. "
            f"Run the relevant tests and summarize the result.\n\n{task}\n\n{feedback}")
        changes = snapshot(workspace, base)
        if not changes:
            raise ValueError("The coding agent produced no file changes.")
        review = ask(agent, workspace, f"REVIEW\nInspect the staged changes and run relevant checks. "
                     f'Do not edit files. Reply only with JSON: {{"approved": true or false, '
                     f'"feedback": "findings and test results"}}.\n\n{task}')
        if snapshot(workspace, base) != changes:
            raise ValueError("Review changed the checkout. Inspect the workspace.")
        verdict = json.loads(review)
        if not isinstance(verdict, dict) or type(verdict.get("approved")) is not bool:
            raise ValueError("Invalid review verdict.")
        feedback = str(verdict.get("feedback", ""))
        if verdict["approved"]:
            return f"Review approved. Changes are staged in {workspace}\n{feedback}"
    raise ValueError(f"Review still has findings. Changes are available in {workspace}\n{feedback}")
