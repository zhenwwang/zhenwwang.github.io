'use strict';

// Keep the page readable without JavaScript. Enable only interactive controls here.
const one = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];

const theme = one('#themeToggle');
theme.hidden = false;
theme.setAttribute('aria-pressed', document.documentElement.dataset.theme === 'dark');
theme.onclick = () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  theme.setAttribute('aria-pressed', next === 'dark');
  try { localStorage.setItem('theme', next); } catch {}
};

const newsToggle = one('.news-toggle');
const olderNews = all('.news-list li').slice(4);
function expandNews(expand) {
  olderNews.forEach(li => { li.hidden = !expand; });
  newsToggle.setAttribute('aria-expanded', expand);
  newsToggle.textContent = expand ? 'Show less ↑' : 'Show all ↓';
}
expandNews(false);
newsToggle.hidden = !olderNews.length;
newsToggle.onclick = () => expandNews(newsToggle.getAttribute('aria-expanded') === 'false');

const papers = all('#publications article');
const filters = all('.filter-btn');
function filterBy(topic) {
  filters.forEach(button => button.setAttribute('aria-pressed', button.dataset.filter === topic));
  let count = 0;
  for (const paper of papers) {
    paper.hidden = topic !== 'all' && !paper.dataset.category.split(' ').includes(topic);
    if (!paper.hidden) count++;
  }
  all('.year-group').forEach(year => { year.hidden = !year.querySelector('article:not([hidden])'); });
  one('#matchCount').textContent = count + ' publications';
}
one('.pub-controls').hidden = false;
filters.forEach(button => {
  button.onclick = () => {
    filterBy(button.dataset.filter);
    if (papers.some(paper => '#' + paper.id === location.hash && paper.hidden)) {
      history.replaceState(null, '', '#publications');
    }
  };
});

// A direct paper link should still work after a different topic has been selected.
function showAnchor() {
  const hash = location.hash;
  const target = document.getElementById(hash.slice(1));
  if (target && target.matches('.media-item') && target.hidden) {
    filterBy('all');
    target.scrollIntoView();
  }
}
window.addEventListener('hashchange', showAnchor);
const navLinks = all('.nav-link');
const sections = navLinks.map(a => document.getElementById(a.hash.slice(1)));
function markSection() {
  let current = -1;
  sections.forEach((section, index) => {
    if (section.getBoundingClientRect().top <= innerHeight * 0.32) current = index;
  });
  if (scrollY + innerHeight >= document.documentElement.scrollHeight - 3) current = sections.length - 1;
  navLinks.forEach((a, i) => {
    if (a.classList.toggle('active', current === i)) a.setAttribute('aria-current', 'location');
    else a.removeAttribute('aria-current');
  });
}
window.addEventListener('scroll', markSection, {passive: true});
window.addEventListener('resize', markSection);
markSection();

const modal = one('#citation');
const bib = one('#bibCode');
const hint = one('#bibHint');
const citeButtons = all('.cite-btn');
citeButtons.forEach(button => { button.hidden = false; });
if (modal.showModal) {
  citeButtons.forEach(button => {
    button.onclick = () => {
      bib.textContent = button.dataset.bibtex;
      hint.textContent = 'Click the text to copy';
      modal.showModal();
      bib.scrollTop = 0;
    };
  });
  one('#bibClose').onclick = () => modal.close();
  modal.onclick = event => {
    if (event.target === modal) modal.close();
  };
  async function copyCitation() {
    try {
      await navigator.clipboard.writeText(bib.textContent);
      hint.textContent = 'Copied';
    } catch {
      const selection = window.getSelection();
      selection.selectAllChildren(bib);
      hint.textContent = 'Text selected. Use your device’s Copy command.';
    }
  }
  one('#bibCopy').onclick = copyCitation;
  bib.onclick = copyCitation;
} else {
  citeButtons.forEach(button => { button.onclick = () => window.prompt('BibTeX', button.dataset.bibtex); });
}

// Preview clips share lightweight posters. A URL is attached only in the viewport.
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const videos = all('.preview video');
const visible = new Set();
function updateControl(video, failed = !!video.error) {
  const toggle = video.nextElementSibling;
  const playing = !video.paused && !failed;
  toggle.classList.toggle('playing', playing);
  toggle.classList.toggle('retry', failed);
  toggle.setAttribute('aria-label', (failed ? 'Retry ' : playing ? 'Pause ' : 'Play ') + toggle.dataset.name);
  toggle.firstElementChild.textContent = failed ? 'Retry ↻' : playing ? 'Ⅱ' : '▶';
}
function playPreview(video) {
  video.muted = true;
  if (!video.hasAttribute('src')) video.src = video.dataset.src;
  else if (video.error || video.nextElementSibling.classList.contains('retry')) video.load();
  video.play().catch(error => {
    // Scrolling away can cancel a pending play. A blocked autoplay can
    // still be started with a click.
    if (error.name !== 'AbortError') updateControl(video, error.name !== 'NotAllowedError' || video.dataset.mode === 'play');
  });
}
function syncVideo(video) {
  if (!visible.has(video) || document.hidden || video.dataset.mode === 'pause' ||
      (reducedMotion.matches && video.dataset.mode !== 'play')) {
    video.pause();
    return;
  }
  playPreview(video);
}
const observer = 'IntersectionObserver' in window && new IntersectionObserver(entries => {
  for (const entry of entries) {
    const video = entry.target;
    if (entry.isIntersecting) visible.add(video);
    else visible.delete(video);
    syncVideo(video);
  }
});
videos.forEach(video => {
  const toggle = video.nextElementSibling;
  toggle.hidden = false;
  for (const event of ['playing', 'pause', 'error']) {
    video.addEventListener(event, () => updateControl(video));
  }
  toggle.onclick = () => {
    if (video.paused || video.error || toggle.classList.contains('retry')) {
      // Use the click's user activation even before the first observer callback.
      visible.add(video);
      video.dataset.mode = 'play';
      playPreview(video);
    } else {
      video.dataset.mode = 'pause';
      video.pause();
    }
  };
  if (observer) observer.observe(video);
});
document.addEventListener('visibilitychange', () => visible.forEach(syncVideo));
reducedMotion.addEventListener('change', () => {
  videos.forEach(video => {
    if (video.dataset.mode === 'play') delete video.dataset.mode;
    syncVideo(video);
  });
});

// Render the stored count first. Refresh only when the link approaches the viewport.
const stars = new Map();
async function getStars(repo) {
  const key = 'stars:' + repo;
  try {
    const cached = JSON.parse(localStorage.getItem(key));
    if (cached && Date.now() - cached.t < 21600000) return cached.n;
  } catch {}
  const res = await fetch('https://api.github.com/repos/' + repo);
  if (!res.ok) return;
  const n = (await res.json()).stargazers_count;
  if (!Number.isInteger(n)) return;
  try { localStorage.setItem(key, JSON.stringify({ n, t: Date.now() })); } catch {}
  return n;
}
if ('IntersectionObserver' in window) {
  const queue = new IntersectionObserver(entries => {
    for (const {target, isIntersecting} of entries) {
      if (!isIntersecting) continue;
      queue.unobserve(target);
      const repo = target.dataset.repo;
      if (!stars.has(repo)) stars.set(repo, getStars(repo).catch(() => undefined));
      stars.get(repo).then(n => {
        if (Number.isInteger(n)) target.lastElementChild.textContent = n.toLocaleString('en-US');
      });
    }
  }, {rootMargin: '250px'});
  all('.star-count').forEach(el => queue.observe(el));
}
