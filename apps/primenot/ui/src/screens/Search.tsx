import { useEffect, useState } from 'react';
import { search, type Card, type Home } from '../lib/api';
import { clamp, useKeys } from '../lib/keys';
import { CardRow } from '../components/CardRow';
import s from './Search.module.scss';

const KEYS = 'abcdefghijklmnñopqrstuvwxyz1234567890'.split('').concat(['␣', '⌫']);
const COLS = 7;

interface Props {
  phrase: string;
  active: boolean;
  onPhrase: (p: string) => void;
  onOpen: (c: Card) => void;
  onPlay: (url: string) => void;
  onBack: () => void;
}

export function Search({ phrase, active, onPhrase, onOpen, onPlay, onBack }: Props) {
  const [q, setQ] = useState(phrase);
  const [res, setRes] = useState<Home | null>(null);
  const [key, setKey] = useState(0);
  const [zone, setZone] = useState(-1);
  const [cols, setCols] = useState<number[]>([]);

  useEffect(() => {
    if (q.trim().length < 2) {
      setRes(null);
      return;
    }
    const t = setTimeout(() => {
      onPhrase(q);
      search(q).then((r) => (setRes(r), setCols(r.rows.map(() => 0)))).catch(() => setRes({ hero: [], rows: [], profile: '' }));
    }, 600);
    return () => clearTimeout(t);
  }, [q, onPhrase]);

  const rows = res ? [...(res.hero.length ? [{ title: '', cards: res.hero }] : []), ...res.rows] : [];

  useKeys((k) => {
    if (zone === -1) {
      const r = Math.floor(key / COLS), c = key % COLS, last = Math.floor((KEYS.length - 1) / COLS);
      if (k === 'left') setKey(c > 0 ? key - 1 : key);
      else if (k === 'right') setKey(c < COLS - 1 && key + 1 < KEYS.length ? key + 1 : key);
      else if (k === 'up') setKey(r > 0 ? key - COLS : key);
      else if (k === 'down') r < last ? setKey(Math.min(KEYS.length - 1, key + COLS)) : rows.length && setZone(0);
      else if (k === 'ok') {
        const ch = KEYS[key];
        setQ((x) => (ch === '⌫' ? x.slice(0, -1) : x + (ch === '␣' ? ' ' : ch)));
      } else if (k === 'back') q ? setQ((x) => x.slice(0, -1)) : onBack();
      return;
    }
    const row = rows[zone];
    const c = cols[zone] || 0;
    const setCol = (v: number) => setCols((cs) => cs.map((x, i) => (i === zone ? clamp(v, 0, row.cards.length - 1) : x)));
    if (k === 'left') setCol(c - 1);
    else if (k === 'right') setCol(c + 1);
    else if (k === 'up') setZone(zone - 1);
    else if (k === 'down') setZone(Math.min(rows.length - 1, zone + 1));
    else if (k === 'ok') onOpen(row.cards[c]);
    else if (k === 'play' || k === 'playpause') row.cards[c].playUrl && onPlay(row.cards[c].playUrl);
    else if (k === 'back') setZone(-1);
  }, active);

  return (
    <div className={s.screen}>
      <div className={s.top}>
        <div className={s.kb}>
          {KEYS.map((ch, i) => (
            <div key={ch} className={[s.key, zone === -1 && key === i && s.keyFocused].filter(Boolean).join(' ')}>{ch}</div>
          ))}
        </div>
        <div className={s.query}>
          <div className={s.field}>{q}</div>
          <div className={s.hint}>{q.trim().length < 2 ? 'Escribe el título que buscas' : res ? `${rows.reduce((n, r) => n + r.cards.length, 0)} resultados` : 'Buscando…'}</div>
        </div>
      </div>
      <div className={s.results} style={{ transform: `translateY(${-Math.max(0, zone) * 313}px)` }}>
        {rows.map((r, i) => <CardRow key={r.title + i} row={r} focus={zone === i ? cols[i] || 0 : null} near={Math.abs(Math.max(0, zone) - i) <= 2} />)}
      </div>
    </div>
  );
}
