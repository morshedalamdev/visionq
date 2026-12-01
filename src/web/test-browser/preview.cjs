// Loopback-only replay of the browser acceptance fixtures for design review.
const http = require("node:http");
const fs = require("node:fs/promises");
const path = require("node:path");
const { fixture } = require("./fixture.cjs");
const root = path.resolve(__dirname, "../dist");
const { respond } = fixture(root);
const port = Number(process.env.PORT || 43721);
const origin = "http://127.0.0.1:" + port;
const mime = {
  ".html": "text/html",
  ".js": "application/javascript",
  ".css": "text/css",
  ".webp": "image/webp",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
};
const server = http.createServer(async (req, res) => {
  try {
    if (req.headers.host !== "127.0.0.1:" + port) {
      res.writeHead(403).end();
      return;
    }
    const url = new URL(req.url, origin);
    const send = async ({ json, status = 200, path: file }) => {
      let body = file ? await fs.readFile(file) : JSON.stringify(json);
      if (file?.endsWith("index.html"))
        body = body
          .toString()
          .replace(
            "<body>",
            '<body><aside style="text-align:center;background:#fff2d5;color:#513500;padding:6px">Local demo · Inspection results replay a sample steel image.</aside>',
          );
      res
        .writeHead(status, {
          "Content-Type": file
            ? mime[path.extname(file)] || "application/octet-stream"
            : "application/json",
          "Cache-Control": "no-store",
        })
        .end(body);
    };
    if (url.pathname.startsWith("/api/")) {
      req.resume();
      await respond({
        request: () => ({
          url: () => url.href,
          method: () => req.method,
          headers: () => req.headers,
        }),
        fulfill: send,
      });
      return;
    }
    const file = path.resolve(
      root,
      "." + (url.pathname === "/" ? "/index.html" : url.pathname),
    );
    if (!file.startsWith(root + path.sep)) {
      res.writeHead(404).end();
      return;
    }
    await send({ path: file });
  } catch {
    if (!res.headersSent) res.writeHead(404);
    res.end();
  }
});
server.listen(port, "127.0.0.1", () =>
  console.log(
    "Local synthetic design review:",
    origin,
    " •  Operator token: visitor-fixture\nDetector and answer responses replay fixed examples. Restart to clear history.",
  ),
);
