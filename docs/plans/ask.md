# Plan: a question box for our own games

Written 2026-12-26. The owner asked for a chatbot on the page. The feasibility check on 25 December found that code should do the counting and that a version without AI covers most questions,
so that comes first. It is the Ask page, made by `flexreview/ask.js`.

**What it does.** You type a question and it is answered from the data already on the page: records by player, champion, opponent, side, length and date; the last game; why we lose;
where we die; leads, dragon and Baron; each player's numbers next to pros; what to work on; and which pro to look up. A short follow-up such as "and on Jax?" carries on from the last question.

**Rules**
- It only counts. A question it doesn't know gets "I can't answer that one", never a guess. A name it doesn't recognise is said out loud, so the answer is never about something else unnoticed.
- Findings are associations, not causes, and the answers say so. Under 20 games it says that is too few. For a win rate with more, it says whether the gap could be luck.
- No rankings of us against each other. "Who is the worst?" gets the reason why, and an offer to compare each player with pros in their own role.
- Finished games only. No help during a game and no looking up opponents, as Riot forbids both. Picks and bans go to the draft room, which shows several choices.
- Private: the question never leaves the page. "I" needs to know who is asking, so that name is kept in the browser on that device.

**Later, only if the owner wants it:** an AI that turns freer questions into the ones above and leaves the counting to this code. It needs the friends' OK, as their game data would go to a company,
an updated project description for Riot, and either Cloudflare's free daily amount or about $1.50 a month.
