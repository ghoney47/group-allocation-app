# mixer.ai frontend

React + Vite. Mobile-first; switches to the laptop layout at 1024px wide.

```bash
# terminal 1: API server (Python 3, no packages needed)
python3 server/app.py   # http://127.0.0.1:8000

# terminal 2: website
cd frontend
npm install
npm run dev             # http://localhost:5173 (proxies /api to the server)
npm run build           # production build in dist/
```

## Roster import

Paste a team's roster page into Create mixer and hit Import (or Enter). `server/roster.py` fetches the page and pulls names + headshots. It works with the two platforms most college athletics sites use:

- **SIDEARM Sports** (e.g. `sagehens.com`, `cmsathletics.org`): reads the schema.org data, falls back to the page markup.
- **WMT Digital** (e.g. `gostanford.com`): reads the embedded Nuxt data.

People without a photo get their initials. Duplicate names are dropped. Links to localhost/private networks are refused. Results are cached for 10 minutes. Test it from the command line: `python3 server/roster.py <roster url>`.

## Try it

- **Friend flow:** open `/m/KXR4` (or Home → Join with a code → `KXR4`), tap Alex Chen, spend 100 coins, lock in.
- **Social chair:** open `/m/KXR4/dashboard` in a second tab → Make groups now → Reveal to everyone. The friend tab jumps to the reveal by itself.
- **New mixer:** Home → Host a mixer.
- **Start the demo over:** visit `/?reset-demo`.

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
- `src/lib/store.js`: **data layer.** Right now it saves to the browser's localStorage, so the app runs with no server, and tabs in the same browser stay in sync. Every function is async, so replacing the bodies with `fetch()` calls to the Python backend won't change any screen.
- `src/lib/match.js`: **placeholder matching** until `backend/mechs.py` is ready. 1-to-1 runs deferred acceptance on the coin bids; groups mode is random balanced groups. The output shape (`groups`, `unmatched`, `rankOf`, `stats`) is the contract for the backend to return.
- `src/lib/samples.js`: sample rosters for the KXR4 demo mixer.

## Not done yet

- Mixer storage on the server: mixers only exist in one browser for now.
- Gavin's TTC + budgeted Borda for groups mode.
- Social chair access control (anyone with the dashboard URL can see it).
