# mixer.ai frontend

React + Vite. Mobile-first; switches to the laptop layout at 1024px wide.

```bash
# once, from the repo root: Python env with Gavin's backend deps (networkx)
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# terminal 1: API server (stores mixers, imports rosters, runs backend/)
.venv/bin/python server/app.py   # http://127.0.0.1:8000

# terminal 2: website
cd frontend
npm install
npm run dev             # http://localhost:5173, also on your wifi address (proxies /api to the server)
npm run build           # production build in dist/
```

**Friends on their phones:** mixers live on the server, so anyone on the same wifi can open the share link. When you open the site on `localhost`, the Share screen swaps in your computer's wifi address automatically. (Some campus wifi blocks device-to-device traffic; a hotspot works.)

## Deploying

The `Dockerfile` at the repo root builds the website and runs one Python server that serves both the site and the API. Any host that builds Dockerfiles from GitHub works. It needs:

- `PORT` set by the host (the server reads it); `HOST=0.0.0.0` and `MIXER_DATA=/data` are already set in the image.
- A **persistent volume mounted at `/data`**, or every mixer is lost when the server restarts.

**Live at https://mixer-ai.onrender.com** (Render free plan, deploys the `frontend-designs` branch; click Manual Deploy in Render after pushing).

**Render notes:** `render.yaml` describes the service. On the free plan the server sleeps after ~15 idle minutes (the first visit after that takes about a minute) and saved mixers are wiped whenever it restarts, so open the site a few minutes before an event and run the whole mixer in one sitting.

Try production mode locally without Docker:

```bash
cd frontend && npm run build && cd ..
.venv/bin/python server/app.py      # serves the site at http://127.0.0.1:8000
```

The public server limits each IP to 20 new mixers an hour, 30 roster imports a minute, and 120 other changes a minute.

## Server API

`server/mixers.py` stores each mixer as a JSON file in `server/data/` (git-ignored). `server/matching.py` turns a mixer into Gavin's inputs and runs `backend/da.py` (1-to-1, team A proposes) or `backend/ttc.py` (groups). People who never ranked get random coins. See the top of `server/app.py` for the endpoints.

- The social chair's browser gets a secret host key when it creates the mixer; only it can make groups and reveal.
- Each browser has a random device id; a claimed name belongs to that device, and only it can lock in coins for that name.
- Friends only see their own coins. After the reveal they see the groups and how their groupmates ranked them, not everyone's rankings.

## Roster import

Paste a team's roster page into Create mixer and hit Import (or Enter). `server/roster.py` fetches the page and pulls names + headshots. It works with the two platforms most college athletics sites use:

- **SIDEARM Sports** (e.g. `sagehens.com`, `cmsathletics.org`): reads the schema.org data, falls back to the page markup.
- **WMT Digital** (e.g. `gostanford.com`): reads the embedded Nuxt data.

People without a photo get their initials. Duplicate names are dropped. Links to localhost/private networks are refused. Results are cached for 10 minutes. Test it from the command line: `python3 server/roster.py <roster url>`.

## Try it

- **Friend flow:** open `/m/KXR4` (or Home → Join with a code → `KXR4`), tap Alex Chen, spend 100 coins, lock in.
- **Social chair:** open `/m/KXR4/dashboard` in a second tab (or on another device) → Make groups now → Reveal to everyone. The friend's page jumps to the reveal by itself within a few seconds.
- **New mixer:** Home → Host a mixer.
- **Start the demo over:** visit `/?reset-demo` (resets it for everyone). Anyone can be social chair of KXR4.

## Routes

| Route | Screen | Who |
|---|---|---|
| `/` | Home | everyone |
| `/host` | Create mixer | social chair |
| `/m/:code/share` | Share link | social chair |
| `/m/:code/dashboard` | Who has ranked | social chair |
| `/m/:code/results` | The groups | social chair |
| `/join` | Enter a code | friends |
| `/m/:code` | Who are you? (the shared link) | friends |
| `/m/:code/rank` | Spend coins | friends |
| `/m/:code/done` | Locked in | friends |
| `/m/:code/reveal` | Your group | friends |

## How it's built

- `src/index.css`: the Arcade Night design system (colors, buttons, panels, the responsive `.split` layout).
- `src/components/ui.jsx`: shared pieces (Screen shell, Logo, Avatar, Meter, copy-to-clipboard hook).
- `src/lib/store.js`: **data layer.** Calls the server API; `useMixer()` polls every 2.5s while the tab is visible so screens update live.

## Not done yet

- Deploying it to a public URL (right now it runs on your laptop).
- A "your mixers" list for the social chair (the host key lives in one browser).
