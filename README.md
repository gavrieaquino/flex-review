# flex-review

Finds the team habits that cost a Ranked Flex five-stack the most games, using pro games as the yardstick.

```
pro results (Oracle's Elixir) ---> what goes with winning ---+
pro timelines (Leaguepedia) -----> how pros use the map -----+--> ranked list of your habits
your flex games (Riot API) ------> the same measurements ----+
```

Results from pro games: [reports/pro_findings.md](reports/pro_findings.md). Plan and decisions: [docs/HISTORY.md](docs/HISTORY.md).

## Your games

1. Sign in at https://developer.riotgames.com with your Riot account and copy the development key. It lasts 24 hours. To avoid the daily swap, register the project there for a personal key.
2. Save it as `riot_key.txt` in this folder. Don't paste it in a chat.
3. Run `find_roster.py "Name#TAG"` with your own Riot ID. It finds your regular teammates in your flex history and writes
   `stack.json`. Fix the list by hand if it picked someone wrong. The regions are set for Southeast Asia. Elsewhere, change
   both in `stack.example.json` to `americas` or `europe` first.
4. Run `pull_stack.py`, then `game_report.py` for your newest game (a landscape PDF with a page part for each player, and a poster for the group chat), `team_summary.py` for a PDF on the whole team, `practice.py` for how the current practice habit is going, or `stack_report.py` for
   habits across all of them. Both land in `reports/private/`.

Example: [a pro game reviewed](reports/sample/LOLTMNT02_413377.pdf).

After that, double-click `after_games.bat` when you finish a session (not while League is open: the browser that draws the
pictures stalls). It pulls your new games, makes the review and poster for the latest one and opens the folder.

Games count when at least four of the roster played on the same team. Set `min_together` in `stack.json` to 5 to leave out
games with a sub.

Git ignores the key, the names, the match data and the report.

## Limits

- Pro habits go with winning. That doesn't prove copying them wins Gold games.
- Player positions come once a minute, so map timings are good to about a minute.
- The LPL publishes no timelines, so the map study leaves it out.

Data: Oracle's Elixir, Leaguepedia and the Riot Games API. Not endorsed by Riot Games.
