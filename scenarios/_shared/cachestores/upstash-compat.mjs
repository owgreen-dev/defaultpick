// Compat shim in front of @humanwhocodes/upstash-redis-server, the local stand-in for
// Upstash Redis's REST API. The stand-in ignores the `Upstash-Encoding: base64` request
// header, which the official Python SDK always sends (it then fails to decode plain
// replies) and the JS SDK sends by default. This shim forwards each request and, when
// that header is set, base64-encodes the reply's strings the way Upstash does:
// "all strings in the response will be base64 encoded, except for the "OK" response"
// (Upstash REST API docs); nested arrays are encoded too, numbers, null and errors are
// not (as in Serverless Redis HTTP, the stand-in Upstash's docs point to).
//
// Usage: node upstash-compat.mjs <listen port> <stand-in base URL>
import http from "node:http";
import { fileURLToPath } from "node:url";

function encodeValue(v) {
  if (typeof v === "string") return v === "OK" ? v : Buffer.from(v, "utf8").toString("base64");
  if (Array.isArray(v)) return v.map(encodeValue);
  return v;
}

function encodeReply(reply) {
  if (reply && typeof reply === "object" && !Array.isArray(reply) && "result" in reply) {
    return { ...reply, result: encodeValue(reply.result) };
  }
  return reply; // errors and anything else stay as they are
}

/** Base64-encodes a single-command reply or each reply of a pipeline/transaction. */
export function encodeBody(body) {
  return Array.isArray(body) ? body.map(encodeReply) : encodeReply(body);
}

function serve(port, upstream) {
  const server = http.createServer(async (req, res) => {
    try {
      const chunks = [];
      for await (const c of req) chunks.push(c);
      const encode = String(req.headers["upstash-encoding"] ?? "").toLowerCase() === "base64";
      const headers = { ...req.headers };
      delete headers["upstash-encoding"];
      delete headers.host;
      delete headers["content-length"];
      const up = await fetch(new URL(req.url, upstream), {
        method: req.method,
        headers,
        body: chunks.length ? Buffer.concat(chunks) : undefined,
      });
      let text = await up.text();
      if (encode && (up.headers.get("content-type") ?? "").includes("json")) {
        try {
          text = JSON.stringify(encodeBody(JSON.parse(text)));
        } catch {} // not JSON after all: pass it through
      }
      res.writeHead(up.status, { "content-type": up.headers.get("content-type") ?? "application/json" });
      res.end(text);
    } catch (e) {
      res.writeHead(502, { "content-type": "application/json" });
      res.end(JSON.stringify({ error: `upstash-compat: ${e?.message ?? e}` }));
    }
  });
  server.listen(port, "127.0.0.1");
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  serve(Number(process.argv[2]), process.argv[3]);
}
