const MARKER = /^\s*\/\*\s*scaffold:([a-z0-9-]+):(begin|end)\b[^*]*\*\/\s*$/;

// Returns Map(name -> text). Throws on any unpaired or duplicated marker.
export function readParts(text, label) {
  const lines = text.split('\n');
  const open = new Map();   // name -> index of its begin line
  const parts = new Map();  // name -> [beginIndex, endIndex]
  lines.forEach((line, i) => {
    const m = line.match(MARKER);
    if (!m) return;
    const [, name, edge] = m;
    const where = `${label}:${i + 1}`;
    if (edge === 'begin') {
      if (open.has(name) || parts.has(name)) throw Error(`duplicate marker scaffold:${name}:begin at ${where}`);
      open.set(name, i);
    } else {
      if (!open.has(name)) throw Error(`marker scaffold:${name}:end at ${where} has no scaffold:${name}:begin before it`);
      parts.set(name, [open.get(name), i]);
      open.delete(name);
    }
  });
  for (const [name, i] of open) {
    throw Error(`marker scaffold:${name}:begin at ${label}:${i + 1} has no matching scaffold:${name}:end`);
  }
  const out = new Map();
  for (const [name, [b, e]] of parts) {
    // A part may enclose another part's markers; those lines are not content.
    out.set(name, lines.slice(b + 1, e).filter(l => !MARKER.test(l)).join('\n'));
  }
  return out;
}
