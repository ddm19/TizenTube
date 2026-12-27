import { keyOf } from './keys';

const CSS = `
html, body { background: transparent !important; overflow: hidden !important; cursor: none !important; }
body * { visibility: hidden !important; }
#a-page { display: none !important; }
.pn-player, .pn-player * { visibility: visible !important; }
.pn-player { position: fixed !important; inset: 0 !important; width: 100vw !important; height: 100vh !important; z-index: 2147483646 !important; background: transparent !important; }
.pn-player video { width: 100% !important; height: 100% !important; object-fit: contain !important; }
#pn-osd, #pn-osd *, #pn-load, #pn-load * { visibility: visible !important; }
#pn-load { position: fixed; inset: 0; z-index: 2147483647; background: #00050d; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 48px; transition: opacity .3s; }
#pn-load .l { font: 800 96px Arial, sans-serif; color: #fff; letter-spacing: -2px; }
#pn-load .l b { color: #1a98ff; }
#pn-load .s { width: 56px; height: 56px; border-radius: 50%; border: 5px solid rgba(255,255,255,.15); border-top-color: #1a98ff; animation: pn-g 0.9s linear infinite; }
#pn-load.off { opacity: 0; }
@keyframes pn-g { to { transform: rotate(360deg); } }
#pn-osd { position: fixed; left: 0; right: 0; bottom: 0; padding: 60px 96px 56px; z-index: 2147483647; background: linear-gradient(transparent, rgba(0,0,0,.85)); color: #fff; font: 600 28px Arial, sans-serif; opacity: 0; transition: opacity .25s; }
#pn-osd.on { opacity: 1; }
#pn-osd .t { font: 700 34px Arial, sans-serif; margin-bottom: 22px; }
#pn-osd .bar { height: 8px; background: rgba(255,255,255,.25); border-radius: 4px; overflow: hidden; }
#pn-osd .fill { height: 100%; background: #1a98ff; }
#pn-osd .row { display: flex; justify-content: space-between; margin-top: 14px; color: #ccd; }
`;

const fmt = (t: number) => {
  if (!isFinite(t)) return '0:00';
  const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = Math.floor(t % 60);
  return (h ? `${h}:${String(m).padStart(2, '0')}` : `${m}`) + `:${String(s).padStart(2, '0')}`;
};

const load = document.createElement('div');

function whenRoot(cb: () => void) {
  if (document.documentElement) return cb();
  new MutationObserver((_, o) => {
    if (document.documentElement) {
      o.disconnect();
      cb();
    }
  }).observe(document, { childList: true });
}

export function earlyPlayer(): void {
  whenRoot(() => {
    const style = document.createElement('style');
    style.textContent = CSS;
    document.documentElement.appendChild(style);
    load.id = 'pn-load';
    load.innerHTML = '<div class="l">primen<b>&rsquo;</b>t</div><div class="s"></div>';
    document.documentElement.appendChild(load);
  });
}

export function startPlayer(): void {
  let video: HTMLVideoElement | null = null;
  let hideAt = 0;
  const ready = () => {
    if (!load.isConnected) return;
    (window as unknown as { __pnReady?: number }).__pnReady = Date.now();
    load.classList.add('off');
    setTimeout(() => load.remove(), 350);
  };
  setTimeout(ready, 60000);
  document.addEventListener('playing', (e) => (e.target as HTMLVideoElement).videoWidth && ready(), true);
  const osd = document.createElement('div');
  osd.id = 'pn-osd';
  osd.innerHTML = '<div class="t"></div><div class="bar"><div class="fill"></div></div><div class="row"><span class="a"></span><span class="b"></span></div>';

  const find = () => {
    const v = [...document.querySelectorAll('video')].find((x) => x.videoWidth > 0 || x.readyState > 0) || null;
    if (v && v !== video) {
      video = v;
      document.querySelectorAll('.pn-player').forEach((e) => e.classList.remove('pn-player'));
      const box = (v.closest('[class*="webPlayer"]') as HTMLElement) || v.parentElement;
      box?.classList.add('pn-player');
    }
    if (!osd.isConnected && document.body) document.body.appendChild(osd);
  };

  const paint = () => {
    if (!video) return;
    const title = document.title.replace(/^Prime Video:\s*/, '');
    (osd.querySelector('.t') as HTMLElement).textContent = title;
    (osd.querySelector('.fill') as HTMLElement).style.width = `${(video.currentTime / (video.duration || 1)) * 100}%`;
    (osd.querySelector('.a') as HTMLElement).textContent = fmt(video.currentTime);
    (osd.querySelector('.b') as HTMLElement).textContent = `-${fmt((video.duration || 0) - video.currentTime)}`;
  };

  const show = () => {
    paint();
    hideAt = Date.now() + 4000;
    osd.classList.add('on');
  };

  setInterval(() => {
    find();
    if (hideAt) paint();
    if (load.isConnected && video && video.currentTime > 0 && !video.paused) ready();
    if (hideAt && Date.now() > hideAt && video && !video.paused) {
      osd.classList.remove('on');
      hideAt = 0;
    }
  }, 500);

  window.addEventListener('unload', () => {
    document.querySelectorAll('video').forEach((v) => {
      v.removeAttribute('src');
      v.load();
    });
  });

  window.addEventListener(
    'keydown',
    (e) => {
      const k = keyOf(e);
      if (!k) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (k === 'back' || k === 'stop') {
        location.replace('/');
        return;
      }
      show();
      if (!video) return;
      if (k === 'ok' || k === 'playpause') video.paused ? video.play() : video.pause();
      else if (k === 'play') video.play();
      else if (k === 'pause') video.pause();
      else if (k === 'right' || k === 'ff') video.currentTime = Math.min(video.duration - 1, video.currentTime + 10);
      else if (k === 'left' || k === 'rw') video.currentTime = Math.max(0, video.currentTime - 10);
    },
    true,
  );
}
