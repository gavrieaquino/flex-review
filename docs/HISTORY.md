# History

## 2026-12-23 · Entry 1: Set up, separate from lol-autoresearch

- **Owner's request:** a reviewer for the flex stack, in its own repo, tied to what pro games say about winning. Then: study
  how pros use the map, such as when bot and mid swap lanes.
- **Own folder:** `its own folder`. `projects/` has project notes about another project that would apply here too.
- **No pro VODs.** Leaguepedia publishes pro match timelines in the format Riot's API uses for ranked games: every
  player's position and gold each minute, plus every kill, tower and monster. That covers map questions at one-minute
  detail, and the same code runs on the stack's games. Video would only add what happens inside a minute.
- **Habits fixed in advance** (`stack_report.py`), before any stack game was seen: gold at 15 by role, deaths before 15, Void
  Grubs, first dragon, Herald, tower, mid tower, three towers and Baron.
- **Cross-check:** `check_timelines.py` compares the timeline measurements with Oracle's Elixir on the same games. It caught
  a bug: Riot logs leftover grubs that despawn as kills by "team 300", and they were being credited to red. After the fix
  every measure agrees on 99% or more of 624 games (gold within 100).
- **Open:** the owner confirms the project brief and adds the key and Riot IDs.

## 2026-12-23 · Entry 2: Map study finished; one-page game report

- **Brief confirmed by the owner.** They also asked for a report on each game saying what went right and wrong, with pro games as
  the benchmark, as a PDF or something as easy to read. A shared website is a later idea, not planned yet.
- **Map study:** 1,768 games. Results in `docs/pro_findings.md`. The owner's guess about the mid and bot swap holds (96% of
  teams), but swapping sooner than the other team doesn't go with winning, so the report shows it without scoring it.
- **Right and wrong are defined, not judged by taste** (`game_report.py`). A moment is a run of minutes in which the win chance kept
  moving one way. A measure is right if it is at least as good as the typical pro winner's, wrong if as bad as the typical pro
  loser's, and otherwise in between.
- **Fixed on the way:** the first win-chance model ignored side and was about 10 points off, because blue won 57% of the
  games. It now learns side separately, and the report leaves it out.
- **Sample:** a Gen.G loss to Hanwha Life (27 May 2026), checked against the game's event log.
- **Still open:** no stack game has been read yet (key and Riot IDs needed). Gold games swing more than pro games, so the win chance
  will be too sure of itself for them. Measure by how much once enough stack games are in.

## 2026-12-23 · Entry 3: Roster found from match history

- **Owner:** the stack is seven players who rotate, and they'd rather not type the list. `find_roster.py` takes the owner's Riot
  ID and picks the teammates who appear most in their last 60 flex games (at least 3 together).
- `pull_stack.py` already handles rotation: it keeps any game with five of the roster, including ones the owner sat out.

## 2026-12-23 · Entry 4: First stack games; report redesigned

- **50 games read** (27 wins, 23 losses). No habit is clearly below even yet. Riot's firewall blocks Python's default client
  name with a 403, which looked like a bad key; the scripts now send their own name.
- **Win chance fits Gold games:** slope 0.97 (95% 0.65 to 1.37; 1.0 is a perfect fit) over 50 games (`check_stack.py`). Entry 2
  expected it to be too sure of itself. That was not borne out, though 50 games is a small sample.
- **One-game habits changed after seeing stack games:** deaths before 15 and times caught alone are now us minus them.
  Gold games have about 12 deaths a side by 15 minutes and pro winners about 3, so the old rows would always say wrong. The
  habit list in `stack_report.py` is unchanged.
- **Map timing fixed:** when someone died in the minute before an objective, the map now shows the snapshot before the first
  death, and the text says who died. A head count at that point would include dead players.
- **Look:** the owner found the first redesign generic, liked a matchday-poster version, then asked for more information.
  Now: a full review (PNG and PDF) and a poster of the one moment to watch. Cobalt is us, red is them, on paper. References: esports
  matchday posters on Behance. The moment to watch first skips the first 5 minutes of lane when anything later went wrong.
- **Split:** `moments.py` decides what mattered, `poster.py` draws it, `game_report.py` runs it.

## 2026-12-23 · Entry 5: 104 games, and two corrections

- **Games with a sub now count** (`min_together` 4): 56 full-roster games became 104 (54 wins, 50 losses). This was decided after seeing
  the full-roster results, so `stack_report.py` writes both versions. That is every flex game Riot still lists for the roster.
- **Correction to entry 4:** the win-chance fit was 0.97 on 50 games, 0.72 on 56 and is 0.79 on 104 (95% 0.60 to 1.04). It leans
  towards being too sure of itself, as entry 2 expected, but that isn't settled. The model is unchanged.
- **Stricter verdicts:** the report called three habits clear, but it checks 13 at once. "Clearly" now has to allow for that.
- **Best lead: jungle gold at 15**, about 310 behind. It misses the strict test narrowly (adjusted p 0.054). All four regular junglers are
  behind on average, so it may be how the team plays around the jungle, not one player. In these games the team won 56% with the jungle ahead
  and 49% with it behind, which is weak support. Next check: the coming 20 games.
