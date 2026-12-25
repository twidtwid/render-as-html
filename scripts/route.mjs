// Resolve structured reader intent from contracts/shapes.json (single source of truth).
import fs from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';

const { shapes } = JSON.parse(fs.readFileSync(new URL('../contracts/shapes.json', import.meta.url), 'utf8'));
const SHAPE_BY_ID = new Map(shapes.map(row => [row.id, row]));
const CLI_BIN = fileURLToPath(new URL('../bin/render-as-html', import.meta.url));
const PODCAST_BIN = fileURLToPath(new URL('../bin/render-podcast', import.meta.url));

function shellQuote(arg) {
  return /^[A-Za-z0-9_./:=+-]+$/.test(arg) ? arg : `'${arg.replaceAll("'", "'\\''")}'`;
}

// Tiny valid 1x1 PNG used only for minimal schema skeletons that require inline images.
const TINY_PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg==';

export function listShapes() {
  return shapes;
}

export function getShape(id) {
  return typeof id === 'string' && SHAPE_BY_ID.has(id) ? SHAPE_BY_ID.get(id) : null;
}

export function route({ override, task, schema, schema_version, researchComplete }) {
  if (override) return shapes.find(row => row.id === override)?.id ?? null;
  if ([schema_version, schema].some(s => typeof s === 'string' && s.startsWith('podcast-transformer/'))) return 'podcast';
  if (researchComplete === true) return 'last30days';
  if (task === 'select items') return 'document';
  return shapes.find(row => row.task === task)?.id ?? null;
}

