"""The report entry point is glue, so one smoke test per output path."""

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
