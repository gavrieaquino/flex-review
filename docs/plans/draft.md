# Plan: draft review

Written 2026-12-23, before any results from ranked games. Asked for and approved by the owner.
The exact cut-offs were added on 2026-12-24, still before any results.

**Goal.** (The draft room below, added 2026-12-25, goes further.) After a game, show the win chance the draft gave us, how much of it came from how well we know our champions, and what the draft did
right and wrong. After the game only: no help in champion select and no looking up opponents beforehand.

## What we know already

- **Our own games can't answer it.** Over our last 84 games, a lineup's earlier stack games on its champions went with winning only weakly (correlation
  0.11, 95% range -0.10 to 0.32). Of 168 player and champion pairs, 114 have one or two games and only 8 have ten or more. So the effect has to be
  learned from many teams near our rank, then applied to us.
- **The best-known study is doubtful.** Do and others (2021) report 75% accuracy from champion experience, on 5,000 games. They used each player's season
  win rate on the champion, and don't say whether it included the game being predicted. If it did, the answer leaked in. We expect far less.

## Measuring how well someone knows a champion

Riot gives lifetime mastery points for each player and champion, but only as they stand today. Asking weeks after a game counts later games too.
- **Ranked sample:** only games that ended in the last 24 hours, asked right away, with that game's points taken off.
- **Points can give the result away.** A win may add more than a loss. So `mastery_gain.py` measures both on our own players' games (at least 15 wins and 15
  losses), and those amounts are taken off. The test must also pass with the largest difference those games allow.
- **New champions are the most affected.** Without anyone under 5,000 points, the same gap in experience must go with at least half as much, or the test fails.
- *These last two rules were set on 2026-12-24 with the owner's approval, before any draft results.* The first version asked the smaller set to pass by itself, which real effects
  rarely did. In simulations with mastery levels like ours, the new version passed 83 to 92% of the time at a true accuracy of 55%, and never in 48 tries with no effect.
- **Our games:** save everyone's mastery each time games are pulled, and use the last save from before the game. Older games get no experience number.
- **Never used:** a player's win rate on the champion. It is mostly luck at these counts, and it is where the answer can leak in.

## Which games

| Games | Extra download | Use |
|---|---|---|
| The 20,600 being collected | None, champions are already saved | Champion strength and the draft checks |
| 3,377 new ones with mastery for all ten players (planned: 4,000) | About 45,000 calls, 15 hours, after the current run | Champion experience |

**How players are found (changed 2026-12-25, before any results).** Only about 1 in 24 listed players has played flex in the last day, so the download starts from the ranked
list and then asks about the others in each game it finds. It used to go one step from the list. From 1,969 drafts on it goes up to three, because one step gave 75 drafts an hour.
The cost: more games share players, and a game can sit a little outside Gold to Emerald. A saved rank is the listed player's, with one ~ for each step away.

**3,377 games instead of 4,000 (changed 2026-12-26, before any results).** New games had become slow to find, so the owner stopped the download and chose to test on what was
saved. Everything else in the test stays the same. Scaling the simulation numbers in this plan to 3,377 games, the comparison with side and account level alone finds a true accuracy
of 54% about 94% of the time, 53% about 51% and 52% about 9%. The whole test, with its stricter rules, passes about 76 to 87% of the time at a true accuracy of 55%. These are
estimates, not new simulations.

Ids are used to ask for mastery and then dropped. No names or ids are saved with a game.

## Draft win chance: the test, fixed now

Small models with few numbers in them, tested in five blocks by date. Each step must lower the error, with the whole 95% range below zero.
1. Side and account levels only. This is the one to beat.
2. Add champion experience: the team's average on a log scale, and its least experienced player.
3. Add champion strength, only if the champion test in `docs/plans/loop_and_champions.md` passes.

Stated percentages are sorted into ten groups and compared with the real win rates. The average miss must be no larger than a perfect model would show 95% of
the time through luck alone. (Changed with the owner's approval on 2026-12-24, before any results. The first mark was a flat 2 points, which a perfect
model misses about half the time with 4,000 games.) In a simulation, 4,000 games find a true accuracy of 54% almost every time
(97%), 53% about half the time (58%) and 52% rarely (10%). If nothing passes, the report shows no draft percentage and says so.

**Expect small numbers.** Most drafts will probably land between 45% and 55%.

## What the draft did right and wrong

These six checks are the whole list. Each is tested on the ranked games for whether it goes with winning, with ranges widened for the number of questions asked.

| Check | Wrong when |
|---|---|
| Comfort | Someone is on a champion they barely know |
| Role | A champion is played outside its usual roles |
| Damage mix | Nearly all our damage is one type |
| Front line | Nobody can take hits |
| Crowd control | Little to start or stop a fight |
| Lane matchup | Our champion does worse than usual into theirs (common matchups only) |

