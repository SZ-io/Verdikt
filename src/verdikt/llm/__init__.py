"""The only package that talks to a language model provider.

The rest of the app asks for a reply through one interface, LLMClient, and gets text back piece
by piece, followed by one Usage record (tokens, cost, time taken). Two clients fill that role:

- OpenRouterClient sends the request to OpenRouter over the internet. It costs money.
- FakeClient makes up a simulated reply on the spot. It is offline, free and always gives the
  same answer to the same question. It is used for offline hearings and in every test.
  Given a script, it can also reply, fail or wait on cue for each model, so every failure the
  hearing must handle can be tested offline. Given a pace (DEMO_PACE_S), it pauses between the
  pieces of text, so an offline hearing can be watched as it streams.

Model names always come in as arguments. This package never picks a model.

The package is split by job:

- types.py: messages, Usage, DemoVoice, FailureKind, LLMError and the LLMClient interface.
- fake.py: FakeClient and the script steps (Answer, Reply, Fail, Hold).
- fake_text.py: the fake client's sentences, and nothing else.
- openrouter.py: OpenRouterClient.
- catalog.py: OpenRouter's live list of model ids (fetch_model_ids) and its cache (ModelCatalog).
- credit.py: the credit left on the key (fetch_credit) and its one-minute memory (CreditCheck).

Import from the package (`from verdikt.llm import FakeClient`); the files are details.
"""

from verdikt.config import HearingKind, Settings
from verdikt.llm.catalog import OPENROUTER_MODELS_URL, ModelCatalog, fetch_model_ids
from verdikt.llm.credit import OPENROUTER_KEY_URL, CreditCheck, CreditUnknown, fetch_credit
from verdikt.llm.fake import SIMULATED_MARKER, Answer, Fail, FakeClient, Hold, Reply, Step
from verdikt.llm.openrouter import OPENROUTER_URL, OpenRouterClient
from verdikt.llm.types import DemoVoice, FailureKind, LLMClient, LLMError, Message, Usage

__all__ = [
    "OPENROUTER_KEY_URL",
    "OPENROUTER_MODELS_URL",
    "OPENROUTER_URL",
    "SIMULATED_MARKER",
    "Answer",
    "CreditCheck",
    "CreditUnknown",
    "DemoVoice",
    "Fail",
    "FailureKind",
    "FakeClient",
    "Hold",
    "LLMClient",
    "LLMError",
    "Message",
    "ModelCatalog",
    "OpenRouterClient",
    "Reply",
    "Step",
    "Usage",
    "fetch_credit",
    "fetch_model_ids",
    "get_client",
]


def get_client(kind: HearingKind, settings: Settings) -> LLMClient:
    """The client for this kind of hearing: the fake one for offline hearings, paced by
    DEMO_PACE_S, or the real one, which needs a key and is never paced."""
    if kind is HearingKind.OFFLINE:
        return FakeClient(pace_s=settings.demo_pace_s)
    return OpenRouterClient(settings.openrouter_api_key.get_secret_value())
