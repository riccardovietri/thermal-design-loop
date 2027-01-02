"""The register of open questions. One Markdown file per investigation in this folder, YAML at the top, notes below.

    uv run python -m investigations.board          # check every file and rewrite README.md, the board
"""
import re
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
BOARD = HERE / "README.md"
STATUS = ("active", "queued", "waiting", "idea", "blocked", "answered")  # waiting: on Riccardo. blocked: on something nobody here controls
RUNS_AT_NIGHT = ("active", "queued")
NIGHT_HOURS = 8
ELSEWHERE = ("ready", "running", "in", "stopped")  # "ready": a cloud session can start it, steps in the file. "in": the result has arrived, here or on its branch
DECISIONS = HERE.parent / "docs" / "notes" / "DECISIONS.md"
LOGGED_FROM = "2026-12-31"  # answers from this day on have to be in the decision log as well
PLAN = ("decides", "hand", "flow", "mesh", "known")  # what has to be thought through before a run is queued, docs/CFD.md

INTRO = """# Investigations

<!-- Written by `uv run python -m investigations.board`. Do not edit by hand. -->

Every open question about the cold plate study, in one place: what we want to know, what the answer could change, and what we found.
Each row links to one file. To add a question, copy a file, fill in the top and run `uv run python -m investigations.board`.
The rules are in [AGENTS.md](../AGENTS.md#investigations).
"""


def load(folder: Path = HERE) -> list[dict]:
    items = []
    for path in sorted(folder.glob("[0-9]*.md")):
        head = re.match(r"---\n(.*?)\n---\n", path.read_text(), re.S)
        if not head:
            raise ValueError(f"{path.name}: no YAML block at the top")
        items.append({**yaml.safe_load(head[1]), "id": path.name.split("-")[0], "file": path.name, "notes": path.read_text()[head.end() - 1:]})
    return items


def errors(item: dict) -> list[str]:
    """What is missing or impossible. A rule must exist before anything is queued, so that it cannot be written to fit the answer."""
    status, out = item.get("status"), []
    need = ["title", "question", "could_change"]
    if status not in STATUS:
        out.append(f"status must be one of {', '.join(STATUS)}")
    if status in RUNS_AT_NIGHT:
        need += ["rule", "rule_set", "runs"]
        out += [f"plan has no {k} (docs/CFD.md, before a run)" for k in PLAN if not (item.get("plan") or {}).get(k)]
    if status in ("waiting", "blocked"):
        need.append("needs")
    if status == "answered":
        need += ["answer", "decision", "answered"]
    out += [f"{k} is missing" for k in need if not item.get(k)]
    for run in item.get("runs") or []:
        if not run.get("cmd"):
            out.append("a run has no cmd")
        if run.get("cores") not in (1, 4):
            out.append("cores must be 1 or 4: the night runner has one four-core place and two single-core ones")
        if not (run.get("hours") or 0) > 0:
            out.append("hours must be an estimate above 0")
        elif run["hours"] > NIGHT_HOURS - 1 and not run.get("restarts"):
            out.append("a run that needs the whole night must be able to restart (restarts: true)")
    for job in item.get("elsewhere") or []:
        out += [f"a job elsewhere has no {k}" for k in ("job", "where", "branch") if not job.get(k)]
        if job.get("state") not in ELSEWHERE:
            out.append(f"the state of a job elsewhere must be one of {', '.join(ELSEWHERE)}")
        if job.get("state") == "ready":  # a cloud session sees this repository and nothing else
            if job.get("cmd"):
                out += [f"a ready job with a cmd has no {k}" for k in ("results", "hours") if not job.get(k)]
            elif "\n## Cloud job\n" not in item.get("notes", "\n## Cloud job\n"):
                out.append("a job is ready but has no cmd, and the file has no section \"Cloud job\" with its steps")
            if "inputs" not in job:
                out.append("a ready job must list its inputs, the files it reads that are not code. [] if there are none")
            out += [f"a ready job needs {f}, which is not in the repository" for f in job.get("inputs") or [] if not (HERE.parent / f).exists()]
    cmds = [(r.get("branch"), r.get("cmd")) for r in item.get("runs") or []]
    if len(set(cmds)) < len(cmds):
        out.append("the same run is listed twice")
    return [f"{item['file']}: {e}" for e in out]


