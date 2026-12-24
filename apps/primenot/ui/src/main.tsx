import { createRoot } from 'react-dom/client';
import { App } from './App';
import { startPlayer } from './lib/player';

declare global {
  interface Window {
    __primenot?: boolean;
  }
}

function blockPlayReady() {
  const original = navigator.requestMediaKeySystemAccess?.bind(navigator);
  if (!original) return;
  navigator.requestMediaKeySystemAccess = (keySystem: string, config: MediaKeySystemConfiguration[]) =>
    /playready/i.test(keySystem) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : original(keySystem, config);
}

function silenceSite() {
  setInterval(() => document.querySelectorAll('video').forEach((v) => { v.muted = true; if (!v.paused) v.pause(); }), 400);
}

function mountUi() {
  const style = document.createElement('style');
  style.textContent = 'html,body{background:#00050d!important;overflow:hidden!important} body>*:not(#primenot){visibility:hidden!important}';
  document.head.appendChild(style);
  const host = document.createElement('div');
  host.id = 'primenot';
  document.body.appendChild(host);
  createRoot(host).render(<App />);
}

if (!window.__primenot && location.hostname === 'www.primevideo.com') {
  window.__primenot = true;
  blockPlayReady();
  const isPlayer = /[?&]autoplay=1/.test(location.search);
  const start = () => (isPlayer ? startPlayer() : (silenceSite(), mountUi()));
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
}
