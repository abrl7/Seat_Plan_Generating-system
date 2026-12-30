# The public demo on Render and Neon

A free demo for a portfolio. A real installation uses Docker Compose instead, see
[deployment.md](deployment.md).

```
Browser -> static site at Render (never sleeps)
             /api -> web service at Render (API and worker, sleeps after 15 minutes)
                       -> PostgreSQL at Neon
```

- Visitors press **Try the demo** and share one faculty admin account.
- The data is made up. It resets at the first visit after 24 hours.
- No emails are sent. They become files that disappear with the next restart.
- After a pause, the first visitor waits a minute or two.

## 1. Create the database at Neon

1. In the [Neon console](https://console.neon.tech), create a **new project**, only for
   this demo. Choose the region **Singapore**, because Render's server is there too.
2. Press **Connect** and turn **Connection pooling** off. The host must not contain
   `-pooler`: the app uses locks that need a direct connection.
3. Keep this page open. The connection text has this form:

   ```
   postgresql://USER:PASSWORD@HOST/NAME?sslmode=require
   ```

Leave the database empty. The app creates the tables and the example data.

## 2. Create the services at Render

1. Push the latest commit to GitHub.
2. In the [Render dashboard](https://dashboard.render.com), choose **New > Blueprint**,
   and connect this repository. Render reads `render.yaml`.
3. Render asks for four values. Copy them from Neon:

   | Render | Part of Neon's text |
   |---|---|
   | `DB_HOST` | HOST, without `/` |
   | `DB_NAME` | NAME, without `?` and what follows |
   | `DB_USER` | USER |
   | `DB_PASSWORD` | PASSWORD |

4. Apply it and wait until both services are live. Stop if Render wants to charge money:
   both services must say **Free** or **Static**.

## 3. Check the address

Open `seat-plan-demo-api` and look at its address. If it is not exactly
`https://seat-plan-demo-api.onrender.com`, the name was taken. Put the real address into
`destination` in `render.yaml`, commit and push.

Then open the address of `seat-plan-demo`. That is the link for the portfolio.

## Changes

After each push to `main`, GitHub runs all tests. If they pass, Render builds both services
again. If one fails, the old version stays online.

## Troubleshooting

Open the service at Render and read **Logs**.

| Problem | Fix |
|---|---|
| `password authentication failed` | Copy the four values again, under **Environment** |
| `already has data and is not a demo` | `DB_HOST` or `DB_NAME` points to another database. Use an empty one |
| `certificate verify failed` or `does not match host name` | `DB_HOST` is wrong. Copy only the host |
| The page stays at "Starting the server" | Open the API's address with `/api/health` at the end. If that works, the address in `render.yaml` is wrong |
| Render doesn't build after a push | Look at **Actions** on GitHub. Render waits for the tests, and doesn't build if one failed or none ran |
| Neon says a limit is reached | The free plan starts again next month |
