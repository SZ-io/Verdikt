from verdikt import prompts_demo
from verdikt.case import CASE


def test_demo_prints_every_speaker_offline(capsys):
    prompts_demo.main()
    printed = capsys.readouterr().out

    for rep in CASE.representatives:
        assert f"{rep.name} · opening" in printed
    for judge in CASE.judges:
        assert f"method of {judge.name} · opinion" in printed
    assert all(len(line) <= prompts_demo.WIDTH for line in printed.splitlines())


def test_demo_can_show_one_speaker_with_all_turns(capsys):
    rep = CASE.representatives[0]
    prompts_demo.main(rep.key)
    printed = capsys.readouterr().out

    assert f"{rep.name} · reply, round 2 of 3" in printed
    assert f"{rep.name} · closing" in printed
    assert CASE.representatives[1].name + " · opening" not in printed
    assert "method of" not in printed
