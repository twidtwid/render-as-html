function checkTask(task) {
  const q = selector => document.querySelector(selector);
  const require = condition => { if (!condition) throw Error('Incorrect ' + task + ' output'); };
  if (task === 'episode') {
    require(document.querySelectorAll('.turn').length === 220);
    const links = [...document.querySelectorAll('.chapter-rail a')];
    require(links.length > 1 && links.every(a => q(a.hash)));
    const chapter = q(links.at(-1).hash);
    chapter.scrollIntoView({behavior:'instant'});
    require(chapter.getBoundingClientRect().top < innerHeight && chapter.getBoundingClientRect().bottom > 0);
  } else if (task === 'comparison') {
    require(q('#winner-name').textContent === 'Markdown file');
    for (const el of document.querySelectorAll('.weight-input')) {
      el.value = 0;
      el.dispatchEvent(new Event('input'));
    }
    require(q('#winner-name').textContent === 'No active weights');
  } else if (task === 'article') {
    const search = q('#search-input');
    search.value = 'runway';
    search.dispatchEvent(new Event('input'));
    require(q('mark.search-hit'));
    const note = q('.poke-note');
    note.value = 'recheck evidence';
    note.dispatchEvent(new Event('input'));
    require(q('#composer-out').value.includes(note.value));
  } else {
    require(q('#the-claim').textContent.toLowerCase().includes('source of truth'));
    q('#the-claim .copy-section-btn').click();
    require(q('#fallback-the-claim').value.startsWith('In document.html, revise the section #the-claim '));
  }
  q('#benchmark-pending').remove();
}