- **Cut-offs** (in `flexreview/research/draft.py`): comfort, a player under 10,000 mastery points. Role, a seat that holds under 5% of that champion's games.
  Damage mix, the most one-sided tenth of teams (about 72% physical or magic). Front line, nobody Riot tags as a tank. Crowd control, the lowest
  15% of teams (21% with the closest whole number) by abilities that stop someone, counted from Riot's ability texts, with eight misread ones corrected by hand. Lane matchup, 3 points or more below what both champions' strength says, for
  pairs with 50 or more games.
- **Passing:** clearly goes with losing in the oldest 16,000 games, and the newest 4,000 agree at half the size or more. The lane matchup is built from the
  older results, so it must pass on the newest games alone. Comfort is tested on the games with mastery.
- A check that fails is left out of "right" and "wrong". It is not replaced with an opinion.
- Lane matchups need the most games, and most will be too rare to judge. That one is the least likely to pass.

**Not possible.** Riot gives the order of bans but not of picks, so we can't say a pick in our own games was a counterpick or came too early.

## Matchups, blind picks and picking second

Asked for by the owner on 2026-12-24 and written down before any results. For review and practice between games, never during champion select.

**1. X into Y** (`matchups.py`, ranked games). Win chance from champion strength, plus a lane matchup effect pulled towards zero. How hard it is pulled is chosen
inside the oldest 16,000 games. It passes if it predicts the newest 4,000 better than champion strength alone, with the whole range below zero. Only pairs with 50 or
more games are shown, each with its range and number of games, and the rest say "not enough games".

**This test is weak, known before running it.** In simulations it passes 1.5% of the time when matchups truly differ by about 2 points, 12% at 3 points and 30% at 4.
So a fail means "too few games to tell", not "matchups don't matter".

**2. Blind pick safety** (`matchups.py`). For a champion in a role: how it does overall, and what its bad matchups cost, which is the average effect of the worst
fifth of the opponents it meets, weighted by how often it meets them. The overall number is shown only if champion strength passes, and the cost only if X into Y passes.

**3. Picking second in lane** (`pick_order.py`, pro games). Among top, mid and bot laners, does the one whose team picked that lane's champion later have more gold at 15
minutes and win more? Same seasons and team-strength control as `pro_levers.py`. Two outcomes: gold difference at 15, and winning. An outcome passes if its range
leaves out zero in the older seasons and the check season agrees at half the size or more. Teams choose who gets to pick late, so this is an association. Limits: a champion
that can go to two roles hides the matchup, and pros are not us.

These add three questions, so the ranges for the draft checks and these are widened for nine questions in all, not six.

## In the report

One page a game: the draft win chance, what moved it (such as "two players new to their champion: -3"), and the checks that went right or wrong. The team
summary gets each player's best-known champions. It calls these associations, and never says the draft lost the game.

## The draft room

Asked for by the owner on 2026-12-25: enter picks and bans, see the draft win chance, and get suggestions. This changes the earlier "after the game only" goal above.
It is a planning tool for between games: the team types champions in by hand. It reads nothing from the game client, looks up no opponents and gives nothing once
a game has started. Riot's rules don't mention pick suggestions, but they forbid tools that decide for players and say to offer several choices, so it always
lists several.

**The percentage, rule fixed on 2026-12-25 before running it.** Champion strength has passed its test, and role, damage mix and front line passed one by one.
Whether the three still add something on top of champion strength has not been tested. So:
- Use the oldest 16,600 ranked games only, in five blocks by date, each predicted from the other four. The newest 4,000 were already used once and stay out of it.
- The three checks join the percentage if they lower the error of champion strength alone, with the whole 95% range below zero. If not, they are shown as warnings only.
- The percentage is shown only if it is honest: ten groups by predicted chance, average miss no larger than a perfect model shows 95% of the time.
- Known weakness: the three checks were first picked on these same games, which leans a little in their favour.
- The numbers in the tool are then fitted on all 20,600 games. The real check is on games played after today.

**First try, 2026-12-25: failed.** The three checks do add to champion strength (error 0.6839 against 0.6855, range -0.0025 to -0.0007). But the percentage missed by
1.38 points on average, just over the 1.37 a perfect model stays under. It was too sure of itself: drafts it called 56% won 52%. Looking into the same games,
the gaps between drafts should count about 0.82 times as much.

**Second try, rule fixed on 2026-12-25 before running it.** Everything except the side is multiplied by one number, learned from the five blocks of the oldest 16,600
games. Then it is checked once on the newest 4,000. Those games were used once before, for champion strength and for each check alone, but never for this percentage.
It is shown only if it beats side alone with the whole range below zero, and the average miss is within what a perfect model shows 95% of the time. With fewer games that
mark is easier to meet than the first one, so the page says this passed on a second try. If it fails, the draft room gets suggestions without a percentage.

