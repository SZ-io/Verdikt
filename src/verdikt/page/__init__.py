"""The pages' data, built on the server: the hearing page (#68), the start form (#76), the
past hearings page (#85) and the Characters page (#93).

The page's templates and scripts name no speaker and hold no words of their own: everything
they show about the case comes from here, built from case.py, outputs.py and labels.py. Models,
text, verdicts and usage come later, from the hearing's events.

The package is split by job:

- data.py: build_page_data (the cast, headings, count label, words, offline flag, events and
  export URLs),
  and the message pages' data: build_not_found_data (its text follows the storage state,
  not_found_text) and build_message_data (the reopen error pages).
- start.py: build_start_data (the home page's start forms: modes, default mode, the start and state
  URLs, whether real hearings are known to be not open, words).
- past.py: the past hearings page (#85): parse_page (checked before the store), each row's
  text (kind_text, count_text, cost_text, money, started_text) and build_past_data. It takes the
  store's summaries through a protocol, so this package never imports the storage package.
- speakers.py: build_speakers, the one speaker list (#93) that the hearing page, the home
  page's portrait row and the Characters page all draw from.
- characters.py: build_characters_data, the Characters page's groups (#93): each seat, then the
  judges, every speaker with its public description.
- avatars.py: the avatar file for a speaker, if there is one, and the initials shown otherwise.
- static_files.py: NoCacheStaticFiles, the /static mount, whose replies say Cache-Control:
  no-cache, so a returning visitor gets each file again after a deploy (B125).

Import from the package (`from verdikt.page import build_page_data`); the files are details.
"""

from verdikt.page.avatars import AVATARS_DIR, find_avatar, initials_for
from verdikt.page.characters import build_characters_data
from verdikt.page.data import (
    build_message_data,
    build_not_found_data,
    build_page_data,
    not_found_text,
)
from verdikt.page.past import (
    MAX_PAGE,
    PAGE_SIZE,
    PAST_URL,
    PastKind,
    build_past_data,
    cost_text,
    count_text,
    kind_text,
    money,
    page_url,
    parse_page,
    started_text,
)
from verdikt.page.speakers import build_speakers
from verdikt.page.start import build_start_data
from verdikt.page.static_files import STATIC_CACHE_CONTROL, NoCacheStaticFiles

__all__ = [
    "AVATARS_DIR",
    "MAX_PAGE",
    "PAGE_SIZE",
    "PAST_URL",
    "STATIC_CACHE_CONTROL",
    "NoCacheStaticFiles",
    "PastKind",
    "build_characters_data",
    "build_message_data",
    "build_not_found_data",
    "build_page_data",
    "build_past_data",
    "build_speakers",
    "build_start_data",
    "cost_text",
    "count_text",
    "find_avatar",
    "initials_for",
    "kind_text",
    "money",
    "not_found_text",
    "page_url",
    "parse_page",
    "started_text",
]
