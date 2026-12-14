"""A speaker's avatar: a file when one exists, otherwise initials computed here.

An avatar is decorative (the name is shown next to it), so the page hides it from screen
readers. The seven speakers' pictures are committed as static/avatars/<key>.jpg (#93): 512x512,
with no metadata segments (tests/test_page_data.py checks both). A file added or replaced there
is picked up with no code change.
"""

from pathlib import Path

AVATARS_DIR = Path(__file__).parents[1] / "static" / "avatars"
AVATARS_URL = "/static/avatars"
# SVG first: it stays sharp at any size. Then PNG, then JPEG (the committed photos, #93).
AVATAR_SUFFIXES = (".svg", ".png", ".jpg")


def find_avatar(key: str, avatars_dir: Path = AVATARS_DIR) -> str | None:
    """The URL of the speaker's avatar file (SVG, then PNG, then JPEG), or None if none."""
    for suffix in AVATAR_SUFFIXES:
        if (avatars_dir / f"{key}{suffix}").is_file():
            return f"{AVATARS_URL}/{key}{suffix}"
    return None


def initials_for(name: str, *, judge: bool = False) -> str:
    """The initials shown when a speaker has no avatar file.

    An advocate: the first letters of the first and last words of the name. A judge: the letter
    of the label, which is the part after the first word and before the dash ("Judge A — ..."
    gives "A"). Uppercase either way.
    """
    if judge:
        words = name.split("—")[0].split()[1:]
        return "".join(word[0] for word in words).upper()
    words = name.split()
    first, last = words[0], words[-1]
    return (first[0] + (last[0] if len(words) > 1 else "")).upper()
