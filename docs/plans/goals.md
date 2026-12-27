# Plan: one goal each

Written 2026-12-27, before anyone picked a goal. The owner asked for more that helps each player improve and answer for it.
In the last 60 games each regular got 6 to 8 different tips in 10 games, and a tip came back the next game about as often as in random order. That is too scattered to practise.

**What it does.** A player picks one goal. Each new game marks it hit or missed. Their goal comes first in every review.

**Which goals are offered.** Up to three, the ones where the player is furthest behind the average pro in their role: CS at 15 (not for supports), deaths before 15, times caught alone,
there before dragons and Barons, and control wards. Things that mostly depend on the rest of the team are left out.

**How hard.** The line is the one the player reached closest to 4 in 10 times over their newest 30 games in their main role. If no line falls between 2 in 10 and 5.5 in 10, the goal is not offered.
They need at least 15 games in the role.

**Counting**
- Only finished games in that role count. A game too short to measure the goal is skipped.
- The line and the old rate are saved when the goal is picked, and don't move.
- While the team's practice loop is running, new goals wait until it ends, so they don't blur its result.
- After 10 games: 7 or more hit, raise it. 4 to 6, keep it. 3 or fewer, make it easier or pick another.

**Luck.** 10 games are few. The page only says the player clearly got better when chance alone would do as well less than 5% of the time (Fisher's exact test, one side).
Otherwise it says it could be luck. A hit goal is not proof that it wins games, and a better rate is not proof that practice is why.

**Fair to people**
- A player's goal is shown only after they agree, because the whole team sees it. It starts with the owner's.
- Everyone is compared with their own past games. Goals are never put in order of who does best.
- Names, goals and results stay in `data/goals.json`, which git ignores.
