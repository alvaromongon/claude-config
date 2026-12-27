// Lists the test()/it() calls of each file with the lines they span: argv = node_modules dir, files...
import { createRequire } from "node:module"; import { readFileSync } from "node:fs";
const ts = createRequire(process.argv[2] + "/")("typescript"); const out = {};
const esc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const rx = (n) => !n ? "[\\s\\S]*" : ts.isStringLiteralLike(n) ? esc(n.text) : ts.isTemplateExpression(n) ? esc(n.head.text) + n.templateSpans.map((x) => "[\\s\\S]*" + esc(x.literal.text)).join("") : ts.isBinaryExpression(n) ? rx(n.left) + rx(n.right) : "[\\s\\S]*";
for (const f of process.argv.slice(3)) { const s = ts.createSourceFile(f, readFileSync(f, "utf8"), ts.ScriptTarget.Latest, true); const r = [];
  const walk = (n) => { if (ts.isCallExpression(n)) { let c = n.expression; const only = c.getText(s);
      if (/^(test|it)(\.(skip|only|todo))?$/.test(only)) r.push({ line: s.getLineAndCharacterOfPosition(n.getStart(s)).line + 1, end: s.getLineAndCharacterOfPosition(n.end).line + 1, rx: "^" + rx(n.arguments[0]) + "$" }); }
    ts.forEachChild(n, walk); }; walk(s); out[f] = r; }
console.log(JSON.stringify(out));
