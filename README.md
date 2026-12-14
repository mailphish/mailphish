# MailPhish

Open-source, self-hosted phishing awareness training for teams. MailPhish is designed to help small organizations understand how participants respond to links in simulated emails and teach them to recognize warning signs.

## Project status

MailPhish is a working local prototype: create campaigns, preview and select one of six simulation templates, enter recipients, send messages to Mailpit, and review persistent campaign results. The frontend uses plain HTML and JavaScript; the backend uses FastAPI, SQLModel, and PostgreSQL.

The admin UI and management API require login. A single administrator is configured through `ADMIN_EMAIL` and `ADMIN_PASSWORD`; participant tracking links and educational pages remain public. SMTP currently supports the local Mailpit inbox without authentication or TLS.

## Prototype flow

1. An administrator creates a training exercise and selects a fictional email scenario.
2. Participants view the sample messages in a local test inbox using fictional accounts.
3. Each message contains a unique recipient link. Following it records a click and opens the warning signs for that message's scenario, followed by general advice.
4. The administrator can revisit campaigns and see messages accepted by SMTP, unique recipients who clicked, and their percentage of sent messages. Campaigns and results survive application restarts. Completion of the educational page is not tracked.

The prototype is scoped to a controlled training environment. AI can help draft educational explanations, which the team reviews before adding them to the scenario library.

## Repository layout

| Directory | Contents |
| --- | --- |
| [`backend/app/`](backend/app/) | Python and FastAPI application for exercises, scenarios, and aggregate results |
| [`frontend/src/`](frontend/src/) | Administrative views and participant learning pages in plain HTML and JavaScript |
| [`templates/emails/`](templates/emails/) | HTML bodies for fictional training examples |

## Run with Docker Compose

With Docker and Compose installed and the Docker engine running:

1. Copy [`.env.example`](.env.example) to `.env` in the repository root.
2. Set `ADMIN_EMAIL` and a unique `ADMIN_PASSWORD` of at least 12 characters in `.env`. Never commit this file. There is no built-in default password; a fresh installation without a password has no usable admin account.
3. Run this from the repository root:

```sh
docker compose up -d --build
```

- [MailPhish](http://127.0.0.1:8080/) serves the frontend and API.
- [Mailpit](http://127.0.0.1:8025/) provides a local test inbox. Its SMTP service is reachable inside Compose at `mailpit:1025`; all simulation messages stay in that inbox.

Explore the API in [Swagger UI](http://127.0.0.1:8080/docs). Campaign data is stored in PostgreSQL in the `mailphish-db` volume. The older `/api/v1/analytics` and `/api/v1/track-click` endpoints are a separate in-memory demo and are not used by the campaign UI; their rate field is a placeholder.

Sign in on the home page using the configured email and password. Sessions last eight hours, use an HttpOnly, SameSite=Strict cookie, and can be revoked using **Odhlásit se**. Passwords are stored as salted scrypt hashes; the database stores only hashes of session tokens. Login is limited to ten attempts per minute per direct client IP in the running process. Use HTTPS for network access; cookies are automatically marked Secure when `BASE_URL` starts with `https://`. Open the app at the exact origin configured in `BASE_URL` (Compose defaults to `http://127.0.0.1:8080`).

To change the account email or password, edit `.env` and run `docker compose up -d --force-recreate app`. Startup synchronizes the configured account and revokes sessions when credentials change. There is no registration or password-reset email flow. Leaving `ADMIN_PASSWORD` empty on a later startup keeps the existing database account and password.

Both web ports are bound to localhost. Set `MAILPHISH_PORT` or `MAILPIT_PORT` in a local `.env` file if a port is already in use. Run `docker compose down` to stop the stack. Mailpit's inbox is temporary in this setup. Do not use `docker compose down -v` if you want to keep campaign data: it removes the database volume.

## Verify the complete demo

1. Open [MailPhish](http://127.0.0.1:8080/), sign in using the configured admin account, choose **Nová kampaň**, enter a name, and select the Microsoft account alert template. Check that the email preview loads.
2. Enter two fictional recipients, one per line: `Alice <alice@example.com>` and `Bob <bob@example.com>`. Choose **Vytvořit kampaň**.
3. In the campaign detail, choose **Odeslat e-maily (2)** and confirm. Expect two sent messages, zero clicks, and 0% click-through rate.
4. Open [Mailpit](http://127.0.0.1:8025/), select Alice's message, and follow its **Zkontrolovat aktivitu účtu** link. Expect the educational page to show the Microsoft scenario's subject and specific warning signs above the general advice.
5. Return to the campaign detail. Within ten seconds (or after a page refresh), expect one unique clicker and 50%. Opening the same message link again must keep those numbers unchanged. **Stránka po kliknutí** previews the scenario's educational page without recording a click.
6. Run `docker compose restart app db`, wait for `docker compose ps` to show both services healthy, and reload the campaign. The two sent messages, one clicker, and 50% must remain.

"Sent" means the SMTP server accepted a message, not proof of inbox delivery. Clicks on unsent recipients are ignored. Automated email link scanners can also follow links; the prototype does not distinguish them from people.

For an internal hostname, see the [internal deployment guide](docs/deployment.md) for DNS, HTTPS, and `BASE_URL` setup.

## Develop with Python

Use Python 3.11 or newer. Follow the [development guide](docs/development.md) to create a virtual environment and install dependencies with `pip`. Then run this from the repository root with the environment active.

```sh
fastapi dev
```

Open [MailPhish](http://127.0.0.1:8000/) or [Swagger UI](http://127.0.0.1:8000/docs).

The development guide includes database/SMTP setup and the isolated regression test command: `python -m unittest discover -s tests -v`.

## Contributing

Ideas, documentation improvements, and feedback on the prototype are welcome. Open an [issue](https://github.com/mailphish/mailphish/issues) to discuss a change, or submit a pull request for small, focused improvements. Use fictional data in examples and screenshots.

## License

MailPhish is released under the [MIT License](LICENSE).
