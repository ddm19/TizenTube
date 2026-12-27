"use strict";

const fs = require('fs');
const http = require('http');
const ogHttps = require('https');
const https = require('./https.js');
const net = require('net');
const tls = require('tls');
const forge = require('node-forge');
const url = require('url');
const zlib = require('zlib');
const estado = require('./estado.js');
const filtro = require('./filtro.js');
const enlace = require('./enlace.js');
const presencia = require('./presencia.js');
const userScript = require('../userScript.json').codigo;

const proxyPort = 8101;
const HOSTS = ['www.youtube.com', 'youtube.com'];
const PUBLICIDAD = /(^|\.)(doubleclick\.net|googlesyndication\.com|googleadservices\.com)$/;

function fallo(e) {
    estado.errores++;
    estado.ultimoError = String(e && e.message || e).slice(0, 160);
}

function leer(origen, cb) {
    const trozos = [];
    origen.on('data', trozo => trozos.push(trozo));
    origen.on('end', () => cb(Buffer.concat(trozos)));
}

function descomprimir(cuerpo, tipo, cb) {
    if (tipo === 'gzip') return zlib.gunzip(cuerpo, cb);
    if (tipo === 'deflate') return zlib.inflate(cuerpo, cb);
    if (tipo && tipo !== 'identity') return cb(new Error('compresión ' + tipo));
    cb(null, cuerpo);
}

function propia(direccion) {
    const ip = String(direccion || '').replace('::ffff:', '');
    if (ip === '::1' || ip.indexOf('127.') === 0) return true;
    const redes = require('os').networkInterfaces();
    return Object.keys(redes).some(n => redes[n].some(d => d.address === ip));
}

