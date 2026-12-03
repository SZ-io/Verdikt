from verdikt.answers import COUNT_LABEL
from verdikt.case import CASE
from verdikt.demos import fake as fake_demo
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
    assert printed.count("Read back: OK, 5 sections, 0 warnings") == 1 + len(CASE.judges)
    assert "FAILED" not in printed
    count_line = next(line for line in printed.splitlines() if line.startswith(COUNT_LABEL))
    assert count_line.endswith("not given")
    assert all(len(line) <= fake_demo.WIDTH for line in printed.splitlines())
