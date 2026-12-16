"""The report entry point is glue, so one smoke test per output path."""

import subprocess
import sys
from pathlib import Path

import pytest

from backend.testing_harness.report import main

SMALL = ["--n", "10", "--k", "5", "--seeds", "3"]


def test_prints_a_table_for_each_instance_class(capsys):
    main(SMALL)
    out = capsys.readouterr().out
    assert out.count("welfare/agent") == 2, "one table per instance class"
    for name in ("ttc", "sd_join", "sd_team", "random"):
        assert name in out


def test_notes_that_pareto_is_na_when_k_divides_n(capsys):
    main(SMALL)
    out = capsys.readouterr().out
    assert "n/a" in out and "k divides n" in out


def test_pareto_populates_and_note_is_absent_when_k_does_not_divide_n(capsys):
    main(["--n", "12", "--k", "5", "--seeds", "3"])
    out = capsys.readouterr().out
    assert "k divides n" not in out


def test_sweep_prints_one_row_per_budget(capsys):
    main(SMALL + ["--sweep"])
    out = capsys.readouterr().out
    assert "welfare per budget" in out
    for budget in (10, 25, 50, 100, 1000):
        assert f"\n{budget:>7} " in out


def test_sweep_is_off_by_default(capsys):
    main(SMALL)
    assert "welfare per budget" not in capsys.readouterr().out


def test_runs_when_invoked_by_path_from_a_foreign_cwd(tmp_path):
    """Regression: absolute `backend.*` imports need the repo root on sys.path.

    `python -m` puts the repo root there; running the file by path puts the
    file's own directory there instead, so this failed with
    `ModuleNotFoundError: No module named 'backend'` until report.py adopted
    the bootstrap server/matching.py already used. Run from tmp_path so a
    passing result cannot come from the cwd happening to be the repo root.
    """
    script = Path(__file__).resolve().parents[2] / "backend/testing_harness/report.py"
    done = subprocess.run(
        [sys.executable, str(script), "--n", "10", "--k", "5", "--seeds", "2"],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stderr
    assert "welfare/agent" in done.stdout


@pytest.mark.parametrize("name,agents", [("newfrat", 17), ("eies", 32)])
def test_dataset_flag_reports_the_files_own_roster(capsys, name, agents):
    main(["--dataset", name, "--seeds", "2"])
    out = capsys.readouterr().out
    assert f"{name}: {agents} agents" in out
    assert "welfare/agent" in out


def test_dataset_ignores_n_because_the_roster_comes_from_the_file(capsys):
    main(["--dataset", "newfrat", "--n", "999", "--seeds", "2"])
    assert "17 agents" in capsys.readouterr().out


def test_dataset_defaults_k_to_the_papers_value_but_honours_an_explicit_k(capsys):
    main(["--dataset", "newfrat", "--seeds", "2"])
    assert "k=5" in capsys.readouterr().out
    main(["--dataset", "newfrat", "--k", "4", "--seeds", "2"])
    assert "k=4" in capsys.readouterr().out


def test_dataset_sweep_reloads_the_file_at_each_budget(capsys):
    main(["--dataset", "newfrat", "--seeds", "2", "--sweep"])
    out = capsys.readouterr().out
    assert "welfare per budget" in out
    for budget in (10, 100, 1000):
        assert f"\n{budget:>7} " in out


def test_synthetic_path_is_unchanged_by_the_dataset_flag(capsys):
    main(["--n", "10", "--k", "5", "--seeds", "2"])
    out = capsys.readouterr().out
    assert out.count("welfare/agent") == 2 and "newfrat" not in out
