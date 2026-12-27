// Writes one JSON line per test result, with the kind of error behind each failure.
const root = (e) => { let x = e, d = 0; while (x?.cause && typeof x.cause === "object" && d++ < 5) x = x.cause; return x; };
export default async function* (source) {
  for await (const { type, data } of source) {
    if (type === "test:pass" || type === "test:fail") {
      const e = data.details?.error, r = e && root(e);
      yield JSON.stringify({ t: type, name: data.name, nesting: data.nesting, file: data.file, line: data.line, kind: data.details?.type,
        skip: data.skip, todo: data.todo, ms: data.details?.duration_ms, ftype: e?.failureType,
        code: r?.code, ename: r?.name, msg: (typeof e?.cause === "string" ? e.cause : r?.message ?? "").slice(0, 600), exit: e?.exitCode }) + "\n";
    } else if (type === "test:stderr") yield JSON.stringify({ t: "stderr", file: data.file, msg: data.message.slice(0, 3000) }) + "\n";
  }
}
