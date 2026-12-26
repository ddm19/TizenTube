import { memo, useEffect, useState } from 'react';
import { cachedDetail, loadDetail, type Detail as DetailData, type Episode } from '../lib/api';
import { clamp, useKeys } from '../lib/keys';
import { fallbackTo, sized } from '../lib/image';
import { Backdrop } from '../components/Backdrop';
import s from './Detail.module.scss';

interface Props {
  link: string;
  active: boolean;
  onPlay: (url: string) => void;
  onBack: () => void;
  onSeason: (link: string) => void;
}

const EP_STEP = 484;

const Ep = memo(function Ep({ ep: e, focused, left }: { ep: Episode; focused: boolean; left: number }) {
  return (
    <div className={focused ? `${s.ep} ${s.epFocused}` : s.ep} style={{ left }}>
      <div className={s.thumb}>
        {e.image && <img src={sized(e.image, 480)} onError={fallbackTo(e.image)} alt="" decoding="async" />}
        {e.progress > 0 && <div className={s.bar} style={{ width: `${e.progress * 100}%` }} />}
      </div>
      <div className={s.epTitle}>{e.number}. {e.title}</div>
      <div className={s.epMeta}>{e.runtime}</div>
      {focused && <div className={s.epSyn}>{e.synopsis}</div>}
    </div>
  );
});

const startSeason = (x: DetailData | null) => Math.max(0, x?.seasons.findIndex((z) => z.selected) ?? 0);
const startEpisode = (x: DetailData | null) => Math.max(0, x?.episodes.findIndex((e) => e.progress > 0 && e.progress < 0.97) ?? 0);

const fromStart = (url: string) => url.replace(/([?&])t=\d+/, '$1t=0');

export function Detail({ link, active, onPlay, onBack, onSeason }: Props) {
  const [d, setD] = useState<DetailData | null>(() => cachedDetail(link));
  const [error, setError] = useState('');
  const [zone, setZone] = useState(0);
  const [btn, setBtn] = useState(0);
  const [season, setSeason] = useState(() => startSeason(d));
  const [ep, setEp] = useState(() => startEpisode(d));

  useEffect(() => {
    if (cachedDetail(link)) return;
    let alive = true;
    loadDetail(link)
      .then((x) => {
        if (!alive) return;
        setD(x);
        setSeason(startSeason(x));
        setEp(startEpisode(x));
      })
      .catch((e) => alive && setError(String(e)));
    return () => {
      alive = false;
    };
  }, [link]);

  const buttons = d
    ? [
        { label: `▶ ${d.playLabel}`, url: d.playUrl },
        ...(d.progress > 0 ? [{ label: '↺ Desde el principio', url: fromStart(d.playUrl) }] : []),
        ...(d.trailerUrl ? [{ label: 'Tráiler', url: d.trailerUrl }] : []),
      ].filter((b) => b.url)
    : [];
  const zones = d ? [buttons.length > 0, d.seasons.length > 1, d.episodes.length > 0] : [];
  const next = (from: number, dir: number) => {
    for (let z = from + dir; z >= 0 && z < zones.length; z += dir) if (zones[z]) return z;
    return from;
  };

  useKeys((k) => {
    if (k === 'back') return onBack();
    if (!d) return;
    if (k === 'up') return setZone(next(zone, -1));
    if (k === 'down') return setZone(next(zone, 1));
    if (zone === 0) {
      if (k === 'left') setBtn((b) => clamp(b - 1, 0, buttons.length - 1));
      else if (k === 'right') setBtn((b) => clamp(b + 1, 0, buttons.length - 1));
      else if (k === 'ok' || k === 'play' || k === 'playpause') buttons[btn] && onPlay(buttons[btn].url);
    } else if (zone === 1) {
      if (k === 'left') setSeason((x) => clamp(x - 1, 0, d.seasons.length - 1));
      else if (k === 'right') setSeason((x) => clamp(x + 1, 0, d.seasons.length - 1));
      else if (k === 'ok' && !d.seasons[season].selected) onSeason(d.seasons[season].link);
    } else if (zone === 2) {
      if (k === 'left') setEp((x) => clamp(x - 1, 0, d.episodes.length - 1));
      else if (k === 'right') setEp((x) => clamp(x + 1, 0, d.episodes.length - 1));
      else if (k === 'ok' || k === 'play' || k === 'playpause') d.episodes[ep].playUrl && onPlay(d.episodes[ep].playUrl);
    }
  }, active);

  if (error) return <div className={s.screen}><div className={s.loading}>No se pudo cargar: {error}</div></div>;
  if (!d) return <div className={s.screen}><div className={s.loading}>Cargando…</div></div>;

  const lift = zone === 2 ? -380 : zone === 1 ? -120 : 0;
  return (
    <div className={s.screen}>
      {d.hero && <Backdrop className={s.backdrop} image={d.hero} />}
      <div className={s.content} style={{ transform: `translateY(${lift}px)`, opacity: zone === 2 ? 0.35 : 1 }}>
        {d.logo ? <img className={s.logo} src={sized(d.logo, 640)} onError={fallbackTo(d.logo)} alt={d.title} /> : <div className={s.title}>{d.title}</div>}
        <div className={s.meta}>
          {d.rating && <span className={s.badge}>{d.rating}</span>}
          {d.year && <span>{d.year}</span>}
          {d.genres.slice(0, 3).map((g) => <span key={g}>{g}</span>)}
        </div>
        <div className={s.synopsis}>{d.synopsis}</div>
        {d.progress > 0 && <div className={s.progress}><div style={{ width: `${d.progress * 100}%` }} /></div>}
        <div className={s.buttons}>
          {buttons.map((b, i) => (
            <div key={b.label} className={[s.button, zone === 0 && btn === i && s.focused].filter(Boolean).join(' ')}>{b.label}</div>
          ))}
        </div>
      </div>
      <div className={s.lower} style={{ transform: `translateY(${lift}px)` }}>
        {d.seasons.length > 1 && (
          <div className={s.seasons} style={{ transform: `translateX(${-Math.max(0, season - 4) * 170}px)` }}>
            {d.seasons.map((z, i) => (
              <div key={z.link} className={[s.chip, z.selected && s.chipSel, zone === 1 && season === i && s.focused].filter(Boolean).join(' ')}>{z.name}</div>
            ))}
          </div>
        )}
        <div className={s.episodes} style={{ transform: `translateX(${-Math.max(0, ep - 1) * EP_STEP}px)` }}>
          {d.episodes.map((e, i) => (i < ep - 4 || i > ep + 6 ? null : <Ep key={e.id} ep={e} focused={zone === 2 && ep === i} left={i * EP_STEP} />))}
        </div>
      </div>
    </div>
  );
}
