# Draft issue for humanwhocodes/upstash-redis-server

Status: draft, not posted. Post from OG's account outside weekday 8am–5pm.
Where: https://github.com/humanwhocodes/upstash-redis-server/issues/new
When fixed: drop `scenarios/_shared/cachestores/upstash-compat.mjs` (and its tests), and
point `UPSTASH_REDIS_REST_URL` straight at the server.

---

**Title:** Support the `Upstash-Encoding: base64` request header (needed by upstash-redis for Python)

Thanks for the Upstash Redis server. We use `@humanwhocodes/upstash-redis-server` 1.0.0 to
test code that uses Upstash Redis offline.

**The Python SDK can't read its replies.** `upstash-redis` 1.10.0 (Python) sends
`Upstash-Encoding: base64` on every request and base64-decodes the string results it gets
back. The server ignores the header and returns plain strings, so a `GET` of a stored value
fails in the SDK with `binascii.Error: Incorrect padding`. The JS SDK (`@upstash/redis`
1.41.1) works either way.

Upstash's REST API docs describe the header: "all strings in the response will be base64
encoded, except for the "OK" response". Serverless Redis HTTP (the stand-in Upstash's
docs point to) also encodes strings inside array results, and leaves numbers, null and
error messages as they are, for single commands and for each reply of `/pipeline` and
`/multi-exec`.

To reproduce: start the server with Redis, set `UPSTASH_REDIS_REST_URL` and
`UPSTASH_REDIS_REST_TOKEN`, then in Python:

```python
from upstash_redis import Redis

r = Redis.from_env()
r.set("k", "v")
r.get("k")  # binascii.Error: Incorrect padding
```

We work around it with a small proxy that encodes the replies when the header is set
(about 20 lines). Happy to send it as a PR if that helps.
