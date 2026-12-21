#!/usr/bin/env node
import { build, escape as esc, list, text } from './lib/build-shape.mjs';
import { report } from './lib/interactive-report.mjs';

build('runbook', (spec, ctx) => {
  const steps = list(spec.steps, 'steps').map((step, i) => {
    if (step.commands != null && !Array.isArray(step.commands)) throw Error('Expected a commands list');
    const commands = step.commands ?? (step.command ? [step.command] : []);
    return `<li class="step-card expanded">
      <label class="step-header"><span class="step-num">${i + 1}</span>
        <input type="checkbox" class="step-checkbox"><span class="step-title-text">${esc(text(step.title))}</span>
      </label>
      <div class="step-body">
        <p class="step-desc">${esc(step.body ?? '')}</p>
        ${step.warning ? `<p class="inline-warn"><strong>Warning</strong> ${esc(step.warning)}</p>` : ''}
        ${commands.map(command => `<div class="code-block-wrap">
          <pre class="code-block"><code>${esc(text(command))}</code></pre><button class="copy-code-btn">Copy</button>
          <textarea hidden readonly aria-label="Command to copy"></textarea></div>`).join('')}
        ${step.rollback ? `<p class="inline-note"><strong>Rollback</strong> ${esc(step.rollback)}</p>` : ''}
      </div></li>`;
  });
  return report(spec, ctx, {
    layout: (head, foot) => `<main id="main" data-report>${head}
      <div id="sticky-header"><output id="step-counter"></output>
        <div id="progress-track"><div id="progress-fill"></div></div></div>
      <ol class="step-list">${steps.join('')}</ol>${foot}</main>`,
    instruction: 'review completed steps and guide me through the remaining work.',
    start: function ({ one, all, invalidate }) {
      const boxes = all('.step-checkbox');
      const snapshot = () => boxes.map(box => ({
        step: box.nextElementSibling.textContent, done: box.checked,
      }));
      function update() {
        invalidate();
        const count = boxes.filter(box => box.checked).length;
        for (const box of boxes) box.closest('li').classList.toggle('done', box.checked);
        one('#step-counter').textContent = count + ' of ' + boxes.length + ' complete';
        one('#progress-fill').style.width = count * 100 / boxes.length + '%';
        one('#progress-fill').classList.toggle('complete', count === boxes.length);
      }
      for (const box of boxes) box.onchange = update;
      update();
      window.addEventListener('pageshow', update);
      for (const button of all('.copy-code-btn')) {
        const command = button.previousElementSibling.textContent;
        const fallback = button.nextElementSibling;
        let generation = 0;
        button.onclick = async () => {
          const request = ++generation;
          fallback.hidden = true;
          try {
            await writeClipboard(command);
            if (generation === request) button.textContent = 'Copied';
          } catch {
            if (generation !== request) return;
            fallback.value = command;
            fallback.hidden = false;
            fallback.select();
            button.textContent = 'Select';
          }
        };
      }
      return snapshot;
    },
  });
});