function normalize(text) {
  return String(text ?? '')
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function hasPhrase(haystack, phrase) {
  const norm = normalize(phrase);
  if (!norm) return false;
  const escaped = norm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+');
  return new RegExp(`(?:^|\\s)${escaped}(?:\\s|$)`).test(haystack);
}

export function minimalSpec(shapeId) {
  const date = '2026-06-12';
  const specs = {
    editorial: {
      title: 'Site security assessment',
      date,
      dek: 'Key findings and prioritized recommendations from the Q2 review.',
      thesis: 'Three concrete configuration fixes eliminate the highest-risk gaps without redesigning the stack.',
      takeaways: [
        'Harden headers first: strict CSP and HSTS remove the most likely browser attack paths.',
        'Trim public endpoints: disable legacy debug routes before opening external access.',
      ],
      entities: [
        { id: 'edge', name: 'Edge proxy', category: 'Tools', note: 'Terminates TLS and enforces headers.' },
      ],
      sources: [
        { id: 'audit-log', label: 'Header scan output', note: 'Captured from staging environment.' },
      ],
      sections: [
        {
          id: 'headers',
          title: 'Response headers',
          claim: 'Missing CSP leaves inline script injection unmitigated',
          bullets: [
            'Current state: Edge proxy sends HSTS but omits Content-Security-Policy.',
            'Recommendation: Ship a nonce-based CSP in report-only mode first, then enforce.',
          ],
          entities: ['edge'],
          sources: ['audit-log'],
        },
      ],
    },
    document: {
      title: 'Reference architecture plan',
      description: 'Scope, milestones, and operational checklist for the rollout.',
      date,
      sections: [
        {
          id: 'scope',
          title: 'Scope and goals',
          paragraphs: [
            'Consolidate the service behind a single entry point and preserve existing URLs.',
          ],
          evidence: 'Benchmarks confirm zero added latency under peak traffic.',
        },
      ],
    },
    dashboard: {
      title: 'Weekly service inventory',
      date,
      subtitle: 'Active endpoints and latency',
      description: 'Filter and sort active services.',
      kpis: [{ label: 'Services', value: 1, detail: 'Active' }],
      categories: ['Core'],
      columns: [
        { key: 'name', label: 'Service', isLink: true },
        { key: 'p95', label: 'p95 ms', align: 'right', isMono: true, sortable: true },
      ],
      rows: [
        { id: 'api', category: 'Core', url: 'https://example.org/api', name: 'Gateway API', p95: 42, requests: 1200, note: '' },
      ],
      barChart: {
        title: 'Latency',
        items: [{ id: 'api', label: 'Gateway API', value: 42 }],
        metrics: [
          { key: 'p95', label: 'p95 ms', suffix: ' ms' },
          { key: 'requests', label: 'Requests' },
        ],
      },
    },
    comparison: {
      title: 'Choose a database engine',
      subtitle: 'Weighted comparison across three criteria',
      date,
      options: ['Postgres', 'SQLite'],
      criteria: [
        { id: 'ops', label: 'Operational simplicity', weight: 3, direction: 'higher' },
        { id: 'latency', label: 'Read latency (ms)', weight: 2, direction: 'lower', unit: 'ms' },
      ],
      scores: { ops: [7, 10], latency: [4, 1] },
      verdict: 'SQLite wins for single-node simplicity; Postgres wins when concurrent writers scale.',
    },
    timeline: {
      title: 'Release history',
      date,
      subtitle: 'Major milestones from prototype to launch.',
      eras: [
        {
          title: 'Launch',
          events: [
            { date, title: 'Initial release', body: 'Shipped deterministic builder and validation CLI.', tags: ['release'] },
          ],
        },
      ],
    },
    runbook: {
      title: 'Production cutover runbook',
      date,
      context: 'Production · UTC',
      subtitle: 'Sequential steps to verify and switch traffic safely.',
      steps: [
        { title: 'Verify health check', body: 'Confirm the standby instance responds HTTP 200.', command: 'curl -fsS https://example.org/health' },
      ],
    },
    'triage-board': {
      title: 'Q3 roadmap triage',
      date,
      context: 'Effort in engineering days',
      columns: [
        { id: 'now', title: 'Now' },
        { id: 'next', title: 'Next' },
        { id: 'later', title: 'Later' },
      ],
      budget: { column: 'now', limit: 10 },
      cards: [
        { id: 'cli', title: 'Unified CLI', body: 'Remove cwd assumptions.', column: 'now', cost: 3, note: 'High impact' },
      ],
    },
    developer: {
      title: 'Review parser refactor',
      date,
      context: 'PR #12',
      source: 'Code review',
      sourceUrl: 'https://example.org/pr/12',
      files: [
        {
          path: 'src/parse.js',
          lines: [
            { number: 10, type: 'del', code: 'return input.trim();' },
            { number: 10, type: 'add', code: 'return String(input ?? "").trim();', finding: { severity: 'warning', title: 'Guard null input', body: 'Prevents TypeError when input is omitted.' } },
          ],
        },
      ],
    },
    'execution-log': {
      title: 'Nightly sync run',
      date,
      context: 'Production · UTC',
      phases: [{ title: 'Extract', status: 'done' }],
      events: [{ time: '02:00:01', level: 'info', message: 'Fetched 42 records' }],
    },
    'network-map': {
      title: 'Service dependency map',
      date,
      subtitle: 'Select a node to inspect upstream and downstream links.',
      nodes: [
        { id: 'web', label: 'Web app', group: 'Edge', detail: 'Public frontend.' },
        { id: 'api', label: 'API', group: 'Core', detail: 'Business logic.' },
      ],
      edges: [{ from: 'web', to: 'api', label: 'HTTPS' }],
    },
    calculator: {
      title: 'Monthly hosting estimate',
      date,
      subtitle: 'Adjust traffic and seats to model total cost.',
      currency: 'USD',
      inputs: [{ id: 'nodes', label: 'Nodes', min: 1, max: 20, step: 1, value: 2 }],
      breakdown: [
        { id: 'base', label: 'Base fee', weight: 25, factors: [] },
        { id: 'compute', label: 'Compute', weight: 15, factors: ['nodes'] },
      ],
      presets: [{ label: 'Starter', values: { nodes: 2 } }],
    },
    itinerary: {
      title: 'Two-day conference schedule',
      date,
      currency: 'USD',
      subtitle: 'Sessions, transit, and budget rollup.',
      days: [
        {
          id: 'day1',
          date,
          title: 'Keynotes and workshops',
          items: [
            { id: 'keynote', time: '09:00 – 10:00', title: 'Opening keynote', status: 'booked', cost: 0, detail: 'Main hall.' },
          ],
        },
      ],
    },
    'deck-review': {
      date,
      title: 'Q3 board deck review',
      subtitle: 'Review each slide and capture feedback.',
      deckId: 'q3-board-v1',
      slides: [
        { id: 's1', title: 'Summary', kicker: 'Overview', headline: 'Revenue grew 18%', body: 'Driven by enterprise renewals.', lines: ['Net retention reached 114%.'] },
      ],
    },
    'visual-compare': {
      date,
      title: 'Hero layout options',
      subtitle: 'Drag the divider to compare candidates.',
      pairs: [
        {
          id: 'hero-a',
          title: 'Warm paper vs high contrast',
          before: { image: TINY_PNG, alt: 'Candidate A' },
          after: { image: TINY_PNG, alt: 'Candidate B' },
        },
      ],
    },
    last30days: {
      topic: 'Topic name',
      window: { from: '2026-05-13', to: date },
      badge: '30-day synthesis',
      title: 'What changed over the last 30 days',
      dek: 'Cross-source synthesis of the top developments.',
      description: '30-day synthesis brief.',
      byline: 'Research brief',
      generated: date,
      total_items: 2,
      sources: [{ id: 'reddit', items: 2, engagement: 120, unit: 'upvotes' }],
      tldr: ['One primary shift dominated community discussion this month.'],
      stories: [
        {
          id: 'lead-story',
          headline: 'Lead finding from the last 30 days',
          sources: ['reddit'],
          html: '<p>Key evidence synthesized from primary threads.</p>',
        },
      ],
      patterns: [{ text: 'Practitioners converged on simpler defaults.', cite: 'r/example', url: 'https://example.org/thread' }],
      where_text: 'Discussion concentrated on community forums.',
      evidence: [
        { platform: 'reddit', date, voice: 'u/example', url: 'https://example.org/thread', text: 'Primary report summary.', engagement: 120 },
      ],
      watch: ['Watch for formal release notes and benchmarks.'],
      followups: ['What changed most for practitioners this month?'],
    },
    podcast: {
      note: 'Podcast episodes consume a podcast-transformer package JSON via bin/render-podcast.',
      argv: ['uv', 'run', 'python', PODCAST_BIN, 'episode.package.json', '-o', 'draft/'],
      command: ['uv', 'run', 'python', PODCAST_BIN, 'episode.package.json', '-o', 'draft/'].map(shellQuote).join(' '),
    },
  };
  return typeof shapeId === 'string' && Object.hasOwn(specs, shapeId) ? specs[shapeId] : null;
}

export function planIntent(intentText, opts = {}) {
  const raw = String(intentText ?? '').trim();
  const norm = normalize(raw);
  const direct = route({
    override: opts.override,
    task: opts.task ?? norm,
    schema: opts.schema,
    schema_version: opts.schema_version,
    researchComplete: opts.researchComplete,
  });

  let matched = null;
  let rationale = '';

  if (direct && SHAPE_BY_ID.has(direct)) {
    matched = SHAPE_BY_ID.get(direct);
    rationale = `Matched registered shape "${matched.id}" (${matched.task}).`;
  } else if (norm && SHAPE_BY_ID.has(norm)) {
    matched = SHAPE_BY_ID.get(norm);
    rationale = `Exact shape id "${matched.id}".`;
  } else if (norm) {
    let bestScore = 0;
    let bestReason = '';
    for (const row of shapes) {
      let score = 0;
      const hits = [];
      for (const phrase of row.intents ?? []) {
        const pNorm = normalize(phrase);
        if (!pNorm) continue;
        if (norm === pNorm) {
          score += 100 + pNorm.split(' ').length * 10;
          hits.push(phrase);
        } else if (hasPhrase(norm, pNorm)) {
          score += 20 + pNorm.split(' ').length * 15;
          hits.push(phrase);
        }
      }
      if (hasPhrase(norm, row.id)) {
        score += 40;
        hits.push(row.id);
      }
      // Fallback: match meaningful words (>=4 chars) from pickWhen at lower weight.
      const pickWords = new Set(normalize(row.pickWhen).split(' ').filter(w => w.length >= 4));
      for (const word of norm.split(' ')) {
        if (word.length >= 4 && pickWords.has(word)) {
          score += 4;
        }
      }
      if (score > bestScore) {
        bestScore = score;
        matched = row;
        bestReason = hits.length
          ? `Intent matched ${row.id} (${hits.slice(0, 3).join(', ')}): ${row.pickWhen}.`
          : `Best fit for "${raw}" is ${row.id}: ${row.pickWhen}.`;
      }
    }
    rationale = bestReason;
  }

  if (!matched) {
    return {
      shape: null,
      rationale: 'Intent did not match a specific shape. Specify an intent such as "assessment", "reference plan", "comparison", or "dashboard".',
      availableShapes: shapes.map(s => ({ id: s.id, task: s.task, pickWhen: s.pickWhen })),
    };
  }

  const isPodcast = matched.id === 'podcast';
  const builder = isPodcast ? PODCAST_BIN : CLI_BIN;
  const argv = isPodcast
    ? ['uv', 'run', 'python', PODCAST_BIN, 'episode.package.json', '-o', 'draft/']
    : [CLI_BIN, 'build', '--shape', matched.id, '--spec', 'spec.json', '--out', 'report.html', '--validate'];
  const optionalHeroArgs = isPodcast
    ? []
    : ['--hero', 'hero.jpg', '--hero-alt', 'Hero illustration', '--hero-caption', 'Caption'];
  const argvWithHero = isPodcast
    ? argv
    : [CLI_BIN, 'build', '--shape', matched.id, '--spec', 'spec.json', '--out', 'report.html', '--hero', 'hero.jpg', '--validate'];
  const command = argv.map(shellQuote).join(' ');
  const commandWithHero = argvWithHero.map(shellQuote).join(' ');

  return {
    shape: matched.id,
    task: matched.task,
    register: matched.register,
    rationale,
    pickWhen: matched.pickWhen,
    interactions: matched.interactions ?? [],
    heroRule: matched.heroRule ?? 'Optional; pass --hero <file> or spec.heroImage.',
    reference: matched.reference ?? null,
    builder,
    argv,
    argvWithHero,
    optionalHeroArgs,
    command,
    commandWithHero,
    spec: minimalSpec(matched.id),
  };
}

export function suggestShape(unknownShape) {
  const plan = planIntent(unknownShape);
  return plan.shape;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const id = route(JSON.parse(process.argv[2] || '{}'));
  console.log(id || 'ask');
}
