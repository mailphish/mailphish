# Internal deployment

This guide assumes Docker Compose and an existing HTTPS reverse proxy on the same server. The admin UI and management API require login; configure the single administrator as described in the README. Campaign links use opaque per-recipient tokens; those links and educational pages are available without admin login. The educational page URL carries only the scenario path.

1. Choose a hostname such as `mailphish.example.com` and create an internal DNS `A` or `AAAA` record pointing to the reverse proxy. Participants need a network or VPN connection that can resolve the name and reach the proxy.
2. Configure the proxy to serve that hostname over HTTPS with a certificate trusted by participant devices. Forward requests for the hostname to `http://127.0.0.1:8080`. The Compose configuration binds both web ports to loopback. Keep Mailpit available only on the Docker host.
3. Copy [`.env.example`](../.env.example) to `.env` in the repository root and set `ADMIN_EMAIL`, a unique `ADMIN_PASSWORD` (at least 12 characters), and `BASE_URL` to the HTTPS origin. The app uses that origin for cookie security and origin checks. If you change `MAILPHISH_PORT`, use the same port in the proxy upstream.

   ```dotenv
   BASE_URL=https://mailphish.example.com
   ```

4. Apply the configuration from the repository root.

   ```sh
   docker compose up -d --build
   ```

5. Open the configured address and create a campaign with fictional recipients. Send it, then open a captured message in Mailpit on the Docker host. Its tracking link must use the configured HTTPS hostname, open without a certificate warning, and show the selected scenario's warning signs. Check the click count in the campaign detail. **Stránka po kliknutí** previews the educational page without recording a click.

`BASE_URL` controls the origin used for generated links. It requires an `http://` or `https://` origin with an optional port. Configure DNS and the reverse proxy separately. For local Compose use, the app defaults to the published localhost port. For native development, it defaults to `http://127.0.0.1:8000` and reads overrides from the process environment.
