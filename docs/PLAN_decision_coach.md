# Plan: decision coach

Written 2026-12-23, before any results. Approved by the owner the same day. Built in `coach.py`; not trained yet.

**Goal.** Put a price on each play in a game, in win chance, so the stack sees which plays cost the most and which kinds of play
keep costing them. After the game only.

## What can be priced

| Play | Price goes to |
|---|---|
| A death | The player who died |
| A kill | Shared equally by the killer and assisters |
| Tower, inhibitor, dragon, Elder Dragon, Void Grubs, Herald, Baron | The team |

A price is the win chance just after the play minus just before it. Being dead, and the gold paid, count at once. What the other team
usually does next is in the price too, because the model learns what tends to follow. What they actually did next is its own play.

**Not possible.** Positions come once a minute, so a roam, a recall or a missed wave has no price unless it ends in one of the plays
above. The coach also cannot say what a different choice would have done. Earlier we gave "this roam gained 4%" as an example. That was wrong.

## The two models

Both see the same moment: the lead in gold and XP, towers, inhibitors, dragons, Baron, Elder, who is dead and for how long, and the clock.
Both give the opposite answer when the teams swap.

1. **Simple model.** The formula we use now, refit on Gold to Emerald games, with the clock added. This is the one to beat.
2. **Neural network.** Two small layers, and it also sees each player's role, gold, XP, CS and position. It can learn that the same lead means
   different things at different times or for different roles. Five are trained from different starts and averaged.

Champions stay out until the separate champion test passes. No names or player ids are used.

## Which games

| Games, by date | Use |
|---|---|
| Oldest 14,000 | Learning |
| Next 2,000 | Choosing size and when to stop |
| Newest 4,000 | One final check, opened once |

About 640,000 minutes of play sounds like a lot, but each game has one result, so the real sample is 20,000. The champion and item tests also
use the newest 4,000, for different questions. The games come from two patches, so this checks later games more than later patches.

## The test, fixed now

**A. Better predictions.** On the newest 4,000 games the network's error (log loss, averaged within each game first) must be lower than the
simple model's, with the whole 95% range below zero, resampling whole games. For scale: on 450 games the gold lead alone scored 0.471 and
the simple model 0.462. If the two models differ from game to game as much as those did, 4,000 games can reliably show a gap of about 0.004.

**B. Honest percentages.** In ten equal groups, the average distance between the stated and real win rate must be 2 points or less, both at
whole minutes and at random moments. Prices are read at random moments, when the numbers can be up to a minute old.

**C. Honest prices.** This matters most for a coach. For each kind of play (deaths before 15, deaths after 15, first towers, other towers,
inhibitors, dragon, Elder Dragon, Void Grubs, Herald, Baron), the win chance just after it must match the real win rate within 3 points,
separately for teams it leaves ahead and teams it leaves behind (each needs 100 plays). A kind that fails gets no price.
For rare plays the mark is what a perfect model stays within 95% of the time, if that is more than 3 points. (Changed on 2026-12-24 with the owner's approval, before any
result. With about 460 Elder Dragons, a perfect model misses 3 points a quarter of the time.)

*Changed the same evening, before any ranked result was seen, and approved by the owner.* C first also asked for a match just before the play. That was a mistake: picking
moments because a play follows uses the future. In a simulated game with known odds, a perfect model was 5 points off before and 0 after. Teams
that are ahead also take most Barons and towers, so judging by who was ahead does not repair it. Splitting ahead from behind is new and
stricter: without it, a model far too sure of itself passed because its errors cancelled.

| Result | What we do |
|---|---|
| Network passes A, B and C | Use the network |
| Network fails A or B, simple model passes B and C | Use the simple model. The coach still works, without a neural network |
| Neither passes B and C | No prices. The reports stay as they are |

**D. Our own games.** Run it on the stack's 104 games and report how well it fits. That is too few to pass or fail anything, but a clear
misfit stops the release.

**E. A person agrees.** From three of our games, 20 pairs of plays without prices. The owner, and ideally a much higher-ranked player, picks the
one that cost more. This is reported, not scored. If a higher-ranked player disagrees with most, we stop and talk, as the project rules say.

If the network narrowly misses A, we may collect more games and test again on new ones only. We do not adjust it and look at the same 4,000 again.

## What the report would show

- **Each player:** their most costly play and their most valuable one, with the time and price.
- **The team:** what each kind of play cost over the game.
- **Team summary:** the kinds of play that cost most per game, over all games. This can suggest the next practice habit. CS at 15 finishes first.

Prices are rounded to whole points, and plays under 2 points are left out. No player totals or rankings: a death often starts with someone
else's mistake, and a sum would hide that. Each page says prices show what usually follows such a play, not what caused the result.

## Steps

1. Finish collecting. Games saved without positions (the first 450) are skipped, so the run now aims for 20,600.
2. Build the moment-by-moment view and both models, with tests on made-up games where the right price is known.
3. Train and choose on the first 16,000. Commit the code and the chosen settings.
4. Open the newest 4,000 once. Write the result in `docs/HISTORY.md`, pass or fail.
5. If something passes, add prices to the reports.

PyTorch, the library that trains the network, was installed on 2026-12-23 with the owner's OK (the version without graphics card support).