- `after_games.bat` pulls new games and makes the latest report in one click.

## 2026-12-23 · Entry 6: player advice, team summary, PDF pages

- **Player by player** (`players.py`): each player gets what went well, up to two things to work on, and their numbers. Fixed rules pick
  them. The first version compared with the lane opponent. The owner asked for the pro average instead, and it shows more: opponents in
  Gold share the same habits, so that comparison hid them.
- **The average pro in each role** comes from the same 1,768 games and code (`players` in `reports/results/pro_benchmarks.json`). Vision, control
  wards and damage come from Oracle's Elixir. Advice goes to what is well short of pro level and slipped most from the player's usual.
- **Arrows** show the distance to the average pro in pro standard deviations: a dash under 0.25, one chevron under 2 (slight), two stacked from 2 (urgent).
- **What it shows:** the group is close to pros at getting to dragon and Baron, and furthest on early farm, vision and early deaths. These
  are gaps, not proof of what loses games. The try lines are common coaching advice, not findings.
- **Team summary** (`team_summary.py`): record, one focus, everyone next to the average pro, and a part for each player. The focus still
  comes from the fixed habit list, which compares with opponents and is unchanged.
- **The review is now a landscape PDF** with one topic a page. The tall picture was hard to read on a PC.
- Saved games now hold vision, control wards, damage and final CS. Players are matched by account, so a rename keeps one history.

## 2026-12-23 · Entry 7: collecting nearby-rank games

- `collect_ranked.py` gathers Ranked Flex games from Gold, Platinum and Emerald for the champion and item tests in
  `docs/plans/loop_and_champions.md`. The tests and their rules come after the data and are not built yet.
- **Correction to entry 5:** 20 games cannot settle the jungle gold habit. It swings by about 1,060 gold a game, so a clear change would
  need about 800. The team summary no longer says the next 20 games will tell.

## 2026-12-23 · Entry 8: first practice loop, and the Worlds look

- **The first practice habit is CS at 15 minutes** (`practice.py`, rule in `practice.json`, approved by the owner). The start is 102 over the
  newest 40 games. Around 108 would be a clear improvement. One verdict after the next 20 games, none before.
- **Checked on our own 104 games in random order**, 3,000 tries: with no real change it says "improved" 2.9% of the time and "worse" 2.5%. It
  catches a real gain of 6 CS 70% of the time, 9 CS 95% and 3 CS 26%. In date order it called an improvement in 2 of 12 overlapping
  past windows with nobody practising, so a pass does not show that practice is why.
- **Change to the team summary:** its focus is now the practice habit instead of jungle gold, which 20 games cannot judge. The habit list in
  `stack_report.py` is unchanged.
- **New look**, chosen by the owner, after the Worlds 2025 broadcast: black, tall capitals, no Riot logos or event branding. Each player now has
  a full page, with every number on a line against the average pro and their own usual.

## 2026-12-23 · Entry 9: plan for the decision coach

- `docs/plans/decision_coach.md` sets the tests a neural network must pass before it prices plays in the reports. Written before any
  of its results.
- The collector now also keeps positions, inhibitors and the gold for each kill. The first 450 games were saved without them, so the coach skips those.
- First look at those 450 games: the pro win-chance model scores 0.462 log loss and one refit on them scores 0.462, so refitting the same
  simple model on nearby ranks has not helped yet. Gold lead alone scores 0.471. Minute 3 onwards, five-fold by game.

## 2026-12-23 · Entry 10: decision coach built, not trained

- `coach.py` turns a game into positions at any second and holds both models and the one-time final check. `prices.py` turns the result into
  report lines. Nothing is trained on ranked games yet and none of their results have been looked at.
- **Check C was changed before any ranked result was seen.** Its "just before the play" half would have failed a perfect model. The plan says why.
- **Found in review and fixed:** the network's side input was scaled wrongly, Elder Dragon was counted as a normal dragon, nexus towers never came
  back, and towers and Baron paid nothing until the next minute.
- **Dry run on 1,350 pro games:** the simple model did better than the network on the tuning games (error 0.432 against 0.447). That is
  few games for a network. The real test has 14,000 to learn from.

## 2026-12-24 · Entry 11: last fights, saved mastery, draft tests ready

- **Reports now include the fight that ended the game**, when the losing side lost three or more in the last two minutes. The win chance is read once
  a minute, so it used to miss this. It never leads the poster: every loss ends at 0, so it isn't a fair comparison with the other swings.
- **Mastery is saved at every pull** from today, so later drafts can be judged on what we knew before the game.
- **Draft tests written before any result** (`docs/plans/draft.md`): champion strength, six checks and champion experience.

## 2026-12-24 · Entry 12: a page for the whole team

