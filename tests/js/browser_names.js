// The check that a pure module names no browser object, shared by the hearing page's and the
// snow button's tests. Not a test file itself: importing a test file would run its tests again.

const BROWSER = /\b(document|window|EventSource|localStorage|sessionStorage|navigator|location)\b/g;

export function browserNames(source) {
  const code = source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|\s)\/\/.*$/gm, "$1");
  return code.match(BROWSER) ?? [];
}
