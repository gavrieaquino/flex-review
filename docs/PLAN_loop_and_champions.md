# Plan: practice loop, then champions and items

Written 2026-12-23. Part 1 is built and running since 2026-12-23. Part 2 is approved and collecting. Parked by the owner: automatic reports after each loss.

## 1. Practice loop

Pick one habit, freeze the number and the rule, play 20 games, get one verdict: improved, no clear change, or worse.

**What 20 games can show.** Change needed for an 80% chance of a clear verdict, against a 40-game baseline:

| Habit | Now | Change needed | Offer it? |
|---|---|---|---|
| CS at 15, average of the four farming roles | 102 | +6 | Yes, recommended |
| Early deaths per player | 2.4 | 0.7 fewer | Yes |
| Times caught alone per player | 0.9 | 0.35 fewer | Yes, but hard |
| CS a minute after 15 | 6.5 | +0.6 | No: moved by itself in 5 of 12 past windows |
| Vision score a minute | 1.1 | +0.12 | No: rose by itself in 11 of 12 past windows |
| Jungle gold against the opponent | -308 (all games) | about +800 | No: too noisy |
| First dragon, tower, Baron and so on | about half | about 38 points | No: too noisy |

**Why CS at 15.** It is the largest gap to the pros, and already was in the oldest 64 games alone. Being ahead of the lane
opponents on it goes with winning in our games (correlation 0.47 over 104 games). Our own CS without the opponent is weaker
(0.17, not clear). Neither shows that farming more causes wins.

**Rules, frozen in a committed file before game 1**
- Baseline: the 40 newest games. Test: the next 20 flex games with at least four of the roster, all counted, no early verdict.
- Each player is compared with their own usual in that role, so a different lineup doesn't look like a change.
- Improved if the 95% interval of the change is above zero, worse if below, otherwise no clear change.
- Wins are not judged: 20 games leave a win rate uncertain by about 22 points either way.

**Drifting back to average.** Picking the worst habit and testing it on the same games gave a false "improved" 6.8% of the
time in a simulation, against 2.8% with separate games. So the habit is picked on older games and the baseline is the newest
40. For this first loop that is only partly clean, because all 104 games had been looked at.

**Limit.** The rule called CS at 15 improved in 2 of 12 past windows with nobody practising it (the windows overlap). A pass
means the habit improved, not that practice caused it.

**Built:** `practice.py` (start, status, verdict), a progress line in the team summary, tests on made-up games. The habit list
in `stack_report.py` stays as it is. The team summary's focus changes to the chosen habit, recorded in HISTORY.

## 2. Champions and items from Gold, Platinum and Emerald

Approved by the owner on 2026-12-23. Collector built (`collect_ranked.py`); the tests below are not built yet.

**Source.** Riot's API: list ranked players by rank, read their recent matches, count. Riot's policy allows personal projects
and bans win rates for Augments and Arena items only. It also says tools should offer several choices, not dictate one, so
item advice will always show options. No scraping and no third-party data.

**Which games.** 20,000 Ranked Flex games on the stack's own server (sg2), the two newest patches, evenly from the three ranks,
at most eight per player. Same queue, server and nearby ranks as our games. The stack's own games are left out.

**What is kept.** Patch, rank, champions, final items, every purchase with its time, gold, XP, CS and position each minute, kills and
their gold, towers, inhibitors, objectives, damage types and the result. No names or player ids go into a game's record. The list of players still to read is
removed when the run finishes. Everything stays in `data/`, which git ignores.

**Order of tests.** The oldest 16,000 games are for learning, the newest 4,000 for checking. Rules are fixed before looking.
1. **Win-chance model.** Refit on these ranks, because the current one comes from pro games and leans too sure of itself.
2. **Champions.** Do champion win rates predict the newest games better than side alone? If champions truly differ by about 2
   points, 20,000 games pass this 77% of the time (3 points: always; 1 point: 20%). If not, leave them out and say so.
3. **Items, general rules only.** For example armour into heavy physical damage, or anti-heal into healers. The list of rules is
   written down before testing. The measure is win probability added: how the win chance moves after buying, not the win rate,
   because teams that are ahead buy more items. With ranges, corrected for the number of rules, and checked on the newest games.

**From the thesis by Jalovaara (Aalto, 2024), the method behind xPetu's item work.** It used 350,000 games to train and 50,000 to
test, and gives no ranges. Our rough estimate is that its largest first-item gap on Shen (about 2 points on 5,200 purchases) is
within or near what luck gives. So best builds for one champion are out of reach with 20,000 games and are not planned. Bias also
remains for players who know a champion well, which rank does not show.

**If something passes.** After-game only, with its range and number of games. No champion-select or live help.

**Running it.** About 18 hours at 100 calls per 2 minutes (the 100-game pilot ran slower than planned, because many listed players had no recent games). It resumes where it stopped, so a dead key or a closed laptop
loses nothing. The owner has a personal key since 2026-12-23, so there is no daily reset. A new key needs a new player list, which the collector handles.

## Later, only if asked

A slow-moving lane rating per player and role, then a lineup view for the seven players.
