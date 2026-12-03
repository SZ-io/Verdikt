"""The repair request: one more turn for an answer that could not be read back."""

from verdikt.answers import ParseResult
from verdikt.llm import Message
from verdikt.outputs import OutputFormat
from verdikt.prompts.shared import format_instructions


def repair_messages(
    messages: list[Message], bad_reply: str, result: ParseResult, fmt: OutputFormat
) -> list[Message]:
    """The repair request for an answer that could not be read back: one more turn.

    The model sees the same messages, its own broken reply, then the problems (errors only:
    warnings never need a repair) and the answer format again. A new list is returned; the
    original messages are not changed. Running the repair is the hearing engine's job (step 8).
    """
    if not result.errors:
        raise ValueError("Only an answer with errors needs a repair request.")
    request = "\n\n".join(
        [
            "Your answer could not be read, for these reasons:\n"
            + "\n".join(f"- {problem.message}" for problem in result.errors),
            "Write the whole answer again, in the answer format below. Change only what is "
            "needed to fix these problems.",
            format_instructions(fmt),
        ]
    )
    return [
        *messages,
        {"role": "assistant", "content": bad_reply},
        {"role": "user", "content": request},
    ]