**Second try, 2026-12-25: passed.** Average miss 1.6 points (a perfect model stays under 2.8), and it beats side alone (error 0.6819 against 0.6890, range -0.0102 to
-0.0039). It names the winner 56% of the time, and most drafts fall between 37% and 54% for blue.

**Our mastery in the percentage, rule fixed on 2026-12-26 before running it.** Experience passed its own test the same day, with both teams' mastery known. In the draft room the
other team's is unknown and is not looked up, so it counts as usual for our rank. That is a different sum, so the new percentage gets its own check:
- Each of the 3,377 drafts is seen from both sides, using only that side's mastery. The draft part comes from ranked games before the first of them. What mastery is worth is learned in
  five blocks by date, each checked on the one left out. Account level is held level while learning and is not used in the percentage.
- Only the team's average is used, by role. The least experienced player is left out: it had almost no weight, and the comfort check did not pass.
- It is used if the error is lower than today's percentage on the same games, and the ten groups miss by no more than a perfect model shows 95% of the time (one side per game). The
  range of the difference is reported but doesn't decide, because whether mastery matters was already tested.
- Known weakness: these are the same games that showed mastery matters. The real check is on games played after today.
- If it fails, the percentage stays as it is.

**Result, 2026-12-26: passed, narrowly.** Error 0.6819 against 0.6836 (range -0.0036 to +0.0003), average miss 3.03 points (a perfect model stays under 3.05). Our mastery is now in the percentage.

**Suggestions.** Picks: champions the chosen player has 10,000 or more mastery points on, in a role that holds 5% or more of that champion's games, with the ones they
know well (50,000 points or more) first, then by win rate. Green marks those, and red marks a pick under 10,000. Arrows add the two up: high mastery and a win rate of 51% or
more count one up each, mastery under 10,000 and 49% or less count one down each, and a dash means neither or one of each. All cut-offs are our choice, not findings. (Changed twice on
2026-12-25. The first version sorted by win chance alone, which put strong champions a player barely knew above their mains, and the owner said that cost a game.) Experience sets the order, and since 2026-12-26 it is in the percentage too. Since 2026-12-27 the order within each group is
win rate plus team fit: how likely the finished team is to have no tank or nearly all one damage type, times what those checks cost in the percentage. Open roles count as what people near
our rank usually play there, picked independently, which overstates the risk a little (15% end up one damage type this way, 10% in real games). A remark needs a change in risk of 15 points,
or a finished team. The percentage itself doesn't use this. The checks passed their tests; this order has not been tested by itself. Their picks don't change it. Bans: how much stronger than the usual pick a champion is in the roles the
other team still has open, times how often it is picked there. Lane matchups and bans of someone's best champion are left out: neither predicted anything here or in
the pro project.

## Three helpers around the draft (2026-12-28)

None of them changes the percentage or the order of the suggestions, and none is a finding.

- **Own record.** Next to a suggested pick: that player's wins and losses on the champion in our games with the stack. A fact, never a reason to move a pick, because a handful of games says little.
- **Best single change.** Once all ten picks are in and champion select is over: the one champion swap that adds the most to the win chance, in the same role, only to a champion that player has 10,000 or more
  mastery points on, and not one already picked or banned. Under 2 points it says that no single change would have mattered much. It names the role, not the player. It is the most out of many tries, so it leans high.
- **Tonight's lineup.** Pick who is on, and everyone gets the role where the five together are closest to what they usually play with the stack: the highest product of each player's share of games in their role, with half a game
  added to every role. Wins are not used, so it never says who is better at a role.

## Our drafts across all games (2026-12-28)

Rule written before any count was seen (`drafts.py`). For each check that passed its test: how many of our drafts had the problem, next to how often teams near our rank have it.
- **Marked worse or better** only if a team with the usual rate would be at least that far off less than 1.7% of the time (exact binomial, one side, 5% shared by three checks). Otherwise it counts as about usual.
- **What it goes with** is the check's weight from the 20,600 ranked games, in points of win chance. Our own win rate with and without the problem is not shown: a few dozen games can't tell.
- **New champions:** in how many games someone had under 10,000 mastery points on their champion. No usual number is saved for this, so it is a count and is not judged.
- Our games share the same few players and favourite champions, so they are less independent than the sum assumes, and a mark is a little too easy to get.

## Do pro games know something about our drafts?

Asked for by the owner on 2026-12-27: give pro data more weight in the draft, because pros are our baseline. Rule fixed the same day, before running it (`pro_picks.py`).

