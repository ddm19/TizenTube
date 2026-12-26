export interface Card {
  id: string;
  title: string;
  image: string;
  link: string;
  kind: string;
  synopsis: string;
  rating: string;
  year: string;
  progress: number;
  playUrl: string;
  playLabel: string;
}

export interface Row {
  title: string;
  cards: Card[];
}

export interface Home {
  hero: Card[];
  rows: Row[];
  profile: string;
}

export interface Episode {
  id: string;
  number: number;
  title: string;
  synopsis: string;
  runtime: string;
  image: string;
  playUrl: string;
  playLabel: string;
  progress: number;
}

export interface Season {
  name: string;
  link: string;
  selected: boolean;
}

export interface Detail {
  id: string;
  title: string;
  synopsis: string;
  logo: string;
  hero: string;
  rating: string;
  year: string;
  genres: string[];
  playUrl: string;
  playLabel: string;
  progress: number;
  trailerUrl: string;
  seasons: Season[];
  episodes: Episode[];
}

type Loose = ReturnType<typeof JSON.parse>;
type Json = Record<string, Loose>;

const HEADERS = { accept: 'application/json', 'x-requested-with': 'XMLHttpRequest' };

export async function fetchJson(path: string): Promise<Json> {
  const res = await fetch(path, { headers: HEADERS, credentials: 'include' });
  if (!res.ok) throw new Error(`${res.status} ${path}`);
  return res.json();
}

const str = (v: unknown): string => (typeof v === 'string' ? v : '');

function toCard(e: Json): Card | null {
  const link = str(e.link?.url);
  if (!link) return null;
  const pb = e.playbackAction || {};
  return {
    id: str(e.gti) || link,
    title: str(e.displayTitle) || str(e.title),
    image: str(e.images?.cover?.url) || str(e.images?.hero?.url) || str(e.images?.boxart?.url),
    link,
    kind: str(e.entityType),
    synopsis: str(e.synopsis),
    rating: str(e.maturityRatingBadge?.displayText),
    year: str(e.releaseYear),
    progress: typeof e.progress?.percentage === 'number' ? e.progress.percentage : 0,
    playUrl: str(pb.fallbackUrl),
    playLabel: str(pb.label),
  };
}

function toRows(body: Json | null | undefined): Home {
  const hero: Card[] = [];
  const rows: Row[] = [];
  for (const c of (body?.containers || []) as Json[]) {
    const cards = (c.entities || []).map(toCard).filter(Boolean) as Card[];
    if (!cards.length) continue;
    if (/Hero/i.test(str(c.containerType))) hero.push(...cards);
    else rows.push({ title: str(c.title) || str(c.text) || '', cards });
  }
  return { hero, rows, profile: str(body?.sitewide?.['sitewide-navigation-bar']?.profiles?.activeProfile?.name) };
}

const homes = new Map<string, { at: number; data: Home }>();
const HOME_KEY = 'pn_home';
const HOME_MAX_AGE = 24 * 3600 * 1000;
const FRESH = 5 * 60 * 1000;

export function cachedHome(path: string): { data: Home; fresh: boolean } | null {
  const hit = homes.get(path);
  if (hit) return { data: hit.data, fresh: Date.now() - hit.at < FRESH };
  if (path !== '/') return null;
  try {
    const saved = JSON.parse(localStorage.getItem(HOME_KEY) || 'null');
    if (saved?.data?.rows?.length && Date.now() - saved.at < HOME_MAX_AGE) return { data: saved.data, fresh: false };
  } catch {
    localStorage.removeItem(HOME_KEY);
  }
  return null;
}

function hydratedBody(): Json | null {
  const el = document.getElementById('dv-web-page-hydration-data');
  if (!el?.textContent) return null;
  try {
    return JSON.parse(el.textContent)?.init?.preparations?.body || null;
  } catch {
    return null;
  }
}

export async function loadHome(path = '/'): Promise<Home> {
  let body = path === '/' ? hydratedBody() : null;
  if (!body?.containers?.length) {
    const j = await fetchJson(path);
    body = j.body?.containers ? j.body : j.page;
  }
  const data = toRows(body);
  if (data.rows.length) {
    const entry = { at: Date.now(), data };
    homes.set(path, entry);
    if (path === '/') {
      try {
        localStorage.setItem(HOME_KEY, JSON.stringify(entry));
      } catch {
        /* sin almacenamiento */
      }
    }
  }
  return data;
}

export async function search(phrase: string): Promise<Home> {
  const j = await fetchJson(`/search/ref=atv_nb_sug?phrase=${encodeURIComponent(phrase)}`);
  return toRows(j.body);
}

function playbackOf(action: Json | undefined): Json {
  const list: Json[] = action?.primaryActions || [];
  const play = list.find((a) => a.actionType === 'PLAY' && !a.payload?.playback?.isTrailer) || list[0];
  return play?.payload?.playback || {};
}

const details = new Map<string, Detail>();

export const cachedDetail = (link: string): Detail | null => details.get(link) || null;

export async function loadDetail(link: string): Promise<Detail> {
  const j = await fetchJson(link);
  const atf = j.body?.atf?.state || {};
  const btf = j.body?.btf?.state || {};
  const id: string = atf.pageTitleId || btf.pageTitleId || '';
  const head: Json = atf.detail?.headerDetail?.[id] || {};
  const atfAction: Json = atf.action?.atf?.[id] || {};
  const pb = playbackOf(atfAction);
  const trailer = [...(atfAction.secondaryActions || []), ...(atfAction.primaryActions || [])].find(
    (a: Json) => a.payload?.playback?.isTrailer,
  );
  const epDetails: Json = btf.detail?.detail || {};
  const episodes: Episode[] = Object.entries(epDetails)
    .filter(([, d]: [string, Loose]) => d?.titleType === 'episode')
    .map(([gti, d]: [string, Loose]) => {
      const epb = playbackOf(btf.action?.btf?.[gti]);
      return {
        id: gti,
        number: Number(d.episodeNumber) || 0,
        title: str(d.title),
        synopsis: str(d.synopsis),
        runtime: str(d.runtime),
        image: str(d.images?.covershot) || str(d.images?.packshot),
        playUrl: str(epb.playbackURL),
        playLabel: str(epb.label),
        progress: typeof epb.progress === 'number' ? epb.progress : 0,
      };
    })
    .sort((a, b) => a.number - b.number);
  const seasons: Season[] = (atf.seasons?.[id] || []).map((s: Json) => ({
    name: str(s.displayName),
    link: str(s.seasonLink),
    selected: !!s.isSelected || Number(s.sequenceNumber) === Number(head.seasonNumber),
  }));
  const detail: Detail = {
    id,
    title: str(head.parentTitle) || str(head.title),
    synopsis: str(head.synopsis),
    logo: str(head.images?.titleLogo),
    hero: str(head.images?.heroshot) || str(head.images?.covershot),
    rating: str(head.ratingBadge?.displayText),
    year: String(head.releaseYear || ''),
    genres: (head.genres || []).map((g: Json) => str(g.text)).filter(Boolean),
    playUrl: str(pb.playbackURL),
    playLabel: str(pb.label) || 'Reproducir',
    progress: typeof pb.progress === 'number' ? pb.progress : 0,
    trailerUrl: str(trailer?.payload?.playback?.playbackURL),
    seasons,
    episodes,
  };
  details.set(link, detail);
  return detail;
}
