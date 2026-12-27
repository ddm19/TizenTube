"use strict";

const estado = require('./estado.js');

const RUTAS = /^\/(api\/stats\/ads|pagead\/|ptracking|get_midroll_info|pcs\/activeview|youtubei\/v1\/ad_)/;
const RENDERERS = /^(adSlot|adPlacement|tvMasthead|masthead|videoMastheadAd|displayAd|inFeedAd|promotedVideo|promotedVideoInline|promotedSparklesWeb|promotedSparklesTextSearch|compactPromotedVideo|compactPromotedItem|searchPyv|instreamVideoAd|linearAdSequence|statementBanner|bannerPromo)Renderer$/;
const CAMPOS = { adPlacements: [], adSlots: [], playerAds: [], adBreakHeartbeatParams: undefined, adParams: undefined };
const SOSPECHOSO = /(^|[a-z])Ads?[A-Z]\w*(Renderer|ViewModel)$|^ads?[A-Z]\w*(Renderer|ViewModel)$|[sS]ponsor|[pP]romot/;
const INDICIO = /"(adPlacements|adSlots|playerAds|adBreakHeartbeatParams|adParams|adClientParams|[a-zA-Z]*(adSlot|[mM]asthead|promoted|Promoted|displayAd|inFeedAd|searchPyv|statementBanner|bannerPromo)[a-zA-Z]*Renderer)"/;

function esAnuncio(x) {
    if (!x || typeof x !== 'object' || Array.isArray(x)) return false;
    const claves = Object.keys(x);
    for (let i = 0; i < claves.length; i++) {
        if (RENDERERS.test(claves[i])) return true;
    }
    const reel = x.command && x.command.reelWatchEndpoint;
    return !!(reel && reel.adClientParams && reel.adClientParams.isAd);
}

function estanteVacio(x) {
    const estante = x && x.shelfRenderer;
    const lista = estante && estante.content && estante.content.horizontalListRenderer;
    return !!(lista && Array.isArray(lista.items) && lista.items.length === 0);
}

function limpiar(x) {
    let quitados = 0;
    if (Array.isArray(x)) {
        for (let i = x.length - 1; i >= 0; i--) {
            if (esAnuncio(x[i])) {
                x.splice(i, 1);
                quitados++;
                continue;
            }
            const n = limpiar(x[i]);
            quitados += n;
            if (n && estanteVacio(x[i])) x.splice(i, 1);
        }
        return quitados;
    }
    if (!x || typeof x !== 'object') return 0;
    const claves = Object.keys(x);
    for (let i = 0; i < claves.length; i++) {
        const k = claves[i];
        if (Object.prototype.hasOwnProperty.call(CAMPOS, k)) {
            quitados += Array.isArray(x[k]) ? x[k].length : 1;
            if (CAMPOS[k] === undefined) delete x[k];
            else x[k] = [];
        } else if (RENDERERS.test(k)) {
            delete x[k];
            quitados++;
        } else {
            if (SOSPECHOSO.test(k)) estado.sospechosos[k] = (estado.sospechosos[k] || 0) + 1;
            quitados += limpiar(x[k]);
        }
    }
    return quitados;
}

function respuesta(texto) {
    if (!INDICIO.test(texto)) return texto;
    const datos = JSON.parse(texto);
    const n = limpiar(datos);
    if (!n) return texto;
    estado.anuncios += n;
    return JSON.stringify(datos);
}

function peticion(texto) {
    const datos = JSON.parse(texto);
    datos.playbackContext = datos.playbackContext || {};
    datos.playbackContext.contentPlaybackContext = datos.playbackContext.contentPlaybackContext || {};
    datos.playbackContext.contentPlaybackContext.isInlinePlaybackNoAd = true;
    return JSON.stringify(datos);
}

module.exports = {
    bloqueada: ruta => RUTAS.test(ruta),
    respuesta,
    peticion
};
