"""The machine comparison: a wrong answer or a cut-off solve must not count as a machine that works."""
import json
import sys

import pytest

from investigations import bench


@pytest.mark.parametrize("factor, steps, code", [(1.0, 60, 0), (1.002, 60, 1), (1.0, 41, 1)])
def test_only_the_right_answer_and_a_full_solve_count(monkeypatch, tmp_path, factor, steps, code):
    saved = json.loads(bench.slim.OUT.read_text())["0.5"]["3.847"]["r_th_k_per_w"]

    def run(case, cores):
        (case / "log.solver").write_text("Time = 1\n" * steps)
        return {"r_th_k_per_w": saved * factor, "seconds": 1.0, "n_cells": 10}

    def prepare(*a, case, **k):
        case.mkdir()
        return case

    monkeypatch.setattr(bench, "docker_works", lambda: True)
    monkeypatch.setattr(bench, "prepare", prepare)
    monkeypatch.setattr(bench, "run", run)
    monkeypatch.setattr(bench, "OUT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["bench", "--name", "test"])
    assert bench.main() == code
    assert json.loads((tmp_path / "test.json").read_text())["name"] == "test"
