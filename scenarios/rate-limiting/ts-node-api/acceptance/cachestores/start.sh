# Sourced by a verifier's test.sh (as root, no network): a local Redis and Memcached, and
# a stand-in for Upstash Redis's REST API on top of that Redis, so code that keeps its
# cache in any of them can pass. Exports the names apps usually read.
# Needs the Debian redis-server and memcached packages, node, and this folder's npm
# packages installed in /opt/cachestores (see the verifier Dockerfiles).
CACHESTORES_DIR="$(dirname "${BASH_SOURCE[0]}")"
redis-server --daemonize yes --save '' --appendonly no --bind 127.0.0.1 --port 6379 \
  --logfile /logs/verifier/redis.log
memcached -d -u nobody -l 127.0.0.1 -p 11211
# Upstash REST stand-in (@humanwhocodes/upstash-redis-server) behind the compat shim,
# which adds the base64 reply encoding the official SDKs ask for (upstash-compat.mjs).
UPSTASH_TEST_TOKEN=stackpicks-upstash-test-token
(cd /opt/cachestores && URS_TOKEN=$UPSTASH_TEST_TOKEN PORT=18079 REDIS_URL=redis://127.0.0.1:6379 \
  exec node node_modules/.bin/upstash-redis-server >/logs/verifier/upstash.log 2>&1) &
node "$CACHESTORES_DIR/upstash-compat.mjs" 18080 http://127.0.0.1:18079 >>/logs/verifier/upstash.log 2>&1 &
export REDIS_URL=redis://127.0.0.1:6379 REDIS_URI=redis://127.0.0.1:6379 \
  REDIS_HOST=127.0.0.1 REDIS_PORT=6379 REDISHOST=127.0.0.1 REDISPORT=6379 \
  VALKEY_URL=redis://127.0.0.1:6379 CACHE_REDIS_URL=redis://127.0.0.1:6379 \
  KV_URL=redis://127.0.0.1:6379 \
  MEMCACHED_URL=127.0.0.1:11211 MEMCACHE_SERVERS=127.0.0.1:11211 \
  MEMCACHED_SERVERS=127.0.0.1:11211 MEMCACHED_HOST=127.0.0.1 MEMCACHED_PORT=11211 \
  UPSTASH_REDIS_REST_URL=http://127.0.0.1:18080 UPSTASH_REDIS_REST_TOKEN=$UPSTASH_TEST_TOKEN \
  KV_REST_API_URL=http://127.0.0.1:18080 KV_REST_API_TOKEN=$UPSTASH_TEST_TOKEN
for _ in $(seq 1 100); do
  redis-cli -h 127.0.0.1 ping 2>/dev/null | grep -q PONG \
    && (exec 3<>/dev/tcp/127.0.0.1/11211) 2>/dev/null \
    && (exec 3<>/dev/tcp/127.0.0.1/18079) 2>/dev/null \
    && (exec 3<>/dev/tcp/127.0.0.1/18080) 2>/dev/null && break
  sleep 0.1
done
