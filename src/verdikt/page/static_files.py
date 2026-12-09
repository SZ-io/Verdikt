"""The static files (CSS, the pages' scripts, avatars), served so a deploy shows at once (B125).

Without a Cache-Control header a browser guesses how long to keep each file and reuses it
without asking, while the HTML is always fetched fresh: after a deploy a returning visitor got
the new page with the old CSS. "no-cache" does not mean "do not store": the browser keeps the
file but asks the server each time, sending its ETag or date, and an unchanged file costs only
a 304 with no body. ETag and Last-Modified stay as Starlette sets them.

Never "no-store": it would also turn off the back-forward cache the start form relies on.
"""

import os

from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

STATIC_CACHE_CONTROL = "no-cache"


class NoCacheStaticFiles(StaticFiles):
    """StaticFiles whose every file reply, 200 or 304, says Cache-Control: no-cache."""

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        # super() returns the file, or a 304 when the browser's copy is still current; both
        # pass through here, so both get the header.
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers["Cache-Control"] = STATIC_CACHE_CONTROL
        return response
