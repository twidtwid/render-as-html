// Resolve structured reader intent, not a keyword guess over private source text.
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const {shapes} = JSON.parse(fs.readFileSync(new URL('../contracts/shapes.json', import.meta.url)));

export function route({override, task, schema, schema_version, researchComplete}) {
  if (override) return shapes.find(row => row.id === override)?.id ?? null;
  if ([schema_version, schema].some(s => typeof s === 'string' && s.startsWith('podcast-transformer/'))) return 'podcast';
  if (researchComplete === true) return 'last30days';
  if (task === 'select items') return 'document';
  return shapes.find(row => row.task === task)?.id ?? null;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const id = route(JSON.parse(process.argv[2] || '{}'));
  console.log(id || 'ask');
}
