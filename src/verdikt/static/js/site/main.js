// The script of the pages with no script of their own (#99): the Characters page, the past
// hearings page and the message pages. It only sets up the snow button. The home page and a
// hearing's page load their own script instead, which does this too.

import { setupSnowToggle } from "../snow/toggle.js";

setupSnowToggle(document, window);
