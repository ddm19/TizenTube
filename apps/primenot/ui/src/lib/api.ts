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

function toRows(containers: Json[]): Home {
  const hero: Card[] = [];
  const rows: Row[] = [];
  for (const c of containers || []) {
    const cards = (c.entities || []).map(toCard).filter(Boolean) as Card[];
    if (!cards.length) continue;
    if (/Hero/i.test(str(c.containerType))) hero.push(...cards);
    else rows.push({ title: str(c.title) || str(c.text) || '', cards });
  }
  return { hero, rows };
}

export async function loadHome(path = '/'): Promise<Home> {
  const el = document.getElementById('dv-web-page-hydration-data');
  if (el && path === '/' && el.textContent) {
    try {
      const data = JSON.parse(el.textContent);
      const containers = data?.init?.preparations?.body?.containers;
      if (containers?.length) return toRows(containers);
    } catch {
      /* fallback a la petición */
    }
  }
  const j = await fetchJson(path);
  return toRows(j.body?.containers || j.page?.containers || []);
}

export async function search(phrase: string): Promise<Home> {
  const j = await fetchJson(`/search/ref=atv_nb_sug?phrase=${encodeURIComponent(phrase)}`);
  return toRows(j.body?.containers || []);
}

function playbackOf(action: Json | undefined): Json {
  const list: Json[] = action?.primaryActions || [];
  const play = list.find((a) => a.actionType === 'PLAY' && !a.payload?.playback?.isTrailer) || list[0];
  return play?.payload?.playback || {};
}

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
  return {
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
}

export function activeProfile(): string {
  const el = document.querySelector('[data-testid^="active-profile-"]') as HTMLElement | null;
  return el ? el.dataset.testid!.replace('active-profile-', '') : '';
}
