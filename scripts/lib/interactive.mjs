// Shared first-render checks and browser wiring for interactive reviews.
import { bindPrompt, build, escape, link, scaffold, text, validateRasterDataUri } from './build-shape.mjs';

export function raster(uri) {
  return validateRasterDataUri(uri);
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
