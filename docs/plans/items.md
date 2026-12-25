# Plan: general item rules

Written 2026-12-24, before any results. The owner approved the rule list the same day, so it no longer changes. Code: `flexreview/research/items.py`.

**Goal.** Find out which general item choices go with a better next five minutes, for review after a game. Results are associations, not causes. They are always
shown as options with their range, never as one answer. No live help and no builds for single champions.

## The rules

Everything in a situation is known when the shop opens. "Usual" damage and healing are a champion's averages over the older games, never what it did in this game.
Two options are compared in each rule. Buys that fit neither are left out.

| Rule | Who and when | First option | Second option |
|---|---|---|---|
| 1. Armour | Tanks and fighters finishing an item. Their opponents' usual damage is in the most physical quarter of teams (63% or more) | Has armour, no magic resistance | Has health or magic resistance, no armour |
| 2. Magic resistance | Tanks and fighters finishing an item. Opponents in the most magic quarter (55% or more) | Has magic resistance, no armour | Has health or armour, no magic resistance |
| 3. Resistance boots | Anyone finishing their first boots into a team from rule 1 or 2 | Armour boots into physical, magic resistance boots into magic | Any other finished boots |
| 4. Anti-heal | Anyone, on a visit that finishes no item. Opponents in the top quarter for usual healing, and nobody on our team holds anti-heal | A part that cuts healing | Another part for 700 to 1,300 gold |
| 5. Armour penetration | Champions with 60% or more physical damage, not tanks, finishing a second or later item. The five opponents hold 150 or more armour from items | Has % armour penetration | Has attack damage, no % armour penetration |
| 6. Defence when ahead | Marksmen, mages and assassins outside support, 1,000 gold or more over their lane opponent, finishing a second or later item | Has armour or magic resistance | Has neither |
| 7. Boots first | Anyone holding basic boots, before 15 minutes and before their first finished item | Finishes boots | Buys a part for 700 to 1,300 gold |
| 8. Control wards | Supports from 10 minutes on, on a visit with a buy of 250 gold or more | Buys a control ward | Doesn't |

- **Item groups** come from Riot's Data Dragon files for the patch each game was played on (stats, tags, price and text). A finished item costs 2,000 gold or more
  and isn't boots. Black Cleaver and Terminus shred armour another way, so rule 5 leaves them out. Items with both armour and magic resistance are left out of rules 1 and 2.
- **Champion classes** are Riot's first class tag.
- **One shop visit** is every buy with no gap over 30 seconds. Undone buys are removed. Visits that finish two items are left out of rules 1, 2, 5 and 6.
- **Check on what was held:** rebuilding each player's items from the purchases matched the final finished items for 96% of players. The largest mismatches are items that
  change into another item once charged.

## Counts and the smallest effect we could see

From 15,930 games with the results removed, scaled to the 16,000 learning games. "Detectable" is the true effect, in points of win chance, that passes the whole test 80% of the time.

| Rule | First option | Second option | Ended within five minutes | Detectable |
|---|---|---|---|---|
| Armour | 12,638 | 15,810 | 26% | 1.5 |
| Magic resistance | 5,607 | 22,806 | 25% | 1.6 |
| Resistance boots | 18,831 | 57,228 | 6% | 0.9 |
| Anti-heal | 4,584 | 109,112 | 10% | 1.4 |
| Armour penetration | 8,992 | 31,895 | 47% | 1.4 |
| Defence when ahead | 10,517 | 59,028 | 31% | 1.3 |
| Boots first | 22,794 | 54,334 | 1% | 0.7 |
| Control wards | 78,701 | 186,057 | 20% | 0.4 |
| *Dropped:* magic penetration into 100 or more magic resistance | 1,658 | 12,598 | 45% | 3.3 |
| *Dropped:* defence when 1,000 gold behind | 4,651 | 38,220 | 37% | 2.1 |