- **`team_page` puts every game in one HTML file** the other players can open on a phone or PC (`docs/plans/team_page.md`). Details open in a side panel, so
  nobody loses their place. The file holds names, so it stays in `reports/private/`. The look follows the posters: black and white, with champions in colour.
- **Reviews now use only games played before the one reviewed.** Remaking an old PDF used to count later games in a player's usual numbers.

## 2026-12-24 · Entry 13: picking second in lane, no clear effect

- **Failed.** In 19,163 pro games from 2024 and 2025, the top, mid or bot laner picked after the opponent had 1 gold less at 15 minutes (range -12 to 11).
  Winning moved by -0.1 points for each extra lane picked second (-0.8 to 0.7). In 2026: 10 gold (-8 to 29) and 0.4 points (-0.7 to 1.6), over 8,861 games.
- **Not planned, so not a pass:** with champion strength held equal, the gold edge was 20 (7 to 33), then 50 (29 to 72). Winning still showed nothing clear.
- Some leagues list picks by role instead of draft order. Those games were dropped before looking at outcomes. Rules in `docs/plans/draft.md`.
- **The draft pass mark changed before any draft results**, with the owner's approval, and three questions about matchups were added.
- **The team page now has a draft tab and each player's champions.** Draft numbers appear there only if their tests pass.

## 2026-12-24 · Entry 14: test rules settled before the results

- **A review of the test code before running it** found bugs, now fixed: a short outage could end the mastery download, missing mastery counted as 0, and eight abilities were misread.
- **Three rules changed with the owner's approval, before any result:** the check without new players, taking a win's extra mastery off, and the mark for rare plays.
- **Item rules approved and locked:** eight rules in `docs/plans/items.md`.
- **Known beforehand:** the X into Y test is weak. A fail there means too few games.

## 2026-12-24 · Entry 15: draft, matchup and item results, and the coach's settings

Learned on the oldest games, checked once on the newest 4,000. Points are points of win chance, with the range widened for the number of questions.

- **Champion strength: pass.** Error 0.6831 against 0.6890 without it (difference -0.0059, -0.0093 to -0.0026). A real but small edge.
- **Draft checks: three pass, two fail.** Older games, then newest:

| Check | Older | Newest | Result |
|---|---|---|---|
| Champion outside its usual role | -4.8 (-6.9 to -2.8) | -3.9 | Pass |
| Nearly all one damage type | -3.9 (-6.4 to -1.3) | -4.6 | Pass |
| No front line | -2.2 (-4.2 to -0.3) | -2.8 | Pass |
| Little crowd control | -1.9 (-3.8 to -0.1) | -0.4 | Fail, it shrank too much |
| Bad lane matchup | not used | +3.7 (-10.0 to 16.9), 98 teams | Fail, too few games |

- **X into Y: fail.** Adding matchups didn't lower the error (difference +0.0003, -0.0009 to 0.0014). The test was known to be weak, so this means too few games to tell.
  The cost of a blind pick depends on it, so it isn't shown either.
- **Items: one of eight passes.** A support who buys a control ward gains 0.3 points more over five minutes (0.1 to 0.5; newest games 0.2). That is tiny.
  Armour, magic resistance, resistance boots, anti-heal, armour penetration, defence when ahead and boots first showed nothing clear.
- **Coach settings, fixed before its final check:** five networks 96 wide with dropout 0.4, averaged. Tuning error 0.4819, against 0.4886 for the simple model.

## 2026-12-24 · Entry 16: the decision coach passes with the neural network

The one final check, on the newest 4,000 games.

- **A, better predictions: pass.** Network error 0.4833, simple model 0.4882 (difference -0.0048, -0.0079 to -0.0018). A small gain.
- **B, honest percentages: pass.** 0.6 points off at whole minutes, 0.7 at random moments.
- **C, honest prices: pass for seven kinds of play.** Deaths before and after 15, first and other towers, inhibitors, dragons and Void Grubs.
  - Herald and Baron fail: teams still behind after taking one won 5 to 6 points more often than the model says. They get no price.
  - Elder Dragon passed for teams it left ahead. Fewer than 100 teams were still behind after one, too few to judge, so it gets no price either.
  - Inhibitors pass only under the mark for rare plays set earlier that day (4.3 points off, mark 5.0). The first flat mark of 3 would have failed them.
- **D, our own games: no misfit.** Over 109 games the fit is 0.94 (0.72 to 1.28), where 1 is perfect.
- **E, a person's view: waiting** for the owner's answers on 20 pairs of plays (`coach_quiz.py`). Prices go into the reports after that, so seeing them can't sway the answers.

## 2026-12-25 · Entry 17: the draft room, and what the pro project taught it

The owner asked for a draft win chance from picks and bans, with suggestions, and for anything useful from lol-autoresearch.

**Taken from lol-autoresearch** (its feature ledger and history entries 34 and 35; nothing went the other way):
- All five of its repeat loops ended up with the same calibration step. Our first percentage was too sure of itself, and that step fixed it.
- Lane matchups, champion pairs and bans aimed at someone's best champion added nothing by themselves there. Matchups failed here too. All three are left out.
- Champion strength measured beyond team strength pointed the right way every time, by small amounts. That fits the small spread here.
- Counting experience on similar champions helped a little there, in one test. Idea for later, after the experience test has run as planned.

