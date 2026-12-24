export type Screen =
  | { name: 'home'; path: string }
  | { name: 'detail'; link: string }
  | { name: 'search'; phrase: string };

const KEY = 'pn_stack';

export function loadStack(): Screen[] {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) || '[]');
    if (Array.isArray(s) && s.length) return s;
  } catch {
    /* pila nueva */
  }
  return [{ name: 'home', path: '/' }];
}

export function saveStack(stack: Screen[]): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(stack));
  } catch {
    /* sin almacenamiento */
  }
}

export function daemonMode(mode: 'ui' | 'player'): void {
  try {
    (window as unknown as { pnModo?: (m: string) => void }).pnModo?.(mode);
  } catch {
    /* sin daemon */
  }
}

export function goPlayer(url: string, replace = false): void {
  daemonMode('player');
  setTimeout(() => (replace ? location.replace(url) : location.assign(url)), 150);
}

export function play(url: string, stack: Screen[]): void {
  if (!url) return;
  saveStack(stack);
  goPlayer(url);
}
