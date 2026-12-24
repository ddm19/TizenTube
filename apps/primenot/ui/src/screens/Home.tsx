import { useEffect, useState } from 'react';
import { loadHome, search, type Card, type Home as HomeData } from '../lib/api';
import { clamp, useKeys, type Key } from '../lib/keys';
import { NAV_ITEMS, TopNav } from '../components/TopNav';
import { CardRow } from '../components/CardRow';
import s from './Home.module.scss';

interface Props {
  path: string;
  phrase?: string;
  profile: string;
  active: boolean;
  onNav: (path: string) => void;
  onOpen: (card: Card) => void;
  onPlay: (url: string) => void;
  onBack: () => void;
  header?: React.ReactNode;
  startInRows?: boolean;
}

const ROW_H = 313;

export function Home({ path, phrase, profile, active, onNav, onOpen, onPlay, onBack, header, startInRows }: Props) {
  const [data, setData] = useState<HomeData | null>(null);
  const [error, setError] = useState('');
  const [zone, setZone] = useState(startInRows ? 0 : -1);
  const [navFocus, setNavFocus] = useState(1);
  const [heroIdx, setHeroIdx] = useState(0);
  const [heroBtn, setHeroBtn] = useState(0);
  const [cols, setCols] = useState<number[]>([]);

  useEffect(() => {
    let alive = true;
    setData(null);
    setError('');
    (phrase !== undefined ? search(phrase) : loadHome(path))
      .then((d) => alive && (setData(d), setCols(d.rows.map(() => 0)), setZone(startInRows || !d.hero.length ? 0 : -1)))
      .catch((e) => alive && setError(String(e)));
    return () => {
      alive = false;
    };
  }, [path, phrase, startInRows]);

  const hero = data?.hero[heroIdx];
  const rowCard = data && zone >= 0 ? data.rows[zone]?.cards[cols[zone] || 0] : undefined;
  const shown = rowCard || hero;

  useKeys((k: Key) => {
    if (!data) {
      if (k === 'back') onBack();
      return;
    }
    const rows = data.rows.length;
    const minZone = header ? 0 : data.hero.length ? -1 : 0;
    if (zone === -2) {
      if (k === 'left') setNavFocus((f) => clamp(f - 1, 0, NAV_ITEMS.length - 1));
      else if (k === 'right') setNavFocus((f) => clamp(f + 1, 0, NAV_ITEMS.length - 1));
      else if (k === 'down') setZone(minZone);
      else if (k === 'ok') onNav(NAV_ITEMS[navFocus].path);
      else if (k === 'back') onBack();
      return;
    }
    if (zone === -1 && hero) {
      if (k === 'left') heroBtn > 0 ? setHeroBtn(0) : setHeroIdx((i) => (i - 1 + data.hero.length) % data.hero.length);
      else if (k === 'right') heroBtn < 1 ? setHeroBtn(1) : setHeroIdx((i) => (i + 1) % data.hero.length);
      else if (k === 'up' && !header) setZone(-2);
      else if (k === 'down' && rows) setZone(0);
      else if (k === 'ok') heroBtn === 0 && hero.playUrl ? onPlay(hero.playUrl) : onOpen(hero);
      else if (k === 'play' || k === 'playpause') hero.playUrl && onPlay(hero.playUrl);
      else if (k === 'back') setZone(-2);
      return;
    }
    const row = data.rows[zone];
    if (!row) return;
    const c = cols[zone] || 0;
    const setCol = (v: number) => setCols((cs) => cs.map((x, i) => (i === zone ? clamp(v, 0, row.cards.length - 1) : x)));
    if (k === 'left') setCol(c - 1);
    else if (k === 'right') setCol(c + 1);
    else if (k === 'up') setZone(zone > 0 ? zone - 1 : header ? (onBack(), 0) : data.hero.length ? -1 : -2);
    else if (k === 'down') setZone(Math.min(rows - 1, zone + 1));
    else if (k === 'ok') onOpen(row.cards[c]);
    else if (k === 'play' || k === 'playpause') row.cards[c].playUrl && onPlay(row.cards[c].playUrl);
    else if (k === 'back') header ? onBack() : setZone(data.hero.length ? -1 : -2);
  }, active);

  if (error) return <div className={s.screen}><div className={s.loading}>No se pudo cargar: {error}</div></div>;
  if (!data) return <div className={s.screen}><div className={s.loading}>Cargando…</div></div>;

  const compact = zone >= 0 || !!header;
  return (
    <div className={[s.screen, compact && s.compact].filter(Boolean).join(' ')}>
      {shown?.image && <div className={s.backdrop} style={{ backgroundImage: `url("${shown.image}")` }} />}
      {header ?? <TopNav current={path} focus={zone === -2 ? navFocus : -1} profile={profile} />}
      {shown && (
        <div className={s.info}>
          <div className={s.title}>{shown.title}</div>
          <div className={s.meta}>
            {shown.rating && <span className={s.badge}>{shown.rating}</span>}
            {shown.year && <span>{shown.year}</span>}
            {shown.kind && <span>{shown.kind === 'TV Show' ? 'Serie' : shown.kind === 'Movie' ? 'Película' : shown.kind}</span>}
          </div>
          <div className={s.synopsis}>{shown.synopsis}</div>
          {zone === -1 && hero && (
            <>
              <div className={s.buttons}>
                <div className={[s.button, heroBtn === 0 && s.focused].filter(Boolean).join(' ')}>▶ {hero.playLabel || 'Reproducir'}</div>
                <div className={[s.button, heroBtn === 1 && s.focused].filter(Boolean).join(' ')}>Más información</div>
              </div>
              <div className={s.dots}>
                {data.hero.map((h, i) => <div key={h.id + i} className={[s.dot, i === heroIdx && s.dotOn].filter(Boolean).join(' ')} />)}
              </div>
            </>
          )}
        </div>
      )}
      <div className={s.rows} style={{ transform: `translateY(${-Math.max(0, zone) * ROW_H}px)` }}>
        {data.rows.map((r, i) => <CardRow key={r.title + i} row={r} focus={zone === i ? cols[i] || 0 : null} />)}
      </div>
    </div>
  );
}
