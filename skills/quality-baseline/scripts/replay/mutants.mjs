// Mutants of the given lines of a TypeScript file, as JSON [{line, kind, start, end, text}].
// usage: node mutants.mjs <node_modules> <file.ts> <line,line,...>
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

const [, , modules, file, lines] = process.argv;
const ts = createRequire(path.resolve(modules, "x.js"))("typescript");
const wanted = new Set(lines.split(",").map(Number));
const source = ts.createSourceFile(file, fs.readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true);
const K = ts.SyntaxKind;
const mutants = [];

const SWAPS = {
  [K.EqualsEqualsEqualsToken]: "!==",
  [K.ExclamationEqualsEqualsToken]: "===",
  [K.LessThanToken]: "<=",
  [K.LessThanEqualsToken]: "<",
  [K.GreaterThanToken]: ">=",
  [K.GreaterThanEqualsToken]: ">",
  [K.AmpersandAmpersandToken]: "||",
  [K.BarBarToken]: "&&",
  [K.PlusToken]: "-",
  [K.MinusToken]: "+",
  [K.AsteriskToken]: "/",
  [K.SlashToken]: "*",
};

function replace(node, kind, text) {
  const start = node.getStart(source);
  const line = source.getLineAndCharacterOfPosition(start).line + 1;
  if (wanted.has(line)) mutants.push({ line, kind, start, end: node.end, text });
}

// `a + "b"` is a concatenation: turning it into a subtraction is noise.
const isText = (n) =>
  ts.isStringLiteralLike(n) ||
  ts.isTemplateExpression(n) ||
  (ts.isBinaryExpression(n) && (isText(n.left) || isText(n.right))) ||
  (ts.isParenthesizedExpression(n) && isText(n.expression));

function visit(n) {
  if (ts.isTypeNode(n) || ts.isInterfaceDeclaration(n) || ts.isTypeAliasDeclaration(n) || ts.isImportDeclaration(n)) return;
  if (ts.isIfStatement(n) || ts.isWhileStatement(n)) {
    replace(n.expression, "cond-false", "false");
    if (ts.isIfStatement(n)) replace(n.expression, "cond-true", "true"); // `while (true)` would only time out
  }
  if (ts.isConditionalExpression(n)) {
    replace(n.condition, "cond-false", "false");
    replace(n.condition, "cond-true", "true");
  }
  if (ts.isBinaryExpression(n)) {
    const swap = SWAPS[n.operatorToken.kind];
    if (swap && !(n.operatorToken.kind === K.PlusToken && isText(n))) replace(n.operatorToken, "operator", swap);
  }
  if (ts.isPrefixUnaryExpression(n) && n.operator === K.ExclamationToken) replace(n, "drop-not", n.operand.getText(source));
  if (n.kind === K.TrueKeyword) replace(n, "bool", "false");
  if (n.kind === K.FalseKeyword) replace(n, "bool", "true");
  if (ts.isPropertyAccessExpression(n) && (n.name.text === "some" || n.name.text === "every"))
    replace(n.name, "some-every", n.name.text === "some" ? "every" : "some");
  if (ts.isExpressionStatement(n) && ts.isCallExpression(n.expression) && n.expression.expression.kind !== K.SuperKeyword)
    replace(n, "drop-call", ";");
  if (ts.isReturnStatement(n) && n.expression) replace(n.expression, "return-undef", "undefined");
  ts.forEachChild(n, visit);
}

visit(source);
console.log(JSON.stringify(mutants));
