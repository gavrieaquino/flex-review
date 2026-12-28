# Plan: our own goals

Written 2026-12-27, before anyone picked a goal. The owner asked for more that helps each player improve and answer for it.
In the last 60 games each regular got 6 to 8 different tips in 10 games, and a tip came back the next game about as often as in random order. That is too scattered to practise.

**Changed on 27 December, before any game had counted.** The owner asked for three goals at once: early deaths, CS at 15 and control wards. So a player can now have up to three, each of a different kind.
One can be stopped, and its past results stay. With three goals, luck alone would make one of them look clearly better up to about 15% of the time (3 x 5%). So the 5% is now shared:
each goal must beat 1.7%, however many the player runs. In 10 games that takes 9 hits from 12 in 30 before, and all 10 from 15 in 30.
Practising three things at once also splits attention, and the goals can pull against each other, for example farming more and dying less.

**What it does.** A player picks one goal, or up to three. Each new game marks it hit or missed. Their goal comes first in every review.

**Which goals are offered.** Up to three, the ones where the player is furthest behind the average pro in their role: CS at 15 (not for supports), deaths before 15, times caught alone,
there before dragons and Barons, and control wards. Things that mostly depend on the rest of the team are left out.

**How hard.** The line is the one the player reached closest to 4 in 10 times over their newest 30 games in their main role. If no line falls between 2 in 10 and 5.5 in 10, the goal is not offered.
They need at least 15 games in the role.

**Counting**
- Only finished games in that role count. A game too short to measure the goal is skipped.
- The line and the old rate are saved when the goal is picked, and don't move.
- While the team's practice loop is running, new goals wait until it ends, so they don't blur its result.
- After 10 games: 7 or more hit, raise it. 4 to 6, keep it. 3 or fewer, make it easier or pick another.

**Luck.** 10 games are few. The page only says the player clearly got better when chance alone would do as well less than 1.7% of the time (Fisher's exact test, one side, 5% shared by three goals).
Otherwise it says it could be luck. A hit goal is not proof that it wins games, and a better rate is not proof that practice is why.

**Fair to people**
- A player's goal is shown only after they agree, because the whole team sees it. It starts with the owner's.
- Everyone is compared with their own past games. Goals are never put in order of who does best.
- Names, goals and results stay in `data/goals.json`, which git ignores.

**Arrows once a goal counts (2026-12-28).** Until then the arrow is the gap to the average pro. After that it compares the share of games hit with the player's own share before, and only from 4 games on. Within 10 points
is about level. It used to keep the pro gap, so one hit out of one game was shown in red.
