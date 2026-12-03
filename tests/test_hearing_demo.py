from verdikt.answers import COUNT_LABEL
from verdikt.case import CASE
from verdikt.demos import hearing as hearing_demo


def test_the_demo_runs_a_full_hearing_offline(capsys):
    # The suite blocks the network (conftest.py), so passing here means no request was made.
    hearing_demo.main([])
    printed = capsys.readouterr().out

    assert "Mode multi, seed 1" in printed
    for rep in CASE.representatives:
        assert f"== {rep.name} ({rep.seat.value})" in printed
    for judge in CASE.judges:
        assert f"== {judge.label}" in printed
    assert printed.count("Position: ") == len(CASE.representatives)
    assert printed.count("\nVerdict: ") == len(CASE.judges)
    assert f"{COUNT_LABEL}: " in printed
    assert "Repair requested" not in printed and "Switch:" not in printed
    assert "$0.0000 (simulated)" in printed


def test_the_demo_shows_a_repair_and_a_switch(capsys):
    hearing_demo.main(["--failures", "--seed", "2"])
    printed = capsys.readouterr().out

    assert "Mode multi, seed 2" in printed
    assert "Repair requested for " in printed
    assert "Switch: " in printed and "(provider)" in printed
    assert f"{COUNT_LABEL}: " in printed
    assert "The hearing failed" not in printed
