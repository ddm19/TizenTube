"use strict";

const http = require('http');
const estado = require('./estado.js');

const MOTOR = '111299001912';
const GRACIA = 3000;
const SILENCIO = 45000;
const PASO = 10000;

let ultimo = 0;
let paso = Date.now();
let espera = null;

function cerrar(motivo) {
    if (!ultimo) return;
    clearTimeout(espera);
    ultimo = 0;
    estado.visible = false;
    const peticion = http.request({ hostname: '127.0.0.1', port: 8001, path: `/api/v2/applications/${MOTOR}`, method: 'DELETE' }, r => {
        r.resume();
        estado.cierre = `${motivo} ${r.statusCode}`;
    });
    peticion.setTimeout(5000, () => peticion.destroy());
    peticion.on('error', e => { estado.cierre = `${motivo} ${e.message}`; });
    peticion.end();
}

function aviso(visible) {
    clearTimeout(espera);
    estado.visible = visible;
    if (visible) ultimo = Date.now();
    else if (ultimo) espera = setTimeout(() => cerrar('oculto'), GRACIA);
}

setInterval(() => {
    const ahora = Date.now();
    if (ahora - paso > PASO * 2 && ultimo) ultimo = ahora;
    paso = ahora;
    if (ultimo && ahora - ultimo > SILENCIO) cerrar('silencio');
}, PASO);

module.exports = { aviso };
