# Design

## Context

See proposal.md for the why. Today `FakeClient.stream()` (`llm/fake.py`) gets the model, the messages and the answer format, nothing about the speaker. Each section draws up to two sentences on its own, with no memory of earlier sections: 13 sentences for an argument from a pool of 8, and 10 to 14 for a ruling from a pool of 6.

## Goals / Non-Goals

**Goals:** the fake client knows the side and which of the side's two advocates speaks, without reading a prompt; the smallest change to the shared client interface.

**Non-Goals:** different lines for the three judges; demo text that knows the case's facts; a web manifest, dark and light icon versions, or a script in the repo that makes icons.

## Decisions

### D1. The engine passes a "demo voice"

`llm/types.py` gets a small frozen dataclass, `DemoVoice(side: str, place: int)`, exported by the package. `stream()` takes `voice: DemoVoice | None = None`, next to `output_format`.

- `hearing/engine.py` builds it from the case when it creates each advocate's `_Speaker`: `side` is `rep.seat.value`, `place` is the advocate's index in `case.representatives_for(rep.seat)`. The voice belongs to the speaker, not the model, so it survives repairs, spares and single-model mode.
- Judges have no voice.
- `OpenRouterClient.stream()` accepts it and ignores it, as it does `output_format`. A test compares the request bodies.
- `llm` still needs no import from `case`: the side is plain text.

Alternatives: reading the side from the prompt (a prompt edit would break it silently); a model-to-side map given to the client (one client serves every hearing, and the lineup changes each time); remembering sentences already used (the shared client would need memory per hearing).

### D2. The sentences, and the split

A new file, `llm/fake_text.py`, holds only text: passages by side, then by section key. A passage is one sentence for the Position and two for every other section, so an objection always keeps its own answer.

The split is by position in the list: `passages[place % 2 :: 2]`. Place 0 gets numbers 1, 3, 5 and place 1 gets 2, 4, 6.

| Section | Needed | Place 0 | Place 1 |
|---|---|---|---|
| Position | 1 | 2 | 2 |
| Argument | 3 | 3 | 3 |
| Strongest point against you | 1 | 2 | 1 |
| Doubt | 1 | 2 | 1 |
| Closing | 1 | 2 | 1 |

Each section takes what it needs with `rng.sample`, so nothing repeats. `% 2` keeps a case with more than two advocates on a side working, though there lines could repeat; this case has two.

Checked in a scratch copy: 300 hearings, both modes, 52 advocate sentences each, all different.

