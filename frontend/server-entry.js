import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import server from './dist/server/server.js';

const PORT = process.env.PORT || 3000;
const STATIC_DIR = './dist/client';

const MIME_TYPES = {
  '.css': 'text/css',
  '.js': 'application/javascript',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
};

const httpServer = createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host}`);
  const pathname = url.pathname;
  
  if (pathname.startsWith('/assets/')) {
    const resolvedBase = resolve(STATIC_DIR);
    const filePath = resolve(resolvedBase, `.${pathname}`);

    if (!filePath.startsWith(resolvedBase)) {
      res.statusCode = 403;
      res.end('Forbidden');
      return;
    }

    const ext = pathname.slice(pathname.lastIndexOf('.'));

    try {
      const content = readFileSync(filePath);
      res.statusCode = 200;
      res.setHeader('Content-Type', MIME_TYPES[ext] || 'application/octet-stream');
      res.setHeader('Cache-Control', 'public, max-age=31536000, immutable');
      res.end(content);
      return;
    } catch (err) {
      res.statusCode = 404;
      res.end('Not found');
      return;
    }
  }
  
  const hasBody = req.method !== 'GET' && req.method !== 'HEAD';
  const request = new Request(url, {
    method: req.method,
    headers: new Headers(Object.entries(req.headers)),
    ...(hasBody && {
      duplex: 'half',
      body: new ReadableStream({
        start(controller) {
          req.on('data', chunk => controller.enqueue(chunk));
          req.on('end', () => controller.close());
          req.on('error', err => controller.error(err));
        }
      })
    })
  });

  try {
    const response = await server.fetch(request);
    
    res.statusCode = response.status;
    res.statusMessage = response.statusText;
    
    for (const [key, value] of response.headers.entries()) {
      res.setHeader(key, value);
    }
    
    if (response.body) {
      const reader = response.body.getReader();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        res.write(value);
      }
    }
    res.end();
  } catch (err) {
    console.error('Server error:', err);
    res.statusCode = 500;
    res.end('Internal Server Error');
  }
});

httpServer.listen(PORT, () => {
  console.log(`TanStack Start server running on port ${PORT}`);
});
