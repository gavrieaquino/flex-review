# flex-review

Reviews your group's League of Legends Ranked Flex games after you play them. It compares each game with pro games and
shows which moments and team habits to work on. It never gives advice during a game.

<img src="reports/sample/LOLTMNT02_413377_poster.png" alt="Sample poster: the moment to watch first in a Gen.G loss, with a map and the win chance before and after" width="380">

That is the poster for a pro game. The [full sample review](reports/sample/LOLTMNT02_413377.pdf) is a PDF.

You get:

- a review of each game (PDF) and a poster of the one moment to watch first
- a team summary (PDF) with a page for each player
- a ranked list of team habits across all your games
- a practice loop: pick one habit, play 20 games, get one verdict
- up to three goals each: every new game marks them hit or missed, next to how often the player used to hit them
- a Home screen for each player: what to work on, what they do well, and why they died in the last game, in their own words

## Setup

You need Windows, Microsoft Edge (it draws the PDFs and posters) and Python. This was built with Python 3.13.

1. Download the code and install what it needs, in PowerShell:

   ```
   git clone https://github.com/gavrieaquino/flex-review
   cd flex-review
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Sign in at https://developer.riotgames.com and copy your own development key. Save it as `riot_key.txt` in this folder.
   It lasts 24 hours. Register the project there for a personal key if you don't want to replace it every day.
3. The regions in `stack.example.json` are set for Southeast Asia. For the Americas or Europe, change both to `americas` or
   `europe`.
4. Find your regular teammates from your match history. This writes `stack.json`, which you can fix by hand:

   ```
   .venv\Scripts\python.exe -m flexreview.find_roster "Name#TAG"
   ```

5. Download your last 50 games:

   ```
   .venv\Scripts\python.exe -m flexreview.pull_stack 50
   ```

Your key, names, match data and reports stay on your computer. Git ignores them.

## Everyday use

After a session, double-click `after_games.bat`. It downloads new games, makes the review and poster for the latest one,
updates the team summary and opens the folder, `reports/private/`. Close League first, because Edge can stall while it runs.

To run one part, use `.venv\Scripts\python.exe -m flexreview.NAME` from this folder:

| Name | What it does |
|---|---|
| `pull_stack 20` | Downloads your newest games |
| `game_report` | Review and poster for the newest game. Add a match ID for another one |
| `team_summary` | PDF on the whole team (needs 20 games) |
| `team_page` | One page with every game, to open in a browser on a phone or PC |
| `live_draft` | Fills in the draft room during champion select. It runs on your own PC, only reads, and never picks for you |
| `stack_report` | Habits across all your games (needs 10 games) |
| `practice` | How the current practice habit is going |
| `practice start cs15` | Starts a practice loop (needs 40 games) |
| `goals` | How each player's own goal is going |
| `goals options NAME` | Up to three goals that fit a player |
| `goals start NAME GOAL` | Starts one, once they agree to have it shown |

A game counts when at least four of the roster played on the same team. Set `min_together` in `stack.json` to 5 to leave out
games with a sub.

`practice.json` holds this team's own starting numbers, not a general target. `practice start` replaces it with yours.

## With Docker (optional)

Everything above works without it. Docker gives you two things:

```
docker compose up -d              # every saved test result in MLflow, at http://localhost:5001
docker compose run --rm app       # the tests, in a clean Linux
docker compose down               # stop it, the results are kept
```

After a new test, `docker compose up -d` again adds its result. Your key, names and match data never go into the images.

## What's in the folder

| Path | What it holds |
|---|---|
| `flexreview/` | The code you run after games. Each file says what it does at the top |
| `flexreview/research/` | The research behind it: downloads, one-time tests and models. Run one with `-m flexreview.research.NAME` |
| `reports/results/` | Results from pro games and the one-time tests, which the reports read |
| `reports/sample/` | The sample review and poster |
| `docs/` | [Project history](docs/HISTORY.md), [what pro games say](docs/pro_findings.md), and the plans for [practice and champions](docs/plans/loop_and_champions.md), the [decision coach](docs/plans/decision_coach.md) and the [draft review](docs/plans/draft.md) |
| `tests/` | Run with `.venv\Scripts\python.exe -m pytest` |

The decision coach (`research/coach`, `research/prices`) puts a win-chance price on some plays. It passed its final test, but no report
uses it yet. It learned from games that `research/collect_ranked` downloads, which is set to the Singapore server.

The draft room on the team page (`research/draft_room`) gives a draft win chance from both teams' champions, with several options
for the next pick or ban. It is for planning between games. Your own champion mastery counts in it, after passing its test
(`research/draft`, `research/collect_draft`).

The Ask page answers typed questions about your games, such as "how do we do against Darius?" (`flexreview/ask.js`). It counts from the
page's own data, without AI, and says so when it can't answer.

## Where the data comes from

- **Your games:** the Riot Games API, with your own key.
- **Pro results:** [Oracle's Elixir](https://oracleselixir.com).
- **Pro timelines:** [Leaguepedia](https://lol.fandom.com). The LPL publishes none, so it is left out.
- **Champion art and the map:** Riot's Data Dragon.

The pro results are already in `reports/results/`, so you can review your own games without the pro data. To rebuild them, put the
2023 to 2026 Oracle's Elixir CSV files in `../lol-autoresearch/data/raw`, a folder next to this one. They are not included here.
`pro_levers`, `pro_benchmarks`, `check_timelines` and `game_report --pro` need them. All but `game_report` are in `research`. The last three, and `pro_map`, also need
the timelines that `fetch_pro` downloads.

## Limits

- Pro habits go with winning. That doesn't prove copying them wins Gold games. See [what pro games say](docs/pro_findings.md).
- Player positions come once a minute, so map timings are good to about a minute.

## License

The code is under the [MIT License](LICENSE). Champion art and the map in the samples belong to Riot Games, and the match data belongs
to its sources, so the license doesn't cover those. The fonts Anton and Roboto Condensed are under
the SIL Open Font License, in `flexreview/fonts`.

flex-review isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved
in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered
trademarks of Riot Games, Inc.