- **Pro numbers, from the 2026 games of the major leagues and international events:** how strong a champion is, with team strength and side held level, and how often it is picked or banned (log scale).
- **The question:** on the 20,600 ranked flex games, do those two numbers together lower the error of today's percentage (side, champion strength, the three checks)? They sit under champion strength,
  so where our rank has few games of a champion, the pro numbers count more. Five blocks by date, each predicted from the other four. Pro games are never the ones predicted.
- **Pass:** the error is lower with the whole 95% range below zero. Then the pro numbers join champion strength in the suggestions, with the weight learned here, and the percentage gets its own check later.
- **If it fails:** pro numbers may be shown next to a champion as a fact, but they don't move the order or the percentage. Each number alone is reported and decides nothing.
- Known weakness: pro teams play around champions in ways five Gold players don't, and the pro year covers more patches than our games.

**Result, 2026-12-27: failed.** The error did not move (0.68313 both ways, range -0.00007 to +0.00008). Both weights came out slightly negative in all five blocks. Pro numbers stay out of the order and the percentage.

## More drafts (asked for by the owner on 2026-12-27)

With 20,600 games a pair of champions was on the same team about 28 times on average, far too few to say whether two champions fit together. `collect_more.py` gathers drafts only: one call a game, from
North America, Europe West and Korea at once, Gold to Emerald, the two newest patches. Riot counts calls by region, and leaving our own server out keeps the page's automatic refresh working.

- **Aim:** 100,000 drafts. Saved: patch, rank, region, champions, bans, damage by type, length and result. No names or player ids are saved with a game.
- **Used for:** champion strength again, then team types and pairs. The rule for that test is written here before any of these games are looked at.
- **Known weakness:** other regions may play differently. So any test is judged on games from our own server, which are never used to learn in the same step.

- **Extended to Challenger** (asked for by the owner on 2026-12-27, about 7,000 drafts in, none analysed yet): players are now read evenly from Gold, Platinum, Emerald, Diamond, Master, Grandmaster
  and Challenger, until the short top lists run out. The aim stays 100,000, so fewer of them are Gold to Emerald than first planned. The test below keeps its rule: all ranks teach together, and it is still
  judged only on our own server's Gold to Emerald games, so high-rank habits that don't carry over to our level can't pass. The power check drew its drafts from Gold to Emerald, so it may be optimistic for this mix.

## Team types, pairs and counters

Asked for by the owner on 2026-12-27. Rule written the same day, while the new games were still downloading and before any of them were looked at (`combos.py`).

Champion strength is a sum, one number per champion, so it can't say that two champions are worth more together or that one kind of team beats another. Three questions, each asked once:
- **Types.** Each champion gets four plain facts: how many abilities stop someone, whether it attacks from range, whether Riot calls it a tank, and whether it does better in long games than
  short ones (learned from the new games). A team is the sum. Tested: every product of two facts inside a team, and every pairing of one fact on our team against another on theirs.
- **Pairs.** Every two champions on the same team, whatever their roles.
- **Counters.** Every two champions facing each other in a role. This failed before on 20,600 games, so this is a second try with about five times as many.

How it is judged:
- All of it is learned from the new games, on top of champion strength in those games. How careful to be with small samples is chosen inside the new games.
- Then each answer becomes one number per draft. It is added to today's percentage on the 20,600 games from our own server, in five blocks by date. Those games teach nothing except how much that number counts.
- **Pass:** the error is lower with the whole range below zero, and more of the number means more wins. The range is widened for three questions.
- What passes joins the suggestions with its reason. The percentage then gets its own check for honesty. What fails is left out and said so.
- Runs once, when the download is finished or stopped, on at least 50,000 new games.
- **What it can find** (made-up winners on our real drafts, one try each): pairs worth about 1.2 points of win chance passed with 50,000 new games (barely) and with 100,000. With no effect, nothing passed.

**Result, 2026-12-29: all three failed**, on 100,112 new games. Error today: 0.68313.

| Question | Change in error | Range |
|---|---|---|
| Types | -0.00003 | -0.00028 to +0.00021 |
| Pairs | -0.00015 | -0.00049 to +0.00019 |
| Counters | -0.00021 | -0.00058 to +0.00015 |

All three leaned the right way in every block, so something small may be there, but none could be told from luck. The share of winners named right stayed at 55.6%.
Nothing joins the suggestions or the percentage.

## Steps

1. Save our mastery at every pull, starting now, because it can't be recovered later.
2. Let the current run finish. Test champions and the draft checks on it: the oldest 16,000 to learn, the newest 4,000 to check.
3. Collect the games with mastery (3,377), then test champion experience.
4. Add what passed to the report.
