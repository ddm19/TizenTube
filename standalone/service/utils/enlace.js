"use strict";

const https = require('https');
const querystring = require('querystring');
const url = require('url');
const estado = require('./estado.js');

let clave = '';

function conexion(ruta) {
    const secreto = url.parse(ruta, true).query.screenIdSecret;
    if (!secreto) return;
    clave = secreto;
    estado.conClave = true;
}

function respuesta(ruta, texto) {
    const lote = /"screenId"\s*:\s*"([\w-]{10,})"/.exec(texto);
    if (lote) estado.pantalla = lote[1];
    const secreto = /"screenIdSecret"\s*:\s*"([^"]+)"/.exec(texto);
    if (secreto) {
        clave = JSON.parse(`"${secreto[1]}"`);
        estado.conClave = true;
    }
}

function emparejar(codigo, nombre, dispositivo, cb) {
    if (!estado.pantalla || !clave) return cb(409, 'sin pantalla');
    const cuerpo = querystring.stringify({
        access_type: 'permanent',
        app: 'lb-v4',
        pairing_code: codigo,
        screen_id: estado.pantalla,
        screenIdSecret: clave,
        enforce_screen_id_secret_validation: 'true',
        screen_name: nombre,
        device_id: dispositivo
    });
    const peticion = https.request({
        hostname: 'www.youtube.com',
        path: '/api/lounge/pairing/register_pairing_code',
        method: 'POST',
        headers: {
            'content-type': 'application/x-www-form-urlencoded',
            'content-length': Buffer.byteLength(cuerpo)
        }
    }, r => {
        r.resume();
        r.on('end', () => cb(r.statusCode, r.statusCode === 200 ? '' : String(r.statusMessage)));
    });
    peticion.setTimeout(10000, () => peticion.destroy(new Error('sin respuesta')));
    peticion.on('error', e => cb(502, e.message));
    peticion.end(cuerpo);
}

module.exports = { conexion, respuesta, emparejar };
