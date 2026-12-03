from verdikt.case import CASE
from verdikt.demos import prompts as prompts_demo


def test_demo_prints_every_speaker_offline(capsys):
    prompts_demo.main()
    printed = capsys.readouterr().out

    for rep in CASE.representatives:
        assert f"{rep.name} · argument" in printed
    for judge in CASE.judges:
        assert f"{judge.label} · ruling" in printed
    assert "Prompt version v6" in printed
    assert all(len(line) <= prompts_demo.WIDTH for line in printed.splitlines())


def test_demo_can_show_one_speaker(capsys):
    rep = CASE.representatives[0]
    prompts_demo.main(rep.key)
    printed = capsys.readouterr().out

    assert f"{rep.name} · argument" in printed
    assert CASE.representatives[1].name + " · argument" not in printed
    assert " · ruling" not in printed


def test_the_sample_arguments_fit_the_roster():
    assert [a.speaker_key for a in prompts_demo.SAMPLE_ARGUMENTS] == [
        rep.key for rep in CASE.representatives
    ]
