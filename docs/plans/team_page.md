# Plan: a page for the whole team

Written 2026-12-24. Asked for by the owner: a version the other players can use, later perhaps a shared website. The design was plain at first and got its look on
2026-12-24.

**What it is.** One HTML file with every game in it. It opens in any browser on a phone or PC, with nothing to install. The owner's laptop makes it after each
session. The same file can later sit on a private website without changes. It stays for this team only; it is not a general app.

**How it works** (after the owner's reference, a UX Movement clip on side panels)
- One file with three pages, since 2026-12-25: Overview (newest game, record, practice goal, players), Games (the whole history) and Draft room. Each has its own link:
  `#overview`, `#games` and `#draft`. Clicking a card never leaves the page you are on.
- Details open in a panel at the side. The page behind is not dimmed or blocked, and the open card is outlined.
- The panel's top bar stays put, with previous, next and close. The rest scrolls on its own, and tabs split it by category.
- On a phone the panel fills the screen.

**The look** (owner's direction: the Worlds theme in black and white, champions in colour, blue and red where they matter)
- Reference: the game posters, after the Worlds 2025 broadcast. Kept: black, tall condensed capitals over champion art, a strict grid.
- The one thing to remember: a win is white and a loss is black, in the game wall and at the top of each panel.
- Colour only means something: blue is a gain, good or us, red is a drop, needs work or them. A word or a shape always says it too.
- What moves: the highlight slides between tabs, filters and players, and you can drag along the season strip and the win chance chart.
  Nothing moves for people who turn animations off.
- Fonts come with the device (Impact on Windows, heavy condensed ones on phones), so nothing is downloaded. Colours and sizes are at the top of `team_page.html`.

**Private.** It holds the players' names, so it lives in `reports/private/` and never goes on GitHub. Subs are shown as "Sub" and opponents by champion only.

## Files

| File | Job |
|---|---|
| `flexreview/team_page.py` | Works out the data and writes `reports/private/flex_review.html` |
| `flexreview/team_page.html` | The page: layout, style and script, with `/*DATA*/null` where the data goes |
| `flexreview/ask.js` | Works out the answers on the Ask page, put in at `/*ASK*/` (`docs/plans/ask.md`) |

## Champions and draft

Added 2026-12-24. For review after a game, never during champion select.
- **Champions**, in each player's panel: every champion they had with the team, by role, as wins and losses. Never a percentage, because the counts are too small.
- **Draft**, a tab in each game's panel: both teams by role, earlier games on the champion with the team, and mastery points where the game saved them.
- **Only what passed its test is shown.** The optional files are `reports/results/draft_checks.json` with `data/draft/facts.json` (right and wrong), and
  `data/draft/matchups.json` (matchups, and the "Overall" and "Bad matchups cost" columns). A missing file or a failed test shows no number, and `draft_note` says which it is.
- A check is left out of a game when the ranked games don't cover all five of our champions.

## Draft room

Added 2026-12-25, rules in `docs/plans/draft.md`. A page of its own: type in both teams' picks and bans, see our win chance, and get up to eight options for our next pick or
ban. Each game's Draft tab shows that draft's win chance and can open it in the draft room. `room` is null unless the percentage passed, and then that page is gone.
The page does the same sums as `draft_room.chance`.

## The data the page reads

```
{ made: "24 December 2026, 03:20",
  record: {games, wins, losses, last: [won, played]},
  practice: null | {name, sentence, start, target, level, played, of, verdict, tip},
  map: "data:image...",                       // the map picture
  faces: {ChampionName: "data:image..."},     // each portrait once
  art: {ChampionName: "data:image..."},       // tall art for each player's most played champion
  hero: null | "data:image...",               // wide art: our player with the most kills in the newest game
  // each player also has goals: [{title, tip, stat, role, of, done: [{id, hit, text}], before: [hits, games], waiting, verdict}], oldest first
  players: [{name, role, games, champ, stats: [{label, you, pro, shade, far}], work: [{text, tip}],
             champions: [{champ, role, games, wins, losses, mastery | null,               // most games first
                          overall: null | {points, low, high, games}, cost | null}]}],    // null unless the test passed
  mastery: null | "24 December 2026",         // the day the players' mastery points were saved
  draft_note: "sentence",                     // what is still being tested, or was tested and left out
  room: null | {champs: [{id, name, power, games, seats, picked, dealt, tank}], side, usual, mix, checks, games, until, known,
                roster: [{name, seat, pool: {id: mastery}}]},                              // champions with enough mastery only
  games: [{                                   // newest first
    id, win, when: "24 December 2026", minutes, headline: "Lost from 91%",
    score: [[label, us, them]], team: [{name, role, champ, mine}], against: [champ x5],   // mine: false for a sub
    chance: [win chance at each minute, 0 to 100],
    swings: [{at: "38:38", good, title, story, pro, before, after, from, to,             // from/to: minutes, for the chart
              map: {people: [{champ, us, x, y}], deaths: [{us, x, y}]}}],                 // x, y: 0 to 100 from the top left
    first: index of the swing to watch first | null,
    players: [{name, role, champ, kda: [k, d, a], gold15 | null, good: [text], work: [{title, text, tip}],
               stats: [{label, you, pro, usual, shade, far, at, usual_at}]}],
    habits: [{label, us, them, typical, shade}], firsts: [{label, us: true|false, pro}], swap: "sentence",
    draft: {blue: true|false, ours: [{earlier | null, mastery | null} x5],                                  // same order as team; earlier is null for a sub
            checks: [{label, good, text}],                                                // only checks that passed their test
            matchups: null | [null | {points, low, high, games} x5]} }] }                 // null inside: not enough games
```

`shade`: 1 good, 0 neutral, -1 needs work. `far`: -2 to 2, how far from the average pro (0 is about equal). `at`: 0 to 100 on a line where 50 is the average pro.

## Added on 25 December 2026

- `patterns.throws`, `patterns.deaths`: from `flexreview/throws.py` and `flexreview/deaths.py`, next to pros in `reports/results/pro_habits.json`.
- Each game has `replay` (`flexreview/replay.py`): places each minute, kills and what was taken, our five first. Each swing has `start`, in seconds.
- Each player has `well`: up to three `{title, note, you, them, closest}`, and `form`: null or `{better, worse}` with `{label, now, before}` (`flexreview/strengths.py`, 27 December).
  Each game has `code`, a name that never changes, and each player in a game has `why`: up to three `{t, at, before, after, place, text, half, hit, mates}`, and `died`, the same facts counted over all their deaths: `{n, theirs, crowd}` (`flexreview/own_deaths.py`).
  `splash` holds wide art for each player's most played champion.
- Each player has `twin` (`flexreview/twins.py`), or nothing without `data/pro_styles.json`.

**Layout rules, from the redesign the same night.** They replace the older ones above where they differ.

- One loud thing per page. The display font is only for a result, a streak or a key number. Headings are plain sentences that say the finding.
- Things that belong together share a grey tile. Lines are for rows inside a list.
- A share is a bar with a white line where pros are, not a table.
- Under 1,100 pixels a game or player covers the page. Above that it opens at the side.
- A game has one map, the replay, and pressing a big moment plays it there.

**Draft room, 26 December 2026.** The owner asked to fill it in from a screenshot, so it can now be used in champion select as well as after a game. It still shows several choices and never one answer,
and it reads champions only, never names, because Riot hides some of those. The picture is read inside the page and is not sent or saved.

**One look, 26 December 2026.** The owner said the Habits page didn't feel cohesive. It used rounded grey boxes while Home and Games used the poster look, so these replace the older layout rules where they differ.

- Square corners, a black ground and thin shared lines. No grey tiles.
- Things to open are cards, and they open at the side: games, players and habits alike.
- A red "!" and red numbers mean one thing: this needs attention. They are for a habit clearly worse than pros, a big thrown lead, a tilt warning, and a problem in our draft. A gap that could be luck doesn't get one.
