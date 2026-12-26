(async () => {
  const j = await (await fetch('/', { headers: { accept: 'application/json', 'x-requested-with': 'XMLHttpRequest' }, credentials: 'include' })).json();
  const c = j.body.containers.find((x) => x.isContinueWatching || /seguir/i.test(x.title || ''));
  return JSON.stringify((c ? c.entities : []).map((e) => [e.displayTitle || e.title, e.playbackAction && e.playbackAction.label, e.playbackAction && e.playbackAction.resumeTime, e.progress && e.progress.percentage]));
})()
