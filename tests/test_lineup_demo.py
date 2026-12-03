from verdikt.demos import lineup as lineup_demo


def test_demo_runs_offline(capsys):
    lineup_demo.main()
    printed = capsys.readouterr().out

    assert "Mode multi, seed 1" in printed
    assert "Mode multi, seed 2" in printed
    assert "Mode single, seed 1" in printed
    assert "fake/single-model-1 -> fake/single-model-2" in printed
    assert "Single-model with substitution: True" in printed
    assert "->" in printed  # the substitution line
    assert all(len(line) <= 88 for line in printed.splitlines())
