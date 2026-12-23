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
