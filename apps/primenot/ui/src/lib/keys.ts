import { useEffect, useRef } from 'react';

export type Key = 'up' | 'down' | 'left' | 'right' | 'ok' | 'back' | 'playpause' | 'play' | 'pause' | 'ff' | 'rw' | 'stop';

const MAP: Record<number, Key> = {
  37: 'left', 38: 'up', 39: 'right', 40: 'down', 13: 'ok', 10009: 'back', 8: 'back', 27: 'back',
  10252: 'playpause', 415: 'play', 19: 'pause', 417: 'ff', 412: 'rw', 413: 'stop',
};

export function keyOf(e: KeyboardEvent): Key | undefined {
  return MAP[e.keyCode];
}

export function useKeys(handler: (k: Key) => void, active = true): void {
  const ref = useRef(handler);
  ref.current = handler;
  useEffect(() => {
    if (!active) return;
    const on = (e: KeyboardEvent) => {
      const k = keyOf(e);
      if (!k) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      ref.current(k);
    };
    window.addEventListener('keydown', on, true);
    return () => window.removeEventListener('keydown', on, true);
  }, [active]);
}

export function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}
