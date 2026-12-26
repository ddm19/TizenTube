import { createRoot } from 'react-dom/client';
import { App } from './App';
import { earlyPlayer, startPlayer } from './lib/player';
import { daemonMode, resetNav, saveStack } from './lib/nav';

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

function mountUi() {
  daemonMode('ui');
  const style = document.createElement('style');
  style.textContent = 'html,body{background:#00050d!important;overflow:hidden!important} body>*:not(#primenot){display:none!important}';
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
  const origin = new URLSearchParams(location.search).get('pn');
  if (origin === 'inicio') resetNav();
  if (isPlayer && origin === 'reanudar') {
    saveStack([{ name: 'home', path: '/' }, { name: 'detail', link: location.pathname }]);
  }
  if (isPlayer) earlyPlayer();
  const start = () => (isPlayer ? startPlayer() : mountUi());
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
}
