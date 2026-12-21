// Shared first-render checks and browser wiring for interactive reviews.
import { bindPrompt, build, escape, link, scaffold, text } from './build-shape.mjs';
import { completePng } from './local-files.mjs';

// Require a frame with dimensions, a scan and a final EOI. A MIME label or
// an SOI prefix alone can also describe arbitrary bytes or a truncated file.
function jpeg(bytes) {
  if (bytes.readUInt16BE(0) !== 0xffd8 || bytes.readUInt16BE(bytes.length - 2) !== 0xffd9) return false;
  let frame = false;
  for (let pos = 2; pos + 4 < bytes.length;) {
    if (bytes[pos++] !== 0xff) return false;
    while (bytes[pos] === 0xff) pos++;
    const tag = bytes[pos++];
    const size = bytes.readUInt16BE(pos);
    if (size < 2 || pos + size >= bytes.length - 2) return false;
    if ([0xc0, 0xc1, 0xc2].includes(tag))
      frame = size >= 11 && bytes.readUInt16BE(pos + 3) && bytes.readUInt16BE(pos + 5);
    if (tag === 0xda) return frame && size >= 8;
    pos += size;
  }
  return false;
}

export function raster(uri) {
  const match = /^data:image\/(jpeg|png);base64,([A-Za-z0-9+/]+={0,2})$/i.exec(text(uri));
  if (match) {
    const bytes = Buffer.from(match[2], 'base64');
    if (bytes.length >= 20 && bytes.toString('base64') === match[2] &&
        (match[1].toLowerCase() === 'png' ? completePng(bytes) : jpeg(bytes))) return uri;
  }
  throw Error('Expected an inline base64 JPEG or PNG');
}

export function url(value) {
  if (!/^https?:\/\/[^/\\\s]/i.test(text(value)) || /[\s\\\x00-\x1f\x7f]/.test(value))
    throw Error('Expected an HTTP(S) URL');
  const parsed = new URL(value);
  if (!parsed.hostname || parsed.username || parsed.password) throw Error('Invalid link');
  return parsed.href;
}

export function interactive(shape, render) {
  build(shape, (spec, context) => {
    const { title, name, image } = context;
    const subtitle = escape(spec.subtitle ?? spec.description ?? '');
    const footer = `<footer class="${shape === 'calculator' ? 'wrap row' : 'page-footer'}"><span>${name}</span><time>${spec.date}</time></footer>`;
    const theme = `<button${shape === 'network-map' ? ' class="chip"' : ''} id="theme-toggle" type="button" aria-label="Theme">Theme</button>`;
    const copy = `<button id="copy-prompt" class="btn-primary copy-prompt-btn">Copy as prompt</button>
      <span id="copy-status" class="copy-feedback" role="status"></span>`;
    const fallback = `<textarea id="prompt-output" class="prompt-fallback" rows="5" readonly hidden
      aria-label="Prompt for manual copying"></textarea>`;
    const header = label => `<header class="topbar"><div class="topbar-inner">
      <div class="brand"><span class="brand-dot"></span><strong>${label}</strong></div>${theme}</div></header>
      <main class="shell" id="main"><section class="hero"><div class="kicker">${spec.date}</div>
      <h1>${title}</h1><p class="lede">${subtitle}</p>${image}</section>`;
    const bar = `</main><div class="sticky-bar"><div class="sticky-inner"><div class="sticky-row">
      <span class="sticky-status" id="summary" aria-live="polite"></span>
      <div class="sticky-actions">${copy}</div></div>${fallback}</div></div>`;
    const result = render(spec, { ...context, subtitle, theme, copy, fallback, header, bar });
    const media = shape === 'calculator' ? '' : scaffold('calculator').media;
    return {
      css: [media, result.css].filter(Boolean).join('\n'),
      body: `<a class="skip-link" href="#main">Skip to content</a>
${result.body}
${footer}`,
      script: `${bindPrompt}
const byId = id => document.getElementById(id);
const promptFor = (instruction, snapshot) =>
  bindPrompt(byId('copy-prompt'), byId('prompt-output'), byId('copy-status'), instruction, snapshot);
${result.script}`,
    };
  }, raster);
}

export function source(item) {
  return item.url == null ? '' : link(url(item.url), item.title);
}

export function money(currency = 'USD') {
  if (!/^[A-Z]{3}$/.test(text(currency))) throw Error('Expected a three-letter currency code');
  return new Intl.NumberFormat('en-US', { style: 'currency', currency });
}
