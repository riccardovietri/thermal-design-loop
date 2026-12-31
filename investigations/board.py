"""The register of open questions. One Markdown file per investigation in this folder, YAML at the top, notes below.

    uv run python -m investigations.board          # check every file and rewrite README.md, the board
"""
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
BOARD = HERE / "README.md"
STATUS = ("active", "queued", "waiting", "idea", "blocked", "answered")  # waiting: on Riccardo. blocked: on something nobody here controls
RUNS_AT_NIGHT = ("active", "queued")
NIGHT_HOURS = 8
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
        items.append({**yaml.safe_load(head[1]), "id": path.name.split("-")[0], "file": path.name})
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
    cmds = [(r.get("branch"), r.get("cmd")) for r in item.get("runs") or []]
    if len(set(cmds)) < len(cmds):
        out.append("the same run is listed twice")
    return [f"{item['file']}: {e}" for e in out]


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
    out += table("Not started", "An idea has no pass rule or script yet. A blocked one needs something we do not have.",
                 [("Question", link), ("What it could change", get("could_change")), ("Status", get("status")), ("Needs", get("needs"))], ("idea", "blocked"))
    out += table("Answered", "The decision is what the project did about the answer.",
                 [("Question", link), ("Answer", get("answer")), ("Decision", get("decision")), ("Date", get("answered"))], ("answered",))
    return "\n".join(out) + "\n"


def main() -> int:
    items = load()
    bad = [e for i in items for e in errors(i)]
    if bad:
        print("\n".join(bad))
        return 1
    BOARD.write_text(render(items))
    print(f"{BOARD}: {len(items)} investigations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