function startServer() {
    const caCertificate = forge.pki.certificateFromPem(
        fs.readFileSync('/home/owner/share/tizentube-ca.crt', 'utf8')
    );

    const caPrivateKey = forge.pki.privateKeyFromPem(
        fs.readFileSync('/home/owner/share/tizentube-ca.key', 'utf8')
    );

    function createHostCertificate(hostname) {
        const keys = forge.pki.rsa.generateKeyPair(2048);
        const certificate = forge.pki.createCertificate();

        certificate.publicKey = keys.publicKey;
        certificate.serialNumber = Date.now().toString(16);
        certificate.validity.notBefore = new Date();
        certificate.validity.notAfter = new Date();
        certificate.validity.notAfter = new Date(
            certificate.validity.notBefore.getTime() + 397 * 24 * 60 * 60 * 1000
        );

        certificate.setSubject([{ name: 'commonName', value: hostname }]);
        certificate.setIssuer(caCertificate.subject.attributes);
        certificate.setExtensions([
            { name: 'basicConstraints', cA: false, critical: true },
            {
                name: 'keyUsage',
                digitalSignature: true,
                keyEncipherment: true,
                critical: true
            },
            { name: 'extKeyUsage', serverAuth: true },
            {
                name: 'subjectAltName',
                altNames: [{ type: 2, value: hostname }]
            },
            { name: 'subjectKeyIdentifier' },
            {
                name: 'authorityKeyIdentifier',
                keyIdentifier: caCertificate.generateSubjectKeyIdentifier().getBytes()
            }
        ]);

        certificate.sign(caPrivateKey, forge.md.sha256.create());

        return {
            key: forge.pki.privateKeyToPem(keys.privateKey),
            cert: forge.pki.certificateToPem(certificate) + forge.pki.certificateToPem(caCertificate)
        };
    }

    function tunnel(hostname, port, clientSocket, initialData) {
        const targetSocket = net.connect(port, hostname, () => {
            clientSocket.write(
                'HTTP/1.1 200 Connection Established\r\n\r\n'
            );

            if (initialData.length) {
                targetSocket.write(initialData);
            }

            clientSocket.pipe(targetSocket);
            targetSocket.pipe(clientSocket);
        });

        targetSocket.on('error', () => clientSocket.destroy());
        clientSocket.on('error', () => targetSocket.destroy());
    }

    const ytCertWWW = createHostCertificate('www.youtube.com');
    const ytCert = createHostCertificate('youtube.com');

    function mitm(hostname, port, clientSocket, initialData) {
        clientSocket.write(
            'HTTP/1.1 200 Connection Established\r\n\r\n'
        );

        const tlsServer = new tls.Server(
            hostname === 'www.youtube.com' ? ytCertWWW : ytCert
        );

        tlsServer.on('secureConnection', clientTlsSocket => {
            const httpServer = http.createServer(
                (request, response) => {
                    const isTvPath =
                        request.url === '/tv' ||
                        request.url.startsWith('/tv?');

                    const ruta = request.url;

                    if (ruta.indexOf('/tizentube/presencia') === 0) {
                        presencia.aviso(ruta.indexOf('v=1') > 0);
                        response.writeHead(204, { 'cache-control': 'no-store' });
                        return response.end();
                    }

                    if (filtro.bloqueada(ruta)) {
                        estado.bloqueadas++;
                        request.resume();
                        response.writeHead(204, { 'access-control-allow-origin': request.headers.origin || '*' });
                        return response.end();
                    }

                    const esApi = ruta.indexOf('/youtubei/v1/') === 0;
                    const esPlayer = /^\/youtubei\/v1\/player(\?|$)/.test(ruta);
                    const esEmparejar = ruta.indexOf('/api/lounge/pairing/') === 0;
                    const reqHeaders = Object.assign({}, request.headers);

                    if (isTvPath || esEmparejar) reqHeaders['accept-encoding'] = 'identity';
                    else if (esApi) reqHeaders['accept-encoding'] = 'gzip';

                    const httpsModule = parseInt(process.version.split('.')[0].replace('v', '')) >= 13 ? ogHttps : https;

                    const pedir = (cuerpoNuevo, codificado) => {
                        if (cuerpoNuevo) {
                            delete reqHeaders['transfer-encoding'];
                            if (!codificado) delete reqHeaders['content-encoding'];
                            reqHeaders['content-length'] = cuerpoNuevo.length;
                        }

                        const targetRequest = httpsModule.request({
                            hostname,
                            port,
                            method: request.method,
                            path: ruta,
                            headers: reqHeaders,
                            servername: hostname,
                            rejectUnauthorized: true,
                            maxHeaderSize: 1024 * 1024
                        }, targetResponse => {
                            const headers = Object.assign({}, targetResponse.headers);
                            const esJson = /json/.test(headers['content-type'] || '');

                            if (ruta.indexOf('/api/lounge/bc/bind') === 0) {
                                enlace.conexion(ruta);
                                estado.enlaces++;
                                estado.ultimoEnlace = Date.now();
                                targetResponse.on('close', () => estado.enlaces--);
                            }

                            if (!isTvPath && !esEmparejar && !(esApi && esJson)) {
                                response.writeHead(targetResponse.statusCode, headers);
                                return targetResponse.pipe(response);
                            }

                            leer(targetResponse, original => {
                                const enviar = (cuerpo, tipo) => {
                                    delete headers['transfer-encoding'];
                                    delete headers['content-encoding'];
                                    if (tipo) headers['content-encoding'] = tipo;
                                    headers['content-length'] = cuerpo.length;
                                    response.writeHead(targetResponse.statusCode, headers);
                                    response.end(cuerpo);
                                };

                                descomprimir(original, headers['content-encoding'], (error, plano) => {
                                    if (error) {
                                        fallo(error);
                                        return enviar(original, headers['content-encoding']);
                                    }
                                    const texto = plano.toString('utf8');

                                    if (esEmparejar) {
                                        enlace.respuesta(ruta, texto);
                                        return enviar(plano);
                                    }

                                    if (esApi) {
                                        let limpio = texto;
                                        try {
                                            limpio = filtro.respuesta(texto);
                                            estado.respuestas++;
                                        } catch (e) {
                                            fallo(e);
                                        }
                                        return enviar(limpio === texto ? plano : Buffer.from(limpio, 'utf8'));
                                    }

                                    estado.paginas++;
                                    estado.ultimaPagina = Date.now();
                                    delete headers['content-security-policy-report-only'];
                                    headers['content-security-policy'] = [
                                        "default-src * data: blob: 'unsafe-inline' 'unsafe-eval'",
                                        'img-src * data: blob:',
                                        'media-src * data: blob:',
                                        "script-src * data: blob: 'unsafe-inline' 'unsafe-eval'",
                                        "style-src * data: blob: 'unsafe-inline'",
                                        'connect-src *',
                                        'font-src * data:'
                                    ].join('; ');

                                    const pagina = texto.replace(
                                        /<meta\b[^>]*http-equiv\s*=\s*["']Content-Security-Policy(?:-Report-Only)?["'][^>]*>/gi,
                                        ''
                                    ).replace('</body>', () => `<script src="/tv_config_tizentube.js?v=${estado.inicio}"></script></body>`);
                                    enviar(Buffer.from(pagina, 'utf8'));
                                });
                            });
                        });

                        let cerrada = false;
                        response.on('close', () => {
                            cerrada = true;
                            targetRequest.destroy();
                        });

                        targetRequest.on('error', error => {
                            if (!cerrada) fallo(error);
                            response.destroy();
                        });

                        if (cuerpoNuevo) targetRequest.end(cuerpoNuevo);
                        else request.pipe(targetRequest);
                    };

                    if (ruta.indexOf('/tv_config_tizentube.js') === 0) {
                        const cuerpo = Buffer.from(userScript, 'utf8');
                        response.writeHead(200, {
                            'content-type': 'application/javascript; charset=utf-8',
                            'content-length': cuerpo.length,
                            'cache-control': 'no-cache'
                        });
                        return response.end(cuerpo);
                    }

                    if (!esPlayer || request.method !== 'POST') return pedir();

                    leer(request, original => {
                        descomprimir(original, request.headers['content-encoding'], (error, plano) => {
                            if (error) {
                                fallo(error);
                                return pedir(original, true);
                            }
                            try {
                                pedir(Buffer.from(filtro.peticion(plano.toString('utf8')), 'utf8'));
                            } catch (e) {
                                fallo(e);
                                pedir(plano);
                            }
                        });
                    });
                }
            );

            httpServer.timeout = 0;
            httpServer.keepAliveTimeout = 65000;
            httpServer.emit('connection', clientTlsSocket);
        });

        tlsServer.on('tlsClientError', () => {
            clientSocket.destroy();
        });

        if (initialData && initialData.length) {
            clientSocket.unshift(initialData);
        }

        tlsServer.emit('connection', clientSocket);
    }

    const proxyServer = http.createServer((request, response) => {
        if (!propia(request.socket.remoteAddress)) return response.destroy();
        const targetUrl = url.parse(request.url);

        const targetRequest = http.request({
            hostname: targetUrl.hostname,
            port: targetUrl.port || 80,
            method: request.method,
            path: targetUrl.pathname + targetUrl.search,
            headers: request.headers
        }, targetResponse => {
            response.writeHead(
                targetResponse.statusCode,
                targetResponse.headers
            );

            targetResponse.pipe(response);
        });

        targetRequest.on('error', () => response.destroy());
        request.pipe(targetRequest);
    });

    proxyServer.on('connect', (request, clientSocket, initialData) => {
        const reqUrl = request.url.split(':');
        const hostname = reqUrl[0];
        const port = reqUrl[1] || 443;

        if (!propia(clientSocket.remoteAddress)) return clientSocket.destroy();

        estado.ultimaConexion = Date.now();

        if (PUBLICIDAD.test(hostname)) {
            estado.bloqueadas++;
            return clientSocket.end('HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n');
        }

        if (HOSTS.indexOf(hostname) < 0) {
            estado.otros[hostname] = (estado.otros[hostname] || 0) + 1;
            return tunnel(
                hostname,
                Number(port),
                clientSocket,
                initialData
            );
        }

        mitm(
            hostname,
            Number(port),
            clientSocket,
            initialData
        );
    });

    proxyServer.timeout = 0;
    proxyServer.on('error', fallo);
    proxyServer.listen(proxyPort, '0.0.0.0', () => {
        estado.filtro = true;
    });
}

module.exports = startServer;