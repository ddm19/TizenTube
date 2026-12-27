const http = require('http');
const url = require('url');
const estado = require('./estado.js');
const enlace = require('./enlace.js');

const PORT = 8091;
const PERMITIDAS = ['192.168.1.236', '127.0.0.1'];
const EDEN = 'http://samsung.com/appcontrol/operation/eden_resume';
let primeId = null;

function buscarPrime(cb) {
    if (primeId) return cb(primeId);
    tizen.application.getAppsInfo((apps) => {
        const app = apps.filter(a => a.id === 'org.tizen.primevideo')[0] || apps.filter(a => /prime\s*video/i.test(a.name) && !/dummy/i.test(a.id))[0];
        primeId = app ? app.id : null;
        cb(primeId);
    }, () => cb(null));
}

function responder(res, codigo, datos) {
    res.writeHead(codigo, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(datos));
}

function abrirPrime(gti, res) {
    buscarPrime((id) => {
        if (!id) return responder(res, 500, { ok: false, error: 'Prime Video no encontrado' });
        try {
            const control = new tizen.ApplicationControl(EDEN, null, null, null, [
                new tizen.ApplicationControlData('PAYLOAD', [JSON.stringify({ values: gti })])
            ]);
            tizen.application.launchAppControl(control, id,
                () => responder(res, 200, { ok: true, app: id, gti }),
                (e) => responder(res, 500, { ok: false, app: id, error: `${e.name}: ${e.message}` }));
        } catch (e) {
            responder(res, 500, { ok: false, error: String(e) });
        }
    });
}

function iniciar() {
    const servidor = http.createServer((req, res) => {
        const ip = String(req.socket.remoteAddress || '').replace('::ffff:', '');
        if (PERMITIDAS.indexOf(ip) < 0) return responder(res, 403, { ok: false });
        const u = url.parse(req.url, true);
        if (u.pathname === '/estado') return buscarPrime((id) => responder(res, 200, { ok: true, prime: id }));
        if (u.pathname === '/youtube') return responder(res, 200, Object.assign({ ok: true, node: process.version, ahora: Date.now() }, estado));
        if (u.pathname === '/emparejar') {
            const codigo = String(u.query.codigo || '');
            const dispositivo = String(u.query.dispositivo || '');
            if (req.method !== 'POST' || !/^[\w-]{4,80}$/.test(codigo) || !/^[\w-]{8,64}$/.test(dispositivo)) return responder(res, 400, { ok: false });
            return enlace.emparejar(codigo, String(u.query.nombre || 'TV').slice(0, 60), dispositivo,
                (c, error) => responder(res, c === 200 ? 200 : 502, { ok: c === 200, codigo: c, error }));
        }
        if (u.pathname === '/prime') {
            const gti = String(u.query.gti || '');
            if (!/^amzn1\.dv\.gti\.[0-9a-f-]{36}$/.test(gti)) return responder(res, 400, { ok: false, error: 'gti no válido' });
            return abrirPrime(gti, res);
        }
        responder(res, 404, { ok: false });
    });
    servidor.on('error', () => {});
    servidor.listen(PORT, '0.0.0.0');
}

module.exports = iniciar;