def unlogged(items: list[dict], log: str) -> list[str]:
    """Answered questions whose number is not in the decision log, written as (007)."""
    return [f"{i['file']}: answered, but docs/notes/DECISIONS.md does not name ({i['id']})" for i in items
            if i.get("status") == "answered" and str(i.get("answered")) >= LOGGED_FROM and f"({i['id']})" not in log]


def not_saved(folder: Path = HERE) -> list[str]:
    """Results that a file cites and the repository does not hold. What a job elsewhere will write (`results: [...]`) is not cited yet."""
    return [f"{f.name}: cites {name}, which is not saved here" for f in sorted(folder.glob("[0-9]*.md"))
            for name in sorted(set(re.findall(r"validation/\w+\.json", re.sub(r"\bresults: \[[^]]*\]", "", f.read_text())))) if not (folder.parent / name).exists()]


def unlisted(items: list[dict], branches: list[str]) -> list[str]:
    """Branches with results that no investigation lists under `elsewhere`."""
    listed = {j.get("branch") for i in items for j in i.get("elsewhere") or []}
    return [f"{b} holds results and no investigation lists it" for b in branches if b not in listed]


def _hours(item: dict) -> str:
    left = [r for r in item.get("runs") or [] if not r.get("done")]
    return f"{sum(r['hours'] for r in left):g} h" if left else ""


def render(items: list[dict]) -> str:
    def link(i):
        return f"[{i['id']}. {i['title']}]({i['file']})"

    def table(title, note, columns, statuses):
        rows = [i for i in items if i["status"] in statuses]
        if not rows:
            return []
        rows.sort(key=lambda i: (statuses.index(i["status"]), i["id"]))
        return [f"\n## {title}\n", note + "\n", "| " + " | ".join(c for c, _ in columns) + " |", "|" + "---|" * len(columns),
                *("| " + " | ".join(str(f(i)).replace("|", "/").strip() for _, f in columns) + " |" for i in rows)]

    def get(k):
        return lambda i: i.get(k) or ""

    out = [INTRO.rstrip()]
    out += table("Waiting on Riccardo", "Nobody else can settle these.", [("Question", link), ("What is needed", get("needs"))], ("waiting",))
    out += table("Running or queued", "Worked on at night, one at a time.",
                 [("Question", link), ("What it could change", get("could_change")), ("Status", get("status")), ("Solving left", _hours)], RUNS_AT_NIGHT)
    for title, note, state in (("Ready for a cloud session", "Not started. One session per row, all can run at once. The steps are under \"Cloud job\" in the file.", "ready"),
                               ("Running elsewhere", "Started by Riccardo in the cloud. The result comes in as a branch.", "running")):
        jobs = [(i, j) for i in items for j in i.get("elsewhere") or [] if j["state"] == state]
        if jobs:
            out += [f"\n## {title}\n", note + "\n", "| Question | Job | Where | Branch |", "|---|---|---|---|", *(f"| {link(i)} | {j['job']} | {j['where']} | {j['branch']} |" for i, j in jobs)]
    out += table("Not started", "An idea has no pass rule or script yet. A blocked one needs something we do not have.",
                 [("Question", link), ("What it could change", get("could_change")), ("Status", get("status")), ("Needs", get("needs"))], ("idea", "blocked"))
    out += table("Answered", "The decision is what the project did about the answer.",
                 [("Question", link), ("Answer", get("answer")), ("Decision", get("decision")), ("Date", get("answered"))], ("answered",))
    return "\n".join(out) + "\n"


def main() -> int:
    items = load()
    bad = [e for i in items for e in errors(i)] + unlogged(items, DECISIONS.read_text()) + not_saved()
    if bad:
        print("\n".join(bad))
        return 1
    BOARD.write_text(render(items))
    print(f"{BOARD}: {len(items)} investigations")
    refs = subprocess.run(["git", "branch", "-r", "--list", "origin/results/*", "--format=%(refname:lstrip=3)"], capture_output=True, text=True, cwd=HERE).stdout.split()
    for w in unlisted(items, refs):
        print("warning:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
