"""The fake client's sentences: text only, no logic.

They are deliberately general: the fake client does not read the case file, so they name nobody
from the case and only have to read like a turn in a hearing. Nothing here refers to an earlier
speaker, because each advocate argues alone.
"""

# For plain speech, and for an argument asked for without a demo voice (tests only).
SPEECH_SENTENCES = (
    "The agreed facts have to be read together, not one at a time.",
    "The question is not whether the harm was terrible, but whether this act was necessary.",
    "A safer alternative must be shown to have been realistic, not merely imaginable.",
    "Lack of formal authority matters, but it does not settle the question by itself.",
    "The danger has to be judged by what was known at the moment, not by hindsight.",
    "The scale of the threatened harm cannot be left out of the analysis.",
    "I ask the court to weigh each fact as it stood at the time.",
    "Necessity is a narrow defense and must be shown, not assumed.",
)

# Judge sentences are neutral: a judge belongs to no side, and they fit either verdict. A ruling
# takes two for each passage and never repeats one, so there must be enough for the longest ruling.
JUDGE_SENTENCES = (
    "One party argues that the threatened harm was grave enough to require immediate action.",
    "Another party argues that safer alternatives were never shown to be unavailable.",
    "The agreed facts must be read together, not one at a time.",
    "The danger must be judged by what was known at the moment, not by hindsight.",
    "Lack of formal authority is relevant, but it does not settle the question alone.",
    "The answer turns on whether the act was necessary, not merely understandable.",
    "What the act was meant to prevent matters, and so does the way it was done.",
    "A prediction can support a decision, but it has to be labeled as a prediction.",
    "An alternative counts only if it could really have worked in the time there was.",
    "The harm already done and the value of the life taken must both be counted.",
    "A different reading of how close the danger was could change this answer.",
    "The reasons given must hold for anyone in the same position, not only for this person.",
    "A good aim and a doubtful method have to be looked at together.",
    "The arguments agree on what happened and differ on what it called for.",
)

# Each side's own sentences, by side (DemoVoice.side) and then by section key (outputs.py). One
# entry is a whole passage: one sentence for the Position, two for every other section, so an
# objection always keeps its own answer.
#
# The order matters: a side's two advocates split each list between them. The first takes
# entries 1, 3, 5 and the second 2, 4, 6, so no sentence shows twice in a hearing. Each half needs
# as many entries as its section has items (three points in the Argument, one elsewhere).
ADVOCATE_PASSAGES: dict[str, dict[str, tuple[str, ...]]] = {
    "defense": {
        "position": (
            (
                "The killing was justified, because it was a last resort against a grave danger "
                "that could be seen coming."
            ),
            (
                "The killing was justified, because nothing else at hand was likely to stop more "
                "people from dying."
            ),
            (
                "The killing was justified, because waiting for certainty would have put many "
                "other lives at risk."
            ),
            (
                "The killing was justified, because protecting people from a grave danger can "
                "outweigh even a sworn duty."
            ),
        ),
        "argument": (
            (
                "The danger did not come from nowhere. What had already been done was the best "
                "guide to what might come next."
            ),
            (
                "The court should ask what could sensibly be expected at that moment. Nobody who "
                "has to choose in time can wait for proof."
            ),
            (
                "An alternative counts only if it could really have worked. A plan that fails "
                "against overwhelming force can cost more lives than it saves."
            ),
            (
                "The scale of the possible harm matters. One life is a terrible price, but many "
                "other lives may have been at stake."
            ),
            (
                "Ordinary checks on power work only while someone can enforce them. When none are "
                "left, the duty to protect others does not disappear."
            ),
            (
                "The reason for the act matters. Trying to stop a grave harm is not the same as "
                "seeking revenge or power."
            ),
        ),
        "strongest_point_against": (
            (
                "No one gave permission for this killing, and that is a serious objection. But "
                "when no one is left to ask, doing nothing is also a choice with victims."
            ),
            (
                "The danger lay in the future, and a prediction can be wrong. But this one rested "
                "on what had already happened, not on fear alone."
            ),
            (
                "Killing someone who is not attacking is very hard to defend. But a threat to "
                "others can be real even when no blow is being struck."
            ),
        ),
        "doubt": (
            (
                "What if there was still time to try something else? If a safer way could really "
                "have worked, this case would look very different."
            ),
            (
                "It is unclear how soon more harm would have come. If it was far off, the case for "
                "acting at once would be weaker."
            ),
            (
                "What if the killing led to more fighting instead of less? That is only a guess, "
                "but it would count against this act."
            ),
        ),
        "closing": (
            (
                "This was a grave act, and no one should call it a good one. I ask the court to "
                "weigh it against the harm it was meant to prevent."
            ),
            (
                "Judge this choice by what could be known then, not by what is easy to say later. "
                "Seen that way, it was tragic, but it was right."
            ),
            (
                "No choice was free of blame. This one put the safety of many people first, and I "
                "leave the verdict to the judges."
            ),
        ),
    },
    "prosecution": {
        "position": (
            (
                "The killing was not justified, because no one person may be accuser, judge and "
                "executioner at once."
            ),
            (
                "The killing was not justified, because it rested on a guess about the future and "
                "not on an attack under way."
            ),
            (
                "The killing was not justified, because it was never shown that every other way to "
                "stop the danger would fail."
            ),
            (
                "The killing was not justified, because a life was taken with no warning and no "
                "chance to answer."
            ),
        ),
        "argument": (
            (
                "Fear of what someone may do is not proof of what they will do. The graver the "
                "act, the stronger the reasons for it must be."
            ),
            (
                "There was no public process of any kind. A decision this serious should not be "
                "made by one person in private."
            ),
            (
                "A last resort means that the other ways were tried or were clearly hopeless. It "
                "is not enough to say that they looked difficult."
            ),
            (
                "Ending a life ends every chance to change course. A mistake of this kind can "
                "never be put right."
            ),
            (
                "If this act is allowed, anyone who feels sure enough may do the same. A rule like "
                "that protects no one."
            ),
            (
                "A good aim does not make every method right. The way a thing is done is part of "
                "what the court must judge."
            ),
        ),
        "strongest_point_against": (
            (
                "The harm already done was terrible, and people had good reason to be afraid. But "
                "past wrongs call for judgment in the open, not for a private killing."
            ),
            (
                "Opposing such power openly would have been dangerous. But danger to those who "
                "object does not give one of them the right to kill."
            ),
            (
                "The usual institutions had broken down, and that is a fair point. But when rules "
                "are weak, acting alone weakens them further."
            ),
        ),
        "doubt": (
            (
                "What if more killing really was very close? If that could be shown, the case "
                "against this act would be weaker."
            ),
            (
                "It is unclear whether any other way could have worked in time. If none could, the "
                "judges would face a harder choice."
            ),
            (
                "What if waiting had cost many more lives? That is only a guess, but it cannot be "
                "ignored."
            ),
        ),
        "closing": (
            (
                "Fear and grief can explain an act, but they do not excuse it. I ask the court to "
                "hold to the rule that no one may kill on a guess."
            ),
            (
                "Nobody has to deny the wrongs that came before to see that this was wrong too. "
                "One grave wrong does not make the next one right."
            ),
            (
                "Power must answer to more than one person's judgment, and so must those who "
                "oppose it. I leave the verdict to the judges."
            ),
        ),
    },
}
