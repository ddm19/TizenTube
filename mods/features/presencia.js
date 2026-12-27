const RUTA = '/tizentube/presencia';
const avisar = (visible) => fetch(`${RUTA}?v=${visible ? 1 : 0}`, { cache: 'no-store' }).catch(() => {});

if (location.hostname === 'www.youtube.com') {
  avisar(!document.hidden);
  document.addEventListener('visibilitychange', () => avisar(!document.hidden));
  setInterval(() => !document.hidden && avisar(true), 10000);
}
