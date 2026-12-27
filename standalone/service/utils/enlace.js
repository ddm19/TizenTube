"use strict";

const querystring = require('querystring');
const estado = require('./estado.js');

function nombres(x, prefijo, salida) {
    if (Array.isArray(x)) {
        if (x.length) nombres(x[0], `${prefijo}[]`, salida);
    } else if (x && typeof x === 'object') {
        Object.keys(x).forEach(k => nombres(x[k], prefijo ? `${prefijo}.${k}` : k, salida));
    } else {
        salida.push(prefijo || typeof x);
    }
    return salida;
}

function peticion(ruta, texto) {
    const nombre = ruta.split('?')[0].split('/').pop();
    let campos;
    try {
        campos = JSON.parse(texto);
    } catch (e) {
        campos = Object.assign({}, querystring.parse(texto));
    }
    estado.camposCast[`> ${nombre}`] = nombres(campos, '', []);
}

function respuesta(ruta, texto) {
    const nombre = ruta.split('?')[0].split('/').pop();
    try {
        estado.camposCast[`< ${nombre}`] = nombres(JSON.parse(texto), '', []);
    } catch (e) {
        estado.camposCast[`< ${nombre}`] = [`texto ${texto.length}`];
    }
    const lote = /"screenId"\s*:\s*"([\w-]{10,})"/.exec(texto);
    if (lote) estado.pantalla = lote[1];
}

module.exports = { peticion, respuesta };
