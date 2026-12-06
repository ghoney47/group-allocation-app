# mixer.ai — frontend designs

Screen mockups for the mixer.ai frontend, made in Claude Design. Style: "Arcade Night" (dark purple `#140A2E`, yellow `#FFE14D`, pink `#FF3D8B`, blue `#29C5FF`, green `#7CF07A`, orange `#FF6B1A`; fonts Bungee + Chakra Petch). Every screen has a 390×844 phone version (`Name.dc.html`) and a 1280×800 laptop version (`NameDesk.dc.html`).

All names and numbers in these files are sample data. The working site built from them is in `frontend/`.

## Flow

**Social chair (admin)**

| File | Screen |
|---|---|
| `Home.dc.html` | Landing: "Let's get mixing", Host a mixer / Join with a code |
| `CaptainCreate.dc.html` | Create mixer: event name, 1-to-1 or Groups, paste two roster links (or add names), group size |
| `CaptainShare.dc.html` | Mixer code + link + ready-made group-chat message |
| `CaptainDashboard.dc.html` | Who has ranked: live counter, per-team progress, copy reminder, "Make groups now" |
| `CaptainResults.dc.html` | The groups: all pairs/groups, stats, copy for chat, "Reveal to everyone" |

**Friends (participants)**

| File | Screen |
|---|---|
| `Join.dc.html` | Enter mixer code |
| `PlayerWho.dc.html` | Tap your name (no sign-up; claimed names are locked) |
| `PlayerRank.dc.html` | Spend 100 coins on people from the other team; must spend all 100 |
| `PlayerDone.dc.html` | Locked in: where your coins went, waiting for reveal |
| `PlayerReveal.dc.html` | Tap to reveal your group, mutual-pick banner, see all groups |

## Decisions so far

- Coin budget is fixed at 100 per person. The social chair never sets it.
- 1-to-1 mode uses two team lists (deferred acceptance). Groups mode merges everyone (TTC + budgeted Borda).
- People who never rank get random preferences.
- The main button says "groups" in both modes.

## Format

`.dc.html` files are Claude Design component files: markup with `{{holes}}`, `<sc-if>` / `<sc-for>`, and a small `Component` class at the bottom with the screen's state and logic. They don't run on their own. Use them as the reference for building the real frontend.
