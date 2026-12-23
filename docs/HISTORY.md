# History

## 2026-12-23 · Entry 1: Set up, separate from lol-autoresearch

- **Owner's request:** a reviewer for the flex stack, in its own repo, tied to what pro games say about winning. Then: study
  how pros use the map, such as when bot and mid swap lanes.
- **Own folder:** `C:\Users\Gavrie\flex-review`. `projects/` has a CLAUDE.md about another project that would apply here too.
- **No pro VODs.** Leaguepedia publishes pro match timelines in the format Riot's API uses for ranked games: every
  player's position and gold each minute, plus every kill, tower and monster. That covers map questions at one-minute
  detail, and the same code runs on the stack's games. Video would only add what happens inside a minute.
- **Habits fixed in advance** (`stack_report.py`), before any stack game was seen: gold at 15 by role, deaths before 15, Void
  Grubs, first dragon, Herald, tower, mid tower, three towers and Baron.
- **Cross-check:** `check_timelines.py` compares the timeline measurements with Oracle's Elixir on the same games. It caught
  a bug: Riot logs leftover grubs that despawn as kills by "team 300", and they were being credited to red. After the fix
  every measure agrees on 99% or more of 624 games (gold within 100).
- **Open:** the owner confirms the brief in CLAUDE.md and adds the key and Riot IDs.

## 2026-12-23 · Entry 2: Map study finished; one-page game report

- **Brief confirmed by the owner.** They also asked for a report on each game saying what went right and wrong, with pro games as
  the benchmark, as a PDF or something as easy to read. A shared website is a later idea, not planned yet.
- **Map study:** 1,768 games. Results in `reports/pro_findings.md`. The owner's guess about the mid and bot swap holds (96% of
  teams), but swapping sooner than the other team doesn't go with winning, so the report shows it without scoring it.
- **Right and wrong are defined, not judged by taste** (`game_report.py`). A moment is a run of minutes in which the win chance kept
  moving one way. A measure is right if it is at least as good as the typical pro winner's, wrong if as bad as the typical pro
  loser's, and otherwise in between.
- **Fixed on the way:** the first win-chance model ignored side and was about 10 points off, because blue won 57% of the
  games. It now learns side separately, and the report leaves it out.
- **Sample:** a Gen.G loss to Hanwha Life (27 May 2026), checked against the game's event log.
- **Still open:** no stack game has been read yet (key and Riot IDs needed). Gold games swing more than pro games, so the win chance
  will be too sure of itself for them. Measure by how much once enough stack games are in.
