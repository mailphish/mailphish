# Internal deployment

This guide assumes Docker Compose and an existing HTTPS reverse proxy on the same server. The demo uses a shared exercise link without participant identifiers.

1. Choose a hostname such as `mailphish.example.com` and create an internal DNS `A` or `AAAA` record pointing to the reverse proxy. Participants need a network or VPN connection that can resolve the name and reach the proxy.
2. Configure the proxy to serve that hostname over HTTPS with a certificate trusted by participant devices. Forward requests for the hostname to `http://127.0.0.1:8080`. The Compose configuration binds both web ports to loopback. Keep Mailpit available only on the Docker host.
3. Copy [`.env.example`](../.env.example) to `.env` in the repository root and set `BASE_URL` to the HTTPS origin. If you change `MAILPHISH_PORT`, use the same port in the proxy upstream.

   ```dotenv
   BASE_URL=https://mailphish.example.com
   ```

4. Apply the configuration from the repository root.

   ```sh
   docker compose up -d --build
   ```

5. From a participant device on the company network or VPN, open the configured address. Follow the **Demo exercise link** on the home page. It should use the configured hostname, open without a certificate warning, and show the demo exercise page.

`BASE_URL` controls the origin used for generated links. It requires an `http://` or `https://` origin with an optional port. Configure DNS and the reverse proxy separately. For local Compose use, the app defaults to the published localhost port. For native development, it defaults to `http://127.0.0.1:8000` and reads overrides from the process environment.
