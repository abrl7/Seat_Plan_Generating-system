# Running the app with Docker

Docker runs each part of the app in a **container**: a package with a program and
everything it needs. The same setup works on a Mac and on a Linux server.

| Container | What it does |
|---|---|
| `web` | Caddy. Serves the website and passes `/api` on to the API. The only one with open ports |
| `api` | FastAPI |
| `worker` | Sends emails and runs the timer |
| `db` | PostgreSQL. Its data is in the volume `db-data`, outside the container |
| `migrate` | Updates the tables at each start, then stops |
| `backup` | Saves the database once a day in `backups/`, and keeps the newest 14 |

`compose.yaml` describes all of them. **Every command here runs from the project
folder.** While you write code, the way in the [README](../README.md#running-the-app) is
more practical, because changes show at once. The two ways use separate databases.

## First start

1. Open Docker Desktop, or install Docker Engine on a Linux server.
2. Create the settings, and write a password after `DB_PASSWORD=` in `.env`:

   ```bash
   cp .env.example .env
   openssl rand -hex 24
   ```

3. Build and start everything. The first time takes a few minutes:

   ```bash
   docker compose up -d --build --wait
   ```

4. Create your admin account:

   ```bash
   docker compose exec api python -m app.create_admin
   ```

5. Open http://localhost:8080.

For a demo, add made-up students and rooms:

```bash
docker compose exec api python -m app.manage_test_data create
```

## Everyday commands

| I want to | Command |
|---|---|
| See what is running | `docker compose ps -a` |
| Read the logs | `docker compose logs --tail 50 api` (or `worker`, `web`, `db`) |
| Use changed code or settings | `docker compose up -d --build --wait` |
| Stop everything | `docker compose down` |
| Save a backup now | `docker compose exec backup sh /backup.sh once` |

`docker compose down` keeps the data. **`docker compose down -v` deletes the database.**

## Restore a backup

This replaces everything in the database with the backup. Save the current state first.

```bash
docker compose exec backup sh /backup.sh once
ls backups
docker compose exec backup sh /backup.sh restore seatplan-2026-12-30-142144.dump
```

A backup on the same server doesn't help if that server is lost. Copy the files to
another place regularly. They contain personal data, so keep them private.

## Update a server

```bash
docker compose exec backup sh /backup.sh once
git pull
docker compose up -d --build --wait
```

If the new version has a problem, check out the older commit and run the last command
again. If the update also changed the tables, restore the backup too.

## On a real server

- `SITE_ADDRESS` is the domain, without `http://`. It must already point to the server.
  Caddy then gets an HTTPS certificate by itself, and needs ports 80 and 443 open.
- Remove `HTTP_PORT`, `HTTPS_PORT` and `COOKIE_SECURE` from `.env`. Their defaults are
  the right ones.
- A public demo has made-up students only, and no `EMAIL_HOST`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Cannot connect to the Docker daemon` | Open Docker Desktop and wait until it runs |
| `Copy .env.example to .env and fill it in` | `.env` is missing or a value in it is empty |
| `port is already allocated` | Choose another `HTTP_PORT` in `.env` |
| `password authentication failed` | The database keeps the password of its first start. Put that one back in `.env` |
| `migrate` failed | Read `docker compose logs migrate` |
| The login page comes straight back | On `http://localhost`, `COOKIE_SECURE` must be `false` |