**The percentage.** It combines side, champion strength and the role, damage mix and front line checks.
- First try, oldest 16,600 games: the three checks add to champion strength (-0.0025 to -0.0007), but the percentage failed. It missed by 1.38 points on average, just over the mark of 1.37.
- Second try, with gaps counted 0.82 times as much, checked on the newest 4,000: pass. Average miss 1.6 (mark 2.8), error 0.6819 against 0.6890 for side alone.
  Those games had been used before for champion strength and for each check alone. The rule was written down before the run (commit order shows it).
- It names the winner 56% of the time. Most drafts fall between 37% and 54% for blue.
- **Blue side won only about 45% of the ranked games.** That is the same in Gold, Platinum and Emerald and in every week. We don't know why.
- Our own 109 games, looked at once and not a test: we won 62% of the half with better drafts and 44% of the other half. That is too few games to rely on.

**Rules.** It is typed in by hand, for planning between games. It always lists several options, reads nothing from the game and looks nobody up.

**Changed the same day.** The owner reported that following the draft's win chance onto champions they didn't know well cost them a game. Picks were sorted by win chance among
champions with 10,000 or more mastery points, which is a low bar. Champions with 50,000 or more points now come first, marked green, and then win rate decides. Picks under 10,000 turn red,
with a note that the percentage doesn't count it.
This is a design choice, not a finding: whether experience goes with winning is still being tested.

## 2026-12-25 · Entry 18: folders tidied

No numbers changed. Research code moved to `flexreview/research/`, result files to `reports/results/`, plans to `docs/plans/` and the pro findings to `docs/`.
What runs after a session kept its place and its commands. Older entries now show the new paths.

## 2026-12-25 · Entry 19: a Patterns page

The owner approved three additions, on one page for now: a recap of each session, how we lose, and where we stand before dragon and Baron.
The rules were written in `docs/plans/patterns.md` and committed before anything was counted.

- **How we lose:** 29 of 51 losses were thrown leads (over 70% at some point) and 16 were behind early and never back. The teams we beat lose to us in about the same mix (53% and 38%),
  so no type is clearly ours. The Baron type caught only one loss, because most Baron losses had already counted as thrown leads.
- **Before dragon:** we have 2.1 players there on average, pros 2.0. No role is far off.
- **Before Baron:** we have 1.8, our opponents 1.2 and pros 2.0. Our mid is there 30% of the time (pros 40%) and our bot laner 27% (pros 35%). That is 125 Barons, and nothing was tested.
- Pro numbers come from the new `reports/results/pro_setup.json`. Its counts and take rates match `pro_map.json`.
- The heat maps and three-column tables were hard to read, so the same day they became maps with the number of players in each place, and simple bars for us against pros.

## 2026-12-25 · Entry 20: the win streak

The overview now leads with the team's win streak. It counts Ranked Flex games (queue 440) with at least 3 of the roster on the same team, without remakes. A loss sets it to zero.
These games are kept apart in `data/streak.json`. Everything else still uses games with at least 4 of us, so the practice goal and its baseline are untouched.

## 2026-12-25 · Entry 21: tilt, tested once

The owner asked how to measure tilt. The rules were committed before the run (`docs/plans/tilt.md`).

- **Death chains: fail.** 52.6% of our deaths were followed by another within 3 minutes of coming back. The same deaths at random times would give 51.6%. The gap of 1.0 point ranges from -0.3 to 2.3.
  Our opponents' gap was 1.5 (0.2 to 2.7). Pro teams' was -1.5 (-1.9 to -1.1), so pros die again soon a little less than chance. That last part is a yardstick, not a test.
- **The game after a loss: fail** on all three measures. We won 19 of 40 after a loss and 28 of 45 after a win, which is no more than weaker sessions explain (p 0.60). Early deaths p 0.71, CS at 15 p 0.92.
  After two losses in a row we won 9 of 12.
- A death chain effect above about 2 points can be ruled out here. A small carry-over between games can't, with only 85 pairs.
- The first run stopped while saving, before showing any result. It was fixed and run again with the same random seed, so it is the same single test.

## 2026-12-25 · Entry 22: a tilt warning in each game, and where pros ward

Both asked for by the owner.

- **Tilt warning:** each game shows every player's deaths on a line. Deaths in a row with no kill or assist in between get redder, and the third turns it into a warning.
  Three was chosen after counting: 30% of player-games reach it, 13% reach four. It describes one game. Entry 21 still stands: over all games, deaths don't bunch up more than chance explains.
- **Where pros ward:** the ward times in the 1,768 pro timelines match Oracle's Elixir's official counts for every role. Riot saves no ward locations, so only wards placed within 3 seconds of a saved
  player position are used, about 1 in 10. The spots are where the player stood. Blue trinkets have no map, because they are thrown from far away.

