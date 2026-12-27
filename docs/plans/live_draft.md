# Live draft

Asked for by the owner on 2026-12-28. The draft room fills itself in during champion select, in place of a screenshot.

- **How:** `live_draft.py` runs on the owner's PC, reads the current champion select from the League client once a second and serves the team page at an address only that PC can open. The website is unchanged.
- **It only reads.** It never picks, bans or hovers. The draft room keeps showing several options, never one answer.
- **Left out on purpose:** the client's data holds what the other team is hovering before they lock in. We don't count on players being shown that, so only locked picks count.
  Players outside `stack.json` are not looked at, and hidden players are never looked up.
- **Not built:** anything during the game itself. That stays outside this project.

## Riot's rules (read on 2026-12-28)

- The client's local interface isn't officially supported and can change with any patch. Riot asks that its use be registered on the developer portal. The owner does that.
- Tools may highlight decisions and give several choices, may not make the decision, and may not identify hidden players ([general policies](https://developer.riotgames.com/policies/general)).

## Checks

- A real Ranked Flex champion select was recorded in 16 steps (names removed, kept in ignored files) and played back through the page.
