"""The hearing page's data, built on the server (#68).

The page's templates and scripts name no speaker and hold no words of their own: everything
they show about the case comes from here, built from case.py, outputs.py and labels.py. Models,
text, verdicts and usage come later, from the hearing's events.

The package is split by job:

- data.py: build_page_data (the cast, headings, count label, words, demo flag, events URL) and
  build_not_found_data.
- avatars.py: the avatar file for a speaker, if there is one, and the initials shown otherwise.

Import from the package (`from verdikt.page import build_page_data`); the files are details.
"""

from verdikt.page.avatars import AVATARS_DIR, find_avatar, initials_for
from verdikt.page.data import build_not_found_data, build_page_data

__all__ = [
    "AVATARS_DIR",
    "build_not_found_data",
    "build_page_data",
    "find_avatar",
    "initials_for",
]
