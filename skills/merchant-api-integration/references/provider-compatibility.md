# Provider compatibility probe

Use a sanitized probe from the production host before changing adapter code.

## Probe matrix

For each candidate authentication host/path, record:

- HTTP status
- JSON `success` flag
- bounded response keys
- provider error code/message with identifiers and tokens removed

Keep request headers and payload aligned with the current official portal build, but test route availability independently. A current `x-appversion` cannot repair a nonexistent route.

## Web transport triage

Run these checks in order:

1. `curl` API health through the public domain.
2. CORS `OPTIONS` request with the exact frontend origin and requested headers.
3. Protected route without a cookie; expect a JSON authentication response.
4. Browser-served HTML and asset headers/body; verify the production API URL is present and the asset hash changed after a deployment.
5. Provider probe from the VPS.
6. Only then inspect the application log around the request.

Never print cookies, authorization headers, OTPs, or provider token fields. Redact values before storing or reporting probe output.
