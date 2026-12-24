# Primen't — datos de primevideo.com (UA Chrome Windows)

Cabeceras JSON: `accept: application/json`, `x-requested-with: XMLHttpRequest`, mismo origen www.primevideo.com.

- Portada: `<script id="dv-web-page-hydration-data">` → `init.preparations.body.containers[]` (`containerType`, `title`, `entities[]`, `isContinueWatching`, `paginationServiceToken`).
- Entidad: `displayTitle`, `entityType`, `images.cover.url`, `link.url` (/detail/ID?jic=…), `playbackAction{titleID, resumeTime, fallbackUrl=/detail/EP?autoplay=1&t=N, label}`, `progress.percentage`, `synopsis`, `maturityRatingBadge.displayText`, `releaseYear`.
- Ficha JSON `/detail/{compactGTI}`: `body.atf.state` (`pageTitleId`, `detail.headerDetail[id]{title,synopsis,images{heroshot,titleLogo,covershot,packshot},ratingBadge,releaseYear,genres,seasonNumber}`, `seasons[id][]{seasonId,seasonLink,displayName,sequenceNumber,isSelected}`, `action.atf[id].primaryActions[].payload.playback{playbackURL,label,resumeTime,runTime,progress,playbackID}`), `body.btf.state` (`detail.detail[epGti]{title,synopsis,episodeNumber,runtime,duration,images}`, `action.btf[epGti].primaryActions[0].payload.playback`).
- Búsqueda JSON `/search/ref=atv_nb_sug?phrase=…`: `body.containers[]` con entidades como la portada.
- Reproducir: navegar a `playbackURL` (`/detail/EP?autoplay=1&t=N`). Solo Widevine (PlayReady cuelga la app); 1080p comprobado.
- ID de La que se avecina: `0HHCS02324Z5XLVFA2WCWMW36S` (S, no 5).
