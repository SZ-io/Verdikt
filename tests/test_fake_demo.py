from verdikt import fake_demo
from verdikt.llm import FakeClient


async def test_demo_prints_short_lines_and_every_word(capsys):
    # Long lines get wrapped by the terminal, which can drop the space at the wrap point.
    long_message = "Write your argument on the question before the court. " * 5
    messages = [{"role": "user", "content": long_message}]

    text = await fake_demo._ask(FakeClient(), "fake/speaker-a", messages)
    printed = capsys.readouterr().out

    assert all(len(line) <= fake_demo.WIDTH for line in printed.splitlines())
    assert " ".join(text.split()) in " ".join(printed.split())


async def test_demo_runs_offline(capsys):
    await fake_demo.main()
    printed = capsys.readouterr().out

    assert "simulated=True" in printed
    assert (
        "Sections found: Position, Argument, Strongest point against you, Doubt, Closing" in printed
    )
    assert "Sections found: Verdict, Main principle, Reasons, Strongest objection, Doubt" in printed
    assert all(len(line) <= fake_demo.WIDTH for line in printed.splitlines())
