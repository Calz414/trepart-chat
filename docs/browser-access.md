# Browser access to a local Trepart server

## Failure and cause

The original server had no application authentication and returned `Access-Control-Allow-Origin: *`, including on conversation reads and streamed replies. Its preflight handler accepted all origins and headers. A foreign web page that could reach the server from the user's browser could therefore read history or invoke state-changing/model routes. Binding to loopback limits network reachability, but does not establish which web page initiated a browser request.

Removing CORS response headers alone is insufficient: some cross-origin requests, such as simple form POSTs, can cause side effects even when the browser prevents their responses from being read. Comparing Origin only to the incoming Host is also insufficient: an attacker-controlled hostname can resolve to loopback (DNS rebinding).

## Fix and invariants

`TrepartRequestHandler.parse_request()` enforces the boundary immediately after HTTP header parsing, before route dispatch, body reads, session creation or model calls:

- Host must exactly match a configured authority. Defaults are `127.0.0.1`, `localhost` and `[::1]` at the actual server port.
- If Origin is present, exactly one value must match an allowed origin **and** the request's Host. Foreign origins, opaque `null` origins, duplicate headers and lookalike suffixes fail closed.
- `Sec-Fetch-Site: cross-site` and `same-site` are rejected even without Origin. Trepart's web UI is same-origin; sibling sites are not trusted.
- Rejected requests return 403 and close the connection so an unread body cannot become another request.
- All wildcard CORS headers were removed, including SSE responses. The bundled web UI needs no CORS because it uses relative same-origin URLs.

Native clients (Android, command-line tools and OpenAI-compatible clients) normally send no Origin/Fetch Metadata headers and remain usable with an allowed Host. Unknown Host values are still rejected. Tests exercise actual HTTP reads, POST mutations and OPTIONS requests, including confirming that blocked requests do not create a history file.

## Private HTTPS proxy setup

For a private reverse proxy, explicitly configure the external origin, with no trailing slash or path:

```bash
TREPART_PUBLIC_ORIGIN=https://trepart.example.ts.net \
TREPART_HOST=127.0.0.1 TREPART_DEMO=1 python3 -B server.py
```

Replace the example with the exact private HTTPS origin. The proxy must preserve that Host value, restrict access to your intended users/devices, and must not rewrite browser Origin headers. Forwarded headers are deliberately not trusted. A malformed configuration does not grant access. Local loopback clients continue to work alongside the configured proxy origin.

This is browser-origin/Host protection, **not user authentication**. Native programs can construct these headers, and arbitrary clients able to reach the listener are not identified by this policy. Keep the listener on loopback and use an authenticated private proxy for remote access. Do not expose the listener or an unauthenticated proxy to the public internet. No bearer-token login, per-user permissions or rate limiting is introduced here.

## Regression checks

Run `python3 -B -m unittest test_browser_access -v`, then the full `python3 -B -m unittest discover -v`. Before the fix, foreign-origin reads and mutations were accepted, and CORS wildcard headers were present. After the fix, foreign-origin requests, cross-site metadata, rebinding Host values and invalid proxy origins are denied; same-origin and native requests still succeed. These tests require local sockets but make no provider calls.

Future changes must not reintroduce wildcard CORS or move checks into only selected routes. Any new routes automatically pass through `parse_request`. Any future cross-origin frontend requires an explicit access design rather than broadening the allowlist to `*`.
