# Farm: when does taking more of it help?

Asked by the owner on 25 December 2026, after a game where they were very ahead on Kayle but had taken a lot of the team's farm.
Written and committed before any result was seen. Associations, not causes. For review after a game.

## The question for the 20,600 nearby-rank games

With the team's position the same, does it go with winning when one player holds more of the team's farm than usual?

- **Moment:** minute 20. Games that end before minute 21 are left out.
- **Farm share:** a player's CS out of the team's CS, minus the usual share for that champion in that role. With fewer than 50 games of the champion there, the role's average is used.
  Usual shares come from other games: the games are cut into five parts by date, and each part uses the other four.
- **The team's position held level:** gold, XP, towers, dragons and recent Baron for both teams (the inputs of the win chance), and the side played.
- **Five questions, each in its own model:** extra farm share for the top laner, jungler, mid laner and bot laner, and for whoever on the team usually deals the most damage on their champion.
- **Pass:** the range that five questions share for 95% leaves out zero, and the older and newer half of the games point the same way.
- Reported as points of win chance for 5 more percentage points of the team's farm, in a level game.
- These games were used before for other questions. None of those looked at farm share.

**Fix on 27 December, before any answer was seen.** The first run gave "not a number" for all five questions. No one can have killed Baron by minute 20, so that column is zero in every game,
and the code divided by its spread. Such a column is now left unscaled, which changes nothing else. The questions, games and pass rule are the same, and the test is run again.

## What our own games show, without judging

For the top laner, jungler, mid laner and bot laner in each game:

- **Extra farm:** their CS minus the usual CS for that champion, role and minute, in the nearby-rank games.
- **From team mates or not:** the same sum for the other three. If one is at least 20 over and the others are at least 20 under together, the page says the extra farm came at the team mates' cost.
  If the others are not under, it says it was extra for the team. It can't see who last hit which wave, so this is a sum, not proof.
- **Damage for the gold:** damage to champions per gold, as a place among games on the same champion and role (0 to 100). Under 33 is low, over 67 is high. At least 50 games are needed.
  It misses damage to towers, peeling and tanking, and the page says so.
