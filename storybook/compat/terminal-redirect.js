// Only these removed stories redirect; preserve all other query parameters.
(() => {
  const url = new URL(window.location.href);
  const manager = url.pathname === '/' || url.pathname === '/index.html';
  const iframe = url.pathname === '/iframe.html';
  const redirects = {
    'demo-scenes-terminal--action': 'demo-scenes-terminal--result',
    'demo-scenes-api--action': 'demo-scenes-api--result',
  };
  if (manager) {
    const path = url.searchParams.get('path') || '';
    const id = path.startsWith('/story/') ? path.slice('/story/'.length) : '';
    if (!Object.hasOwn(redirects, id)) return;
    url.searchParams.set('path', '/story/' + redirects[id]);
  } else if (iframe) {
    const id = url.searchParams.get('id');
    if (!Object.hasOwn(redirects, id)) return;
    url.searchParams.set('id', redirects[id]);
  } else {
    return;
  }
  window.history.replaceState(window.history.state, '', url);
})();
