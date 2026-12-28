// Site nav bar shared by every page. Include with <script src="nav.js"></script>
// as the first thing in <body>; it uses the page's own colour variables.
(function () {
  const pages = [
    ['index.html', 'Home'],
    ['quiz.html', 'Quiz'],
    ['flashcards.html', 'Flashcards'],
    ['crp5.html', 'CRP-5'],
    ['altimetry.html', 'Altimetry'],
    ['wind-and-gradients.html', 'Wind & gradients'],
  ];
  const here = location.pathname.split('/').pop() || 'index.html';

  const style = document.createElement('style');
  style.textContent = `
    .site-nav { position: sticky; top: 0; z-index: 50; background: var(--surface);
      border-bottom: 1px solid var(--border); }
    .site-nav-in { max-width: 960px; margin: 0 auto; padding: 0 16px; display: flex;
      align-items: center; gap: 4px; overflow-x: auto; scrollbar-width: none; }
    .site-nav-in::-webkit-scrollbar { display: none; }
    .site-nav a { flex: none; color: var(--muted); text-decoration: none; font: 500 .9rem/1 system-ui, -apple-system, "Segoe UI", sans-serif;
      padding: 14px 10px 12px; border-bottom: 2px solid transparent; }
    .site-nav a:hover { color: var(--text); }
    .site-nav a[aria-current="page"] { color: var(--accent); border-bottom-color: var(--accent); }
    .site-nav .brand { color: var(--text); font-weight: 700; margin-right: 8px; padding-left: 0; }
    .site-nav .brand span { color: var(--accent); }
  `;
  document.head.appendChild(style);

  const nav = document.createElement('nav');
  nav.className = 'site-nav';
  nav.innerHTML = '<div class="site-nav-in"><a class="brand" href="index.html">✈ PPL<span>(A)</span> study</a>' +
    pages.slice(1).map(([href, label]) =>
      `<a href="${href}"${href === here ? ' aria-current="page"' : ''}>${label}</a>`).join('') +
    '</div>';
  document.body.prepend(nav);
  nav.querySelector('[aria-current]')?.scrollIntoView({ inline: 'center', block: 'nearest' });
})();
