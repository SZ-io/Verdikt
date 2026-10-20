from verdikt import lineup_demo


def test_demo_runs_offline(capsys):
    lineup_demo.main()
    printed = capsys.readouterr().out

    assert "Seed 1" in printed
    assert "Seed 2" in printed
    assert "->" in printed  # the substitution line
    assert all(len(line) <= 88 for line in printed.splitlines())
