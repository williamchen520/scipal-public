const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const PORT = process.env.E2E_PORT || 4173;
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.pdf': 'application/pdf',
  '.json': 'application/json',
};

http.createServer((req, res) => {
  const url = new URL(req.url, `http://127.0.0.1:${PORT}`);
  let rel = decodeURIComponent(url.pathname);
  if (rel === '/sample.pdf') {
    const pdf = path.resolve(__dirname, 'sample.pdf');
    const body = fs.readFileSync(pdf);
    res.writeHead(200, { 'Content-Type': 'application/pdf', 'Content-Length': body.length, 'X-SciPal-License': 'CC BY-NC 4.0' });
    return res.end(body);
  }
  if (rel === '/') rel = '/viewer-vue.html';
  const file = path.resolve(ROOT, `frontend${rel}`);
  if (!file.startsWith(path.resolve(ROOT, 'frontend')) || !fs.existsSync(file)) {
    res.writeHead(404); return res.end('not found');
  }
  const body = fs.readFileSync(file);
  res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Content-Length': body.length });
  res.end(body);
}).listen(PORT, '127.0.0.1', () => console.log(`e2e server on ${PORT}`));