## 2026-12-25 · Entry 23: a simpler page

The owner found the page confusing, with too many things to click and too many symbols. Changes, with no number recalculated:

- A game is one page, not five tabs: the score, the moment that cost most, the win chance, then a line per player that opens for details.
- One way to open things everywhere: a line with a plus. Patterns is now Habits, a list of questions with the answer beside each.
- Colour alone marks good and bad, in place of colour, squares, words and arrows together. Arrows stay in the draft room only.
- The question marks went from one per stat to one per section. The maps of players before dragon and Baron became a table by role.
- Removed: the season strip, the player filter, the range of the overall champion strength and the cost of bad matchups on player pages, and the saved matchup points in a game's draft.

## 2026-12-25 · Entry 24: the draft download reads several players at once

It was getting about 75 drafts an hour, for two reasons. No results were looked at.

- **One call at a time.** Riot counts calls separately for each server, 100 every 2 minutes, and the script used about a quarter of each. It now reads 16 players at once within the limit.
  On its own this helped little.
- **Most calls found nobody.** In a sample of 24 listed players, 1 had played flex in the last day. The others in a fresh game are active, so they are now followed up to three steps from the
  ranked list, not one, and nobody is asked twice. This changes which games are picked, so it is written into `docs/plans/draft.md` with what it costs.

## 2026-12-25 · Entry 25: pro wards on the real bushes

Asked for by the owner: control wards and trinkets on the same map, more than four spots, shades for how often, and the real map with its bushes.

- **Bushes:** read from the installed game's walking map (`flexreview/research/bushes.py`), 39 in all. The file holds 13 versions of the map, and the one used is the most common. Some dragon types
  change the bushes later in a game, which the maps don't show. The outlines stay in `data/`, because the map is Riot's.
- **Which bush:** Riot doesn't save where a ward lands, only where the player stood within 3 seconds. Each ward counts for the nearest bush within 600 units, the placing range, so it is a good
  guess and not a certainty. 64% of pro wards had a bush that close, against 42% for players' positions in general.
- The rest are circles on open ground, shown from 3% of the wards on a map. Bushes are shaded from 1.5%.
- Control wards are pink and trinkets yellow, on one map for each part of the game. The support item places the same kind of ward as a trinket, so for supports it counts as yellow.

## 2026-12-25 · Entry 26: thrown leads, where we die, a replay and pro twins

All asked for by the owner. The rules were committed before counting (`docs/plans/throws_deaths_replay.md`). These are descriptions, not tests of a cause.

- **Thrown leads:** we won 59 of the 88 games in which our win chance passed 70% (67%). The teams we play won 51 of 83 (61%) and pros 1,710 of 2,265 (75%). The gap to pros is not clear.
  Of our 29 throws, 18 began with a lost fight in which we were not short of players (62%, pros 47%). That gap isn't clear either.
- **Where we die:** in the first 14 minutes, a clearly bigger share of deaths is on the enemy's half of the lane for our top laner (34%, pros 16%), bot laner (30%, pros 12%) and support (27%, pros 10%).
  After 14 minutes, our bot laner and support die more on our own half of bot lane (18% and 14%, pros 5% and 6%).
- **Limits:** the win chance comes from pro games, so an early lead in Gold may be worth less than it says. "Near" is read from positions saved once a minute.
- **Replay:** each game can be played on the map, with the chart moving along. Movement between saved minutes is a straight-line guess.
- **Pro twins:** each player page names the pro who comes out most alike and one to look up for each main champion. Names only, as the owner asked. A few champions were only played once by a pro.
- **Habits page:** the owner found the list of closed questions clunky. Each habit is now open, with the finding on the left and the numbers on the right. The maps of our deaths and of pro wards share one role picker.

## 2026-12-25 · Entry 27: a clearer page

The owner still found the page clunky, so it was checked against published guidance on hierarchy, grouping and dashboards. No number was recalculated.

- **What was wrong:** headings, numbers and text were all equally loud, sections were only held apart by lines, shares were in tables, and a game had two maps squeezed into half the window.
- **What changed:** each heading on Habits is now the finding itself, on a tile with its proof. Shares are bars with a white line for pros. A game opens on the moment that cost the most, with the
  other big moments beside the map. On smaller windows a game covers the page. The rules are in `docs/plans/team_page.md`.

## 2026-12-26 · Entry 28: screenshots in the draft room, and a page that keeps itself up to date

- **Screenshots:** paste, drop or choose a picture of champion select and both teams are filled in. The page compares the portraits down each edge with its own, so nothing is sent anywhere.
  On 16 made-up pictures it read 122 of 124 champions, got none of those wrong, and once saw a champion in an empty picture. It has not been tried on a real screenshot yet. Roles are a guess from where each champion is usually played.
- **Easier to fill in by hand:** a champion on their team goes to its usual open role, a role can be changed with one press, and the lists show five choices instead of eight.
- **Auto refresh:** the owner's PC looks for new games every 2 minutes, then rebuilds and uploads the page. An open copy on the website checks a small version file once a minute and loads the
  new page by itself. It waits while someone is using it. The Update button checks at once, then every 5 seconds for 5 minutes. This is the only thing the page asks a server for, and only its own.
