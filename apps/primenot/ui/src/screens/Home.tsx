import { useEffect, useRef, useState } from 'react';
import { cachedHome, loadHome, search, type Card, type Home as HomeData } from '../lib/api';
import { clamp, useKeys, type Key } from '../lib/keys';
import { recall, remember } from '../lib/nav';
import { Backdrop } from '../components/Backdrop';
import { NAV_ITEMS, TopNav } from '../components/TopNav';
import { CardRow } from '../components/CardRow';
import s from './Home.module.scss';

interface Props {
  path: string;
  phrase?: string;
  active: boolean;
  onNav: (path: string) => void;
  onOpen: (card: Card) => void;
  onPlay: (url: string) => void;
  onBack: () => void;
  header?: React.ReactNode;
  startInRows?: boolean;
}

interface Place {
  zone: number;
  cols: number[];
  heroIdx: number;
  heroBtn: number;
}

const ROW_H = 313;

const zoneFor = (d: HomeData, startInRows?: boolean) => (startInRows || !d.hero.length ? 0 : -1);

function carry(prev: HomeData, next: HomeData, place: Place): Pick<Place, 'zone' | 'cols'> {
  const old = (title: string, i: number) => (prev.rows[i]?.title === title ? i : prev.rows.findIndex((r) => r.title === title));
  const cols = next.rows.map((r, i) => {
    const from = old(r.title, i);
    const col = place.cols[from] || 0;
    const id = prev.rows[from]?.cards[col]?.id;
    const same = r.cards.findIndex((c) => c.id === id);
    return same >= 0 ? same : clamp(col, 0, r.cards.length - 1);
  });
  if (place.zone < 0) return { zone: next.hero.length ? place.zone : 0, cols };
  const title = prev.rows[place.zone]?.title;
  const zone = next.rows.findIndex((r, i) => old(r.title, i) === place.zone && r.title === title);
  return { zone: zone >= 0 ? zone : clamp(place.zone, 0, next.rows.length - 1), cols };
}

async function loadWithRetry(path: string): Promise<HomeData> {
  try {
    return await loadHome(path);
  } catch {
    await new Promise((r) => setTimeout(r, 1500));
    return loadHome(path);
  }
}

export function Home({ path, phrase, active, onNav, onOpen, onPlay, onBack, header, startInRows }: Props) {
  const [cached] = useState(() => (phrase === undefined ? cachedHome(path) : null));
  const [place] = useState(() => recall<Place>(path));
  const [data, setData] = useState<HomeData | null>(cached?.data ?? null);
  const [error, setError] = useState('');
  const [zone, setZone] = useState(() => place?.zone ?? (cached ? zoneFor(cached.data, startInRows) : startInRows ? 0 : -1));
  const [navFocus, setNavFocus] = useState(1);
  const [heroIdx, setHeroIdx] = useState(place?.heroIdx ?? 0);
  const [heroBtn, setHeroBtn] = useState(place?.heroBtn ?? 0);
  const [cols, setCols] = useState<number[]>(place?.cols ?? []);
  const live = useRef({ data, zone, cols, heroIdx, heroBtn });
  live.current = { data, zone, cols, heroIdx, heroBtn };
  const loading = useRef<Promise<HomeData> | null>(null);
  const [opened, setOpened] = useState(active);
  if (active && !opened) setOpened(true);

  useEffect(() => {
    if (!opened || cached?.fresh) return;
    let alive = true;
    const request = phrase !== undefined ? search(phrase) : loadWithRetry(path);
    loading.current = request;
    request
      .then((d) => {
        loading.current = null;
        if (!alive) return;
        const now = live.current;
        if (now.data) {
          const kept = carry(now.data, d, now);
          setCols(kept.cols);
          setZone(kept.zone);
          setHeroIdx((i) => clamp(i, 0, Math.max(0, d.hero.length - 1)));
        } else {
          setCols((cs) => d.rows.map((r, i) => clamp(cs[i] || 0, 0, r.cards.length - 1)));
          setZone((z) => (place ? clamp(z, d.hero.length ? -2 : 0, d.rows.length - 1) : zoneFor(d, startInRows)));
        }
        setData(d);
      })
      .catch((e) => {
        loading.current = null;
        if (!alive) return;
        if (path === '/' && !/[?&]pn=web/.test(location.search)) location.replace('/?pn=web');
        else if (!live.current.data) setError(String(e));
      });
    return () => {
      alive = false;
    };
  }, [path, phrase, startInRows, cached, place, opened]);

  useEffect(() => {
    if (data) remember(path, { zone, cols, heroIdx, heroBtn } satisfies Place);
  }, [path, data, zone, cols, heroIdx, heroBtn]);

  const start = (card: Card) => {
    if (!loading.current) return onPlay(card.playUrl);
    loading.current
      .then((d) => onPlay([...d.hero, ...d.rows.flatMap((r) => r.cards)].find((c) => c.id === card.id && c.playUrl)?.playUrl || card.playUrl))
      .catch(() => onPlay(card.playUrl));
  };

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
      else if (k === 'ok') heroBtn === 0 && hero.playUrl ? start(hero) : onOpen(hero);
      else if (k === 'play' || k === 'playpause') hero.playUrl && start(hero);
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
    else if (k === 'play' || k === 'playpause') row.cards[c].playUrl && start(row.cards[c]);
    else if (k === 'back') header ? onBack() : setZone(data.hero.length ? -1 : -2);
  }, active);

  if (!opened) return null;
  if (error) return <div className={s.screen}><div className={s.loading}>No se pudo cargar: {error}</div></div>;
  if (!data) return <div className={s.screen}><div className={s.loading}>Cargando…</div></div>;

  const compact = zone >= 0 || !!header;
  return (
    <div className={[s.screen, compact && s.compact].filter(Boolean).join(' ')}>
      {shown?.image && <Backdrop className={s.backdrop} image={shown.image} />}
      {header ?? <TopNav current={path} focus={zone === -2 ? navFocus : -1} profile={data.profile} />}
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
        {data.rows.map((r, i) => <CardRow key={r.title + i} row={r} focus={zone === i ? cols[i] || 0 : null} near={Math.abs(Math.max(0, zone) - i) <= 2} past={i < zone} />)}
      </div>
    </div>
  );
}
