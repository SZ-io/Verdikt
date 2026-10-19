# How Verdikt works

This page explains the project in plain language, one part at a time. It grows as the project
grows: every step adds or updates its own section. Words in **bold** are explained in the
glossary at the bottom.

## Talking to the AI models (the LLM client)

### What it is

Verdikt runs a hearing where seven AI **models** speak: four characters argue and three judges
write opinions. Each of them is a different model, run by a different company. We reach all of
them through one service, OpenRouter, which passes our questions on to the right model.

The **LLM client** is the part of our code that makes those calls. ("LLM" means large language
model, the kind of AI that writes text.)

Think of it as the switchboard operator in an old office. Nobody else in the building dials out.
When someone needs to speak to the outside world, they hand their message to the operator, and
the operator places the call, waits for the answer, writes down how long the call took and what
it cost, and passes the answer back.

The code lives in [`src/verdikt/llm.py`](../src/verdikt/llm.py).

### Why only one part of the code talks to the AI

- **Money.** Every real call costs a little. With one door, there is one place to count and
  limit the spending.
- **Safety.** Calling OpenRouter needs a secret password, the **API key**. Only this one part
  ever touches it. It is never written to the logs, and it is removed from any error message.
- **Easy to swap.** The rest of the app does not care who answers, as long as the answer comes
  back in the same shape. That is what makes the fake client below possible.

### What the client does on each call

1. It sends the model the conversation so far. Models have no memory, so every speaker gets
   the full transcript each time and can answer what was actually said.
2. It sets a limit on how long the answer may be (a cap on **tokens**), including the hidden
   "thinking" some models do before they answer. This keeps each call cheap.
3. It receives the answer by **streaming**: word by word, as it is written, not all at once at
   the end. Later this lets the website show a speech appearing live.
4. At the end it records a short receipt: tokens in, tokens out, the cost, and how long it took.
5. If the service is busy or briefly broken, it waits and tries again (a **retry**), up to three
   times in total. Each wait is longer than the last, plus a small random extra so that many
   waiting callers do not all try again at the same moment. If the service says how long to
   wait, the client follows that. Once part of an answer has already arrived, it does not retry,
   because text already shown cannot be taken back; it reports the failure instead.

### The fake client

The **fake client** is a stand-in for the real models. It has exactly the same shape as the real
client, but it never goes on the internet. It writes a simulated answer on the spot, for free.

- Every fake answer is clearly labelled `[SIMULATED]`.
- The same question always gets the same answer, so tests give the same result every time.
- A fake speech quotes the start of the last message it received. This shows that each speaker
  really is given the transcript.
- When a judge is asked for an opinion, the fake client answers in the exact format a real
  judge must use: a small block of **JSON** with the decision (`justified` or `not_justified`)
  and the reasons. The `[SIMULATED]` label sits inside the reasons, so the JSON stays valid.

It exists for two reasons: testing (all our automatic tests use it, so they cost nothing and
need no internet) and demo mode.

### Demo mode

If the server has no API key, Verdikt runs in **demo mode**: it uses the fake client instead of
real models. Nothing is spent, and every answer is marked as simulated.

Right now the live site has no key, so it is in demo mode. A key will only be added after the
spending limits are built.

### Try it yourself

From the project folder, run:

```sh
uv run python -m verdikt.fake_demo
```

It works offline and costs nothing. It prints three things:

1. A fake opening speech from a prosecution-side speaker.
2. A fake reply from a defense-side speaker. Notice that it quotes the start of the first speech:
   it was given the transcript.
3. A fake judge opinion in JSON, followed by the same opinion read back as data, which proves
   the JSON is valid.

After each answer comes a receipt line, for example:

```
  -> 10 tokens in, 69 out, $0.0000, 0.1 ms, simulated=True
```

That reads: the question was about 10 tokens long, the answer about 69, it cost nothing, it took
a tenth of a millisecond, and it was simulated. (The fake client counts words as a stand-in for
tokens.) The model names, such as `fake/speaker-a`, are made up on purpose so they can never be
mistaken for real models.

### Not built yet

- Choosing which seven real models take part in a hearing.
- The hearing itself: the prompts, the speaking order and the rounds.
- Reading and checking the judges' opinions.
- Spending limits, rate limits and the daily cap.
- Showing any of this on the website.

Also, not every real model supports the JSON answer mode that judges use; a later step will
handle models that do not.

## Glossary

- **Model**: an AI program that reads text and writes a reply. Different companies make
  different models.
- **LLM**: large language model, the kind of model that writes text.
- **LLM client**: our code that sends questions to the models and brings the answers back.
- **API key**: a secret password that lets our server use OpenRouter. Whoever has it can spend
  money on our account, so it is kept only on the server.
- **Token**: a small piece of text, often a short word or part of a word. Models count, limit
  and charge by tokens.
- **Streaming**: receiving an answer bit by bit while it is being written, instead of waiting
  for the whole answer.
- **Retry**: trying a failed call again after a short wait.
- **JSON**: a simple, strict text format for data that a program can read reliably.
- **Fake client**: a stand-in for the real models that writes simulated answers offline, for
  free.
- **Demo mode**: how the site runs when it has no API key: it uses the fake client, so nothing
  is spent.