- **Habits page:** a card for each finding with one number, opening at the side like a game, instead of five open charts. Four side facts were dropped from the page: the lead chart for teams we play, how often we took a dragon or Baron with more players there,
  being caught alone by role, and the blue bars. The numbers behind them have not changed.
- **One look:** Habits and the draft room now match Home and Games. A red "!" marks what needs attention. The owner then picked look A of three: blue-black and cool white, with the fonts Anton and Barlow built into the page.

## 2026-12-26 · Entry 29: knowing your champions goes with winning

The one run of the champion experience test, on 3,377 ranked flex games (planned: 4,000; the owner changed it before any result was seen). Rules in `docs/plans/draft.md`.

- **Passed.** Adding the team's mastery to side and account level lowers the error from 0.6898 to 0.6858 (difference -0.0040, 95% range -0.0071 to -0.0008). It names the winner 55% of the time.
- **It also passed the stricter checks:** with the largest win bonus our own games allow (range -0.0065 to -0.0005), and without games that had a player under 5,000 points (1,545 games left,
  80% of the effect kept, 50% needed). Average miss 2.6 points, against 3.1 allowed.
- **Champion strength adds to it:** the error falls again, to 0.6818 (range -0.0070 to -0.0009).
- **The comfort check did not pass.** Teams with someone under 10,000 points won 3.3 points less often, but the range is -6.7 to +0.1. It stays out of "right" and "wrong".
- **Mastery from one game:** about 1,780 points for a win and 793 for a loss, from 25 wins and 35 losses of ours. These were taken off first.
- **Limits:** an association. People who play a champion a lot may also be better players. The effect is small, and some players appear in more than one game.

## 2026-12-26 · Entry 30: our mastery is in the draft win chance

The draft room now counts our own mastery. The other team's is unknown and is not looked up, so it counts as usual for our rank. Rule in `docs/plans/draft.md`, fixed before the check ran.

- **Passed, narrowly.** On the 3,377 drafts, seen from one side at a time, the error went from 0.6836 to 0.6819. The rule asked for lower. The range, -0.0036 to +0.0003, just includes no gain.
- **Honest, but only just:** the ten groups missed by 3.03 points on average, and a perfect model stays under 3.05. Drafts it called 36% won 39%, and drafts it called 41% won 46%.
- It names the winner 56% of the time, and most drafts fall between 36% and 64%.
- **Limits:** these are the same games that showed mastery matters, so the real check is on games played from now on. A link, not a cause.
- The order of the suggestions has not changed: champions a player knows well still come first.

## 2026-12-26 · Entry 31: a question box on the page

The owner asked for the chatbot. The page has a new Ask page: type a question about our games and it is counted from the data on the page. There is no AI in it. Plan and rules in `docs/plans/ask.md`.

- **Checked against the saved games:** 472 questions about champions, opponents, players, pairs and sides gave the same wins and games as a separate count of the raw files.
- **It says when it can't answer**, and when it leaves out a name it doesn't know. It doesn't rank us against each other, help during a game or look up opponents.
- **Limits:** it knows about 35 kinds of question. Unusual wording can still be read as a different question, so each answer says in full what was counted.

## 2026-12-27 · Entry 32: extra farm goes with winning for the bot laner, not for the top laner

The farm test, on 19,449 nearby-rank games that reached minute 21. Rules in `docs/plans/farm.md`. Each number is the change in win chance when one player holds 5 more points of the
team's farm than usual for their champion at minute 20, with gold, XP, towers and dragons level.

| Who | Points of win chance | Range | Passed |
|---|---|---|---|
| Bot laner | +4.0 | +2.8 to +5.1 | Yes |
| Whoever usually deals the most damage | +2.6 | +1.4 to +3.8 | Yes |
| Top laner | -1.0 | -2.1 to 0.0 | No |
| Mid laner | -1.0 | -2.2 to +0.2 | No |
| Jungler | -0.3 | -1.7 to +1.2 | No |

- **Two runs.** The first gave "not a number" for every question, because the Baron column is zero in every game at minute 20 and the code divided by its spread.
  The fix was committed before the second run. The questions, games and pass rule did not change.
- **Limits:** a link, not a cause. The biggest damage dealer is often the bot laner, so the two passes are not separate findings. The usual farm per champion now also shows for each player in our own games.

## 2026-12-27 · Entry 33: our own goals, and a Home screen for each of us

The owner reminded us what this is for: getting better, and answering for it. The page gave everyone tips but never checked whether they were followed. In the last 60 games each regular
got 6 to 8 different tips in 10 games, and a tip came back the next game 44% of the time, against 40% in random order. Rules in `docs/plans/goals.md`, written before anyone picked a goal.

The owner then asked for CS and control wards too, so a player can run up to three goals, and for Home to start with whoever is looking.