Without a voice (the fake client's own tests), an argument is made as today.

### D3. Rulings draw from one shuffled list

A ruling shuffles the 14 neutral sentences once and takes two for each passage. It needs at most 14 (Main principle 1, Reasons 4, Strongest objection 1, Doubt 1, times two). A test ties the pool's size to the judge format, so a later format change fails loudly. `[SIMULATED]` stays at the start of the first free text.

### D4. The fingerprint tests

`tests/test_llm_fake.py` holds one recorded fingerprint for plain speech, arguments and rulings together. It is split in two: plain speech and voiceless arguments, recorded **before** the code changes, prove those did not move; rulings and voiced arguments are recorded after.

### D5. The icon files and their addresses

The files go in `static/icons/`, beside `avatars/` and `snow/`. `icon.svg` is the owner's drawing, exactly:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
  <rect width="32" height="32" rx="7" fill="#0e141b"/>
  <g stroke="#d6b04f" stroke-width="2.4" fill="none"><path d="M16 6v19M10 26h12M6 10h20M8 10l-4 8M8 10l4 8M24 10l-4 8M24 10l4 8"/></g>
  <path d="M3 18h10a5 4 0 0 1-10 0zM19 18h10a5 4 0 0 1-10 0z" fill="#d6b04f"/>
</svg>
```

- The PNG (180 px) and the ICO (one 32 px PNG inside an ICO header) are made once from that SVG, with headless Chrome and a few lines of standard-library Python in the scratch folder. The steps are written in ui-polish.md. No new dependency.
- `base.html` links them in this order: the ICO with `sizes="32x32"`, the SVG, the Apple icon. In Chrome 159 this order fetches only the SVG.
- One handler in `main.py` serves the three root addresses through the same `NoCacheStaticFiles` object that `/static` uses (`get_response`), so ETag, 304 and `no-cache` come for free. The routes stay out of the API schema.
- An SVG can't read `tokens.css`, so a test ties its two colors to the tokens, as the snow tiles' test does.

## Risks / Trade-offs

- [The second advocate of each side has exactly three points and one passage in three sections, so those lines are the same in every hearing; only the Position and the order of the points vary] → accepted: it follows from the split with no new sentences.
- [The scales' thin lines blur at 16 px] → the owner sees a 16 px preview during the build, before the files are committed.
- [Safari's icon requests come from WebKit's documents and bug reports, not from a test here] → the owner's Safari check, with the server log read for icon 404s. Safari caches icons, so use a private window.
- [The fixtures' diff is large, and some simulated verdicts in them flip, because the judges read different arguments] → made only by the generator. In the scratch trial of the advocates' and judges' text the Node tests stayed green.
- [A HEAD request to a root address gets 405] → the same as every page today (B126, step 11).

## The approved sentences

Numbers give the split: odd ones go to the side's first advocate, even ones to the second.

### Defense

**Position**
1. The killing was justified, because it was a last resort against a grave danger that could be seen coming.
2. The killing was justified, because nothing else at hand was likely to stop more people from dying.
3. The killing was justified, because waiting for certainty would have put many other lives at risk.
4. The killing was justified, because protecting people from a grave danger can outweigh even a sworn duty.

**Argument**
1. The danger did not come from nowhere. What had already been done was the best guide to what might come next.
2. The court should ask what could sensibly be expected at that moment. Nobody who has to choose in time can wait for proof.
3. An alternative counts only if it could really have worked. A plan that fails against overwhelming force can cost more lives than it saves.
4. The scale of the possible harm matters. One life is a terrible price, but many other lives may have been at stake.
5. Ordinary checks on power work only while someone can enforce them. When none are left, the duty to protect others does not disappear.
6. The reason for the act matters. Trying to stop a grave harm is not the same as seeking revenge or power.

**Strongest point against you**
1. No one gave permission for this killing, and that is a serious objection. But when no one is left to ask, doing nothing is also a choice with victims.
2. The danger lay in the future, and a prediction can be wrong. But this one rested on what had already happened, not on fear alone.
3. Killing someone who is not attacking is very hard to defend. But a threat to others can be real even when no blow is being struck.

**Doubt**
1. What if there was still time to try something else? If a safer way could really have worked, this case would look very different.
2. It is unclear how soon more harm would have come. If it was far off, the case for acting at once would be weaker.
3. What if the killing led to more fighting instead of less? That is only a guess, but it would count against this act.

**Closing**
1. This was a grave act, and no one should call it a good one. I ask the court to weigh it against the harm it was meant to prevent.
2. Judge this choice by what could be known then, not by what is easy to say later. Seen that way, it was tragic, but it was right.
3. No choice was free of blame. This one put the safety of many people first, and I leave the verdict to the judges.

### Prosecution

**Position**
1. The killing was not justified, because no one person may be accuser, judge and executioner at once.
2. The killing was not justified, because it rested on a guess about the future and not on an attack under way.
3. The killing was not justified, because it was never shown that every other way to stop the danger would fail.
4. The killing was not justified, because a life was taken with no warning and no chance to answer.

**Argument**
1. Fear of what someone may do is not proof of what they will do. The graver the act, the stronger the reasons for it must be.
2. There was no public process of any kind. A decision this serious should not be made by one person in private.
3. A last resort means that the other ways were tried or were clearly hopeless. It is not enough to say that they looked difficult.
4. Ending a life ends every chance to change course. A mistake of this kind can never be put right.
5. If this act is allowed, anyone who feels sure enough may do the same. A rule like that protects no one.
6. A good aim does not make every method right. The way a thing is done is part of what the court must judge.

**Strongest point against you**
1. The harm already done was terrible, and people had good reason to be afraid. But past wrongs call for judgment in the open, not for a private killing.
2. Opposing such power openly would have been dangerous. But danger to those who object does not give one of them the right to kill.
3. The usual institutions had broken down, and that is a fair point. But when rules are weak, acting alone weakens them further.

**Doubt**
1. What if more killing really was very close? If that could be shown, the case against this act would be weaker.
2. It is unclear whether any other way could have worked in time. If none could, the judges would face a harder choice.
3. What if waiting had cost many more lives? That is only a guess, but it cannot be ignored.

**Closing**
1. Fear and grief can explain an act, but they do not excuse it. I ask the court to hold to the rule that no one may kill on a guess.
2. Nobody has to deny the wrongs that came before to see that this was wrong too. One grave wrong does not make the next one right.
3. Power must answer to more than one person's judgment, and so must those who oppose it. I leave the verdict to the judges.

### Judges (8 new, after the 6 there today)

1. What the act was meant to prevent matters, and so does the way it was done.
2. A prediction can support a decision, but it has to be labeled as a prediction.
3. An alternative counts only if it could really have worked in the time there was.
4. The harm already done and the value of the life taken must both be counted.
5. A different reading of how close the danger was could change this answer.
6. The reasons given must hold for anyone in the same position, not only for this person.
7. A good aim and a doubtful method have to be looked at together.
8. The arguments agree on what happened and differ on what it called for.