The two dropped rules can't reliably show an effect of 2 points. The other eight can.

**How this was counted without results.** Who won is deleted as each game is read. The win chance comes from the pro formula. A game that ends inside the window gets a coin flip at
its last win chance. Each game's moves are then given a random sign, which removes any effect but keeps the noise. The refitted model may move more or less than the pro
formula, so the detectable effects are estimates.

## The measure

**Win probability added:** the buyer's win chance five minutes after the shop visit starts, minus just before it.

- **Why five minutes.** Long enough to walk back and take part in a fight, short enough that most games are still going. Gold and XP arrive once a minute, so a whole number of minutes
  keeps the numbers equally old at both ends.
- **The win-chance model** is the simple one from `coach.py`, refitted on the older games. It sees the lead, not items. Each fifth of the older games is judged by a model that
  saw only the other four. The newest games are judged by a model from all the older ones. So no game judges itself.
- **A game that ends inside the window** counts with its result: 100% or 0%. Dropping it would hide the biggest swings.

**Teams that are ahead buy more.** Four things handle or check this:
1. The measure starts from the win chance at the buy, so a lead a team already has earns nothing.
2. Buys are only compared inside the same role, minute band, gold lead band and win-chance band, and with each champion's own average taken out.
3. Inside a band, what is left is adjusted for: win chance, how it moved over the last five minutes, own gold, gold lead, finished items and the minute.
4. The check: a made-up set of games where only being ahead decides who buys armour. A win-rate table is fooled by 55 points there. This measure gave -0.3 on average over 12 sets, and none passed.

## The test

- **Games:** the newest 20,000 usable ones by date. The oldest 16,000 give the first range, the newest 4,000 check it. The champion, draft and coach tests use the same games for other questions.
- **Range:** 95%, counted by game because buys in one game share its luck, and widened for eight rules (2.73 standard errors).
- **A rule passes** if the older range leaves out zero, and the newest games agree in sign at half the size or more. Either option can turn out better.
- **No rule passes** if the win-chance model is more than 2 points off on average on games it did not learn from.
- **Also reported, not scored:** for rules 1, 2, 4 and 5, the same choice when the situation is absent. If armour looks just as good into any team, the finding is about armour, not about the situation.
- It runs once, after the rule list is approved and `FROZEN` in `items.py` is set to True. It stops if there are fewer than 20,000 usable games.
- The first 450 collected games lack some numbers and don't count, so about 20,450 must be saved.

## What stays biased

- **Skill and habit.** Better players may choose one option more often, and the lead doesn't show all of that.
- **Champion.** Only a champion's average is taken out. A pick that suits both the item and this game's teams is not separated.
- **Plans.** A team about to fight for Baron may buy differently, and the fight then gets counted.
- **What the lead hides.** Who holds the gold, unspent gold and who is strong on the other team are not in the model. Anti-heal may be bought because a healer is already winning fights.
- **Which buys exist.** Finishing an item means the game lasted that long and the player could afford it. A finding holds only for buys like that.
- **Mixed choices.** Someone who takes the second option may buy the first a minute later, which shrinks the gap. Teammates often choose alike, which can stretch it.
- **Short view.** Five minutes misses items that pay off later. That may matter most for boots first and defence when ahead.
- **Size.** The size describes games where both options are really chosen, mostly close ones. Trust the sign and range more than the exact number.

## If something passes

The report may say, after a game: "Into a mostly physical team, finished armour items went with X points more over the next five minutes than health or magic resistance items (range, number of buys)."
It then lists options from both groups. A rule that fails is left out, not replaced with an opinion.

## Running it

```
.venv/Scripts/python.exe -m flexreview.research.items power     # counts and detectable effects, without results
.venv/Scripts/python.exe -m flexreview.research.items test      # the real run, once
```

About 4 minutes and 1 GB for 20,000 games, going by a timed run on 15,880 games with coin flips as results (3 minutes, 0.8 GB).