- **What's new:** a player picks goals, and every finished game in their main role marks each one hit or missed. It shows on Home, first in their game reviews, on their player page and in Ask.
- **It starts with the owner only.** Nobody else's goal is shown until they agree. It waits for the team's CS practice to end, 4 games from now.
- **Limits:** 10 games are few. The page only says a player clearly got better when luck alone would do as well less than 1.7% of the time (5% shared by three goals). From 12 of 30 before, that takes 9 hits; from 15 of 30, all 10.
- **Home for each of us:** pick your name and Home shows your goals next to what you do well. The choice stays on that device. "Doing well" means at pro level, clearly ahead of the opponents in the same role,
  or clearly better lately (`flexreview/strengths.py`). Players are not compared with each other.
- **Suggested and not built:** saying why you died after each game, and a weekly check-in for the group chat.

## 2026-12-27 · Entry 34: explain your own deaths, one arrow language, and a light theme

- **Explain your own deaths:** after a game, Home shows the player's up to three deaths where our win chance fell the most, on a map. They tap why: went too far, didn't see them, bad fight, or nothing I could do.
  From 5 answers they see their own pattern, and from 10 a thing to try if one answer clearly leads. Rules in `docs/plans/own_deaths.md`, written before looking at which deaths it picks.
- **Private:** only the player picked on that device is asked, and the answers stay in that browser. Teammates who die in the same fight share the same drop, so it is not all down to one player.
- **Arrows:** up and blue is good, down and red needs work, two arrows is a big gap, a dash is about level. Numbers line up on the right. In the draft room they stay green and red, because blue and red are the teams there.
- **Light theme:** a switch at the top, kept on that device. Dark stays the default. Pictures keep their dark ground, and a win is always the inverted card. All text measured at a contrast of at least 4.5 to 1 (3 to 1 when large) in both themes.

## 2026-12-27 · Entry 35: suggested picks follow our own team

The owner asked whether the suggestions change with what is already picked. They hardly did: the order was mastery, then win rate. Now a missing tank or a team leaning to one damage type
moves champions up or down, from the first pick on, and the reason is written next to the champion. Rule in `docs/plans/draft.md`.

- **Mastery still comes first.** On our 120 past drafts with the players known, the top five changed in 33% to 65% of cases, but the first name in only 6% to 9%.
- **Not used:** the other team's picks. Matchups did not predict wins here.
- **Limits:** the tank and damage checks passed their tests, but this order as a whole has not been tested. The win chance is unchanged.

**Fonts, the same day.** The owner liked the headline font (Anton) but not the text under it. The text is now Roboto Condensed, which shares its tall, narrow shape, one pixel larger.
Barlow is gone.

## 2026-12-27 · Entry 36: pro champion numbers don't help our drafts

The owner asked for more weight on pro data in the draft, since pros are our baseline. Rule written and committed before the one run (`docs/plans/draft.md`, `pro_picks.py`).

- **Failed.** How strong and how popular a champion is with pros (3,141 games from 2026) added nothing to what 20,600 games near our rank already say. Error 0.68313 with and without, range -0.00007 to +0.00008.
- **If anything, the wrong way:** both weights were slightly negative in every block. That is too small to act on.
- **So** the suggestions keep using games near our rank. Pros stay the yardstick for how we play: farm, deaths, vision, positions.

## 2026-12-28 · Entry 37: live draft

The owner asked for something like Porofessor. We built the champion select part and left the in-game overlay out, because live advice during a game is outside this project.

- `live_draft.py` reads the current champion select from the League client on the owner's PC and fills in the draft room: roles, our players, bans, picks and whose turn it is. It only reads.
- The client's data also holds what the other team hovers before locking in. That is ignored (`docs/plans/live_draft.md`).
- Checked by playing back a real Ranked Flex draft in 16 recorded steps. The ban phase was checked with made-up steps, because the recording started after the bans.

## 2026-12-28 · Entry 38: own record, best single change and tonight's lineup

Three helpers in the draft room, from the list of ideas offered to the owner. Rules in `docs/plans/draft.md`. The win chance and the order of the suggestions are unchanged.

- **Own record:** each suggested pick shows the player's wins and losses on it with the stack.
- **Best single change:** once the draft is complete, the one swap that would have added the most, to a champion that player knows. It is the best of many tries, so it leans high, and the page says so.
- **Tonight's lineup:** tap who is playing, and each gets the role where the five together are closest to what they usually play. Wins are not used.
- **Not tested:** whether following any of the three wins more games.

## 2026-12-28 · Entry 39: the first practice verdict, and a weekly check-in

- **First practice loop finished: no clear change.** Over 20 games CS at 15 minutes was 2.3 higher than our usual, with a range of -1.7 to +6.3. The rule was fixed on 23 December, before the games. It may have helped a
  little or not at all, and 20 games can't tell. The owner chooses what to practise next.
