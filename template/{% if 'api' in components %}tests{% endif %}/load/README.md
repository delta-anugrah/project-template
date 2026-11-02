# Load tests

k6 scripts, one per critical endpoint. They run on demand, for example against staging before a big release; CI never runs them.

```bash
make load SCRIPT=health BASE_URL=https://staging.example.com
make load SCRIPT=orders BASE_URL=http://host.docker.internal:3000 RATE=1 DURATION=30s
```

- `make load` runs the pinned `grafana/k6` image with Docker, so k6 needs no install. It refuses to start unless `BASE_URL` is given on the command line: there is no default host, and an exported `BASE_URL` in your shell is ignored, so every run names its target on purpose.
- `SCRIPT` names a file in this folder without `.js`. `RATE` (iterations per second) and `DURATION` (default `1m`) override the script's defaults.
- A server on your own machine is `http://host.docker.internal:<port>` from inside the container, not `localhost`.
- Every script sets `thresholds` (error rate, 95th percentile latency, checks). k6 exits non-zero when one fails, so `make load` fails too.
- The api's rate limit counts per client IP (300 requests a minute, 600 for the health probes). The default rates stay under it; from one machine a higher `RATE` measures the limiter, not the api.

## Scripts

- `health.js`: `GET /health/ready`, which also pings the database.
- `orders.js`: creates an order with an `Idempotency-Key`, then reads it back. It sends dev session headers, which the api trusts only with `AUTH_DEV_SESSIONS=true` (local and test only), so it runs against `make dev` as is. It creates real orders rows on the target, so point it at a database whose data you can throw away. For staging, change `sessionHeaders()` to send your real auth, for example a token read from `__ENV`.
- `shared.js`: `baseUrl()` and the steady-rate scenario the scripts share; it is not a script to run.

Add a script per new critical endpoint: copy `health.js`, keep `thresholds`, and read the host only from `baseUrl()`.
