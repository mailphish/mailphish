# MailPhish

Open-source, self-hosted phishing awareness training for teams. MailPhish is designed to help small organizations understand how participants respond to links in simulated emails and teach them to recognize warning signs.

## Project status

MailPhish is in early development. The starter serves a web page with a shareable demo exercise link. The API supports scenario listing, template rendering, educational debrief content, and in-memory click analytics. Campaign management and email sending from the app are planned.

## Planned prototype

1. An administrator creates a training exercise and selects a fictional email scenario.
2. Participants view the sample messages in a local test inbox using fictional accounts.
3. An educational page explains the warning signs and how to report a suspicious email.
4. The administrator can revisit past exercises and see aggregate counts for test messages, exercise link opens, and completed activities.

The prototype is scoped to a controlled training environment. AI can help draft educational explanations, which the team reviews before adding them to the scenario library.

## Repository layout

| Directory | Planned contents |
| --- | --- |
| [`backend/app/`](backend/app/) | Python and FastAPI application for exercises, scenarios, and aggregate results |
| [`frontend/src/`](frontend/src/) | Administrative views and participant learning pages. The frontend framework is open for discussion. |
| [`templates/emails/`](templates/emails/) | HTML bodies for fictional training examples |

## Run with Docker Compose

With Docker and Compose installed, run this from the repository root.

```sh
docker compose up -d --build
```

- [MailPhish](http://127.0.0.1:8080/) serves the frontend and API.
- [Mailpit](http://127.0.0.1:8025/) provides a local test inbox. Its SMTP service is reachable inside Compose at `mailpit:1025`. The current starter serves the UI and health endpoint. Sending messages from the app is planned.

Explore the scenario endpoints in [Swagger UI](http://127.0.0.1:8080/docs). Click events are stored in memory and are cleared on restart. The current `click_through_rate` field is a placeholder containing the click count.

Both web ports are bound to localhost. Set `MAILPHISH_PORT` or `MAILPIT_PORT` in a local `.env` file if a port is already in use. Run `docker compose down` to stop the stack. Mailpit's inbox is temporary in this setup.

For an internal hostname, see the [internal deployment guide](docs/deployment.md) for DNS, HTTPS, and `BASE_URL` setup.

## Develop with Python

Use Python 3.11 or newer. Follow the [development guide](docs/development.md) to create a virtual environment and install dependencies with `pip`. Then run this from the repository root with the environment active.

```sh
fastapi dev
```

Open [MailPhish](http://127.0.0.1:8000/) or [Swagger UI](http://127.0.0.1:8000/docs).

## Contributing

Ideas, documentation improvements, and feedback on the prototype are welcome. Open an [issue](https://github.com/mailphish/mailphish/issues) to discuss a change, or submit a pull request for small, focused improvements. Use fictional data in examples and screenshots.

## License

MailPhish is released under the [MIT License](LICENSE).