- **Our week:** a few lines on Home, and a button that copies them for the group chat. Seven days up to the newest game, about the team only. Rules in `docs/plans/patterns.md`.
- **Fixed:** once a personal goal started counting, its arrow still showed the gap to pros, so one hit out of one was red. It now compares with the player's own past, from 4 games on (`docs/plans/goals.md`).

## 2026-12-28 · Entry 40: our drafts across all games

The owner asked early on what we do right and wrong in drafts. Until now the page only said so one game at a time. Rule in `docs/plans/draft.md`, written before the counts (`drafts.py`).

- **No draft problem stands out** in 126 games. Nearly all one damage type: 10% of our drafts, 10% for teams near our rank. No tank: 12% against 19%, not a clear difference.
- **Clearly better than usual:** someone outside their champion's usual roles in 6% of our drafts, against 16%.
- **So** draft shape is not where our practice time should go. This only covers the three checks that passed their test, not which champions we pick.

## 2026-12-28 · Entry 41: second practice loop, deaths before 15 minutes

The owner chose it after the CS loop ended. Rule in `practice.json`, saved before the first game. One verdict after the next 20 games, none before.

- **The start is 2.3 deaths per player**, over the newest 40 games. Around 1.7 would be a clear improvement.
- **The start already includes our recent progress.** The 86 games before those 40 averaged 2.7. So this asks whether we improve further, not whether this week's drop lasts.
- **Checked on our own 126 games in random order**, 3,000 tries: with no real change it says "improved" 3.2% of the time and "worse" 2.0%. It catches a real drop of 0.3 only 22% of the time, 0.6 58% and 0.8 85%.
  "No clear change" is therefore likely even if we get a little better. In date order it called an improvement in 2 of 14 overlapping past windows with nobody practising, so a pass does not show that practice is why.
- **Fixed before any game counted:** the written rule said "above zero improved", which is the wrong way round for deaths. The code already had it right. The name now says "per player", because other cards count the whole team.
- Personal goals that are already running keep counting. New ones wait until this loop ends (`docs/plans/goals.md`).

## 2026-12-29 · Entry 42: team types, pairs and counters don't improve the draft percentage

The download finished with 100,112 new drafts, and the test ran once by the rule written on 27 December (`docs/plans/draft.md`, `combos.py`).

- **All three failed.** Team types, pairs on the same team and lane counters each lowered the error a little on our own server's 20,600 games, but every range includes no change at all.
- **What that means:** any effect is too small to show here. The power check would have found pairs worth about 1.2 points of win chance. It was one try on Gold to Emerald drafts, so it may be optimistic.
- **So** the suggestions and the percentage stay as they are, and the draft room does not claim that a pair or a counter wins games.
- **Not tested yet:** whether the new games give a better champion strength. That needs its own rule first.

## 2026-12-30 · Entry 43: a 3D opening screen, and your champions on Home

Both chosen by the owner, the opening screen from three live samples.

- **Opening screen:** the website's password page now shows a 3D ward whose eye follows the pointer, with three headlines that change at random. The models are our own, nothing from the game's files.
  It lives with the website, outside this repo. Strangers can load the page and its two scripts, which hold no names and no game data.
- **Your champions:** once someone picks who they are, Home shows the five champions they have played most with the team (three on a phone) as cards that float and tilt, with their wins and losses.
  The pictures are Riot's own loading-screen art.

## 2026-12-30 · Entry 44: 3D figures of our main champions

- Home now shows your main champion as a low-poly 3D figure you can turn. Seven exist, one for each regular's most played champion (`flexreview/figures.js`). Anyone whose main has no figure yet gets the card.
- They are built from simple shapes in code and are fan-made. No models were taken from the game. The page now carries the notice Riot asks of fan projects.
- The 3D library three.js (MIT) sits inside the page and only runs when a figure is about to be seen.

## 2026-12-31 · Entry 45: living splash art instead of 3D figures

- The 3D figures are gone from Home. We tried more detailed ones, up to a painted and a film look, and the owner found them scary or not close enough to Riot's cinematics.
- Your main champion is now Riot's own splash art, set gently in motion: near parts shift more than far ones, hair and cloth sway, magic glows and dust drifts.
  The depth of each picture is traced by hand in `flexreview/living.js`, for each regular's most played champion. Anyone else's main gets the card.
- The picture stays still for people who ask their device for less motion, and wherever WebGL is missing. The 3D library is no longer needed, so the page is smaller.

## 2027-01-01 · Entry 46: "Why did you die?" answers back, and Docker with MLflow

- Home now asks about one death at a time, from your last ten games instead of only the last one, with the replay beside the question.
- Each answer is held against what the data shows: whose half it was, how many of them were in on the kill and how many teammates were near. "Didn't see them" can't be checked, and the page says so. The rules are in `docs/plans/own_deaths.md`, written before looking at anyone's deaths with them.
- It ends with one thing to try next game. If that was about going too far or a bad fight, Home later shows whether those deaths went down.
- `docker compose up -d` opens every saved test result in MLflow, and `docker compose run --rm app` runs the tests in a clean Linux. No test was run again: `flexreview/research/runs.py` only copies results in.
