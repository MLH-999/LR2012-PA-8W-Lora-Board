// cli-apply.js - apply ONE position the caller chose, verbatim.
//
//   lceda-pro invoke --session <id> --timeout 60000 --code-file cli-apply.js \
//     --args '{"textId":"...","x":904,"y":599}'
//
// No search, no heuristics: exactly the coordinates given. The result reports
// whether that position still collides with anything, so the caller can judge.
var a = (typeof __CLI__ !== "undefined" && __CLI__.args) || {};
if (!a.textId) return { ok: false, error: "args 需要 {textId, x, y}" };
return await external.figureCheck.applyFix({
  textId: a.textId,
  x: Number(a.x),
  y: Number(a.y),
  opts: a.opts || {},
});
