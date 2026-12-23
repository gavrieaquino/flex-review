# Plan: a page for the whole team

Written 2026-12-24. Asked for by the owner: a version the other players can use, later perhaps a shared website. The design stays very basic until the owner
gives direction.

**What it is.** One HTML file with every game in it. It opens in any browser on a phone or PC, with nothing to install. The owner's laptop makes it after each
session. The same file can later sit on a private website without changes. It stays for this team only; it is not a general app.

**How it works** (after the owner's reference, a UX Movement clip on side panels)
- One page: the practice goal, the players and all games as cards. Clicking a card never leaves the page.
- Details open in a panel at the side. The page behind is not dimmed or blocked, and the open card is outlined.
- The panel's top bar stays put, with previous, next and close. The rest scrolls on its own, and tabs split it by category.
- On a phone the panel fills the screen.

**Private.** It holds the players' names, so it lives in `reports/private/` and never goes on GitHub. Subs are shown as "Sub" and opponents by champion only.

## Files

| File | Job |
|---|---|
| `flexreview/team_page.py` | Works out the data and writes `reports/private/flex_review.html` |
| `flexreview/team_page.html` | The page: layout, style and script, with `/*DATA*/null` where the data goes |

## The data the page reads

```
{ made: "24 December 2026, 03:20",
  record: {games, wins, losses, last: [won, played]},
  practice: null | {name, sentence, start, target, level, played, of, verdict, tip},
  map: "data:image...",                       // the map picture
  faces: {ChampionName: "data:image..."},     // each portrait once
  players: [{name, role, games, champ, stats: [{label, you, pro, shade, far}], work: [{text, tip}]}],
  games: [{                                   // newest first
    id, win, when: "24 December 2026", minutes, headline: "Lost from 91%",
    score: [[label, us, them]], team: [{name, role, champ, mine}], against: [champ x5],   // mine: false for a sub
    chance: [win chance at each minute, 0 to 100],
    swings: [{at: "38:38", good, title, story, pro, before, after, from, to,             // from/to: minutes, for the chart
              map: {people: [{champ, us, x, y}], deaths: [{us, x, y}]}}],                 // x, y: 0 to 100 from the top left
    first: index of the swing to watch first | null,
    players: [{name, role, champ, kda: [k, d, a], gold15 | null, good: [text], work: [{title, text, tip}],
               stats: [{label, you, pro, usual, shade, far, at, usual_at}]}],
    habits: [{label, us, them, typical, shade}], firsts: [{label, us: true|false, pro}], swap: "sentence" }] }
```

`shade`: 1 good, 0 neutral, -1 needs work. `far`: -2 to 2, how far from the average pro (0 is about equal). `at`: 0 to 100 on a line where 50 is the average pro.
