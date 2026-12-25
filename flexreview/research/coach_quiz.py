"""Check E of docs/plans/decision_coach.md: 20 pairs of plays from our newest three games. A person says which play of each pair cost us more, without seeing prices.

The page and the coach's own answers go in reports/private/. Don't open the answers first.

Run:  .venv/Scripts/python.exe -m flexreview.research.coach_quiz               makes the page
      .venv/Scripts/python.exe -m flexreview.research.coach_quiz score ABBA..  compares 20 answers with the coach (S = can't say)
"""

from __future__ import annotations

import html
import json
import random
import sys

from flexreview.moments import clock
from flexreview.paths import ROOT
from flexreview.research.coach import KINDS, MODEL, RESULT, P, chance, plays
from flexreview.research.prices import SMALLEST, price_plays
from flexreview.timeline import read

PAGE, KEY = ROOT / "reports" / "private" / "coach_quiz.html", ROOT / "reports" / "private" / "coach_quiz_key.json"
SPLIT = (7, 7, 6)
NAMES = {"first tower": "They took the first tower", "other tower": "They took a tower", "inhibitor": "They took an inhibitor", "dragon": "They took a dragon", "Void Grubs": "They killed a Void Grub"}


def priced(result: dict) -> set[str]:
    """Kinds of play that passed on both sides. Elder Dragon had too few games where the taker stayed behind, so it gets no price."""
    return {k for k in KINDS if (c := result["network"]["C"].get(k)) and c["pass"] and len(c["off"]) == 2}


def costs(g: dict, model: dict, allowed: set[str]) -> list[dict]:
    """Everything that cost our team win chance: what it was, the state of the game just before, and its price."""
    us = 0 if g["info"]["blue"] else 1
    found = [p for p in plays(g) if p[1] in allowed]
    out = []
    for (sec, kind, side, e, before, _), p in zip(found, price_plays(g, lambda x: chance(model, "network", x), allowed)):
        if side == us or p["price"] <= 0:
            continue
        text = f"{g['info']['champs'][e[2] - 1]} died" if kind.startswith("death") else NAMES[kind]
        gold = [sum(q[2] for q in g["frames"][min(int(sec // 60), len(g["frames"]) - 1)][5 * s:5 * s + 5]) for s in (us, 1 - us)]
        kills = [sum(k[0] < sec and (k[2] > 5) == (s == 0) for k in g["kills"]) for s in (us, 1 - us)]
        down = [int(before[:10 * P].reshape(10, P)[5 * s:5 * s + 5, 6].sum()) for s in (us, 1 - us)]
        lead = (gold[0] - gold[1]) / 1000
        state = f"kills {kills[0]} to {kills[1]}, " + (f"{abs(lead):.1f}k gold {'ahead' if lead > 0 else 'behind'}" if abs(lead) >= 0.1 else "gold even")
        out.append({"second": sec, "text": text, "state": state, "dead": f"{down[0]} of us and {down[1]} of them already dead", "price": p["price"]})
    return out


def pairs(found: list[dict], count: int, rng: random.Random) -> list[list[dict]]:
    """Random pairs whose prices differ enough to have an answer. No play is used twice."""
    left, out = found[:], []
    rng.shuffle(left)
    while left and len(out) < count:
        a = left.pop()
        b = next((x for x in left if abs(x["price"] - a["price"]) >= SMALLEST), None)
        if b:
            left.remove(b)
            out.append(rng.sample([a, b], 2))
    return out


def page(games: list[tuple[str, list[list[dict]]]]) -> str:
    n, body = 0, []
    for title, ps in games:
        body.append(f"<h2>{html.escape(title)}</h2>")
        for pair in ps:
            n += 1
            rows = "".join(f'<label><input type="radio" name="q{n}" value="{v}"><span><b>{clock(x["second"])}, {html.escape(x["text"])}</b><br>Before it: {x["state"]}, {x["dead"]}</span></label>' for v, x in zip("AB", pair))
            body.append(f'<fieldset><legend>{n}. Which cost us more?</legend>{rows}<label><input type="radio" name="q{n}" value="S"><span>Can\'t say</span></label></fieldset>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Which cost us more?</title><style>
body{{margin:0 auto;max-width:720px;padding:24px 16px 120px;background:#000;color:#fff;font:16px/1.5 Bahnschrift,"DIN Alternate",Arial,sans-serif}}h1{{font-size:36px;margin:0}}h2{{margin:40px 0 12px}}
fieldset{{border:1px solid #444;margin:0 0 16px;padding:8px 16px 12px}}legend{{padding:0 8px;color:#b5b5b5}}label{{display:flex;gap:12px;padding:10px 0;min-height:24px;cursor:pointer}}input{{width:20px;height:20px;flex:none;accent-color:#4c7dff}}
span{{color:#b5b5b5}}b{{color:#fff}}label:has(:checked){{background:#1c1c1c;outline:8px solid #1c1c1c}}footer{{position:fixed;inset:auto 0 0;background:#fff;color:#000;padding:12px 16px;display:flex;gap:16px;align-items:center;justify-content:center;flex-wrap:wrap}}
button{{font:inherit;background:#000;color:#fff;border:0;padding:10px 20px;min-height:44px;cursor:pointer}}button:disabled{{background:#999;cursor:default}}output{{font-family:Consolas,monospace;user-select:all}}</style></head><body>
<h1>Which cost us more?</h1><p>{n} pairs of plays from our newest three games. Pick the one you think hurt our chance to win more. Go with your judgement, there is no pass mark. Then copy your answers into the chat.</p>
{"".join(body)}<footer><output id="o">0 of {n} answered</output><button id="c" disabled>Copy answers</button></footer><script>
const n={n},o=document.getElementById("o"),c=document.getElementById("c"),a=()=>Array.from({{length:n}},(_,i)=>(document.querySelector(`[name=q${{i+1}}]:checked`)||{{value:"-"}}).value).join("");
document.addEventListener("change",()=>{{const s=a(),d=n-(s.match(/-/g)||[]).length;c.disabled=d<n;o.textContent=d<n?`${{d}} of ${{n}} answered`:s}});
c.onclick=async()=>{{try{{await navigator.clipboard.writeText(a());c.textContent="Copied"}}catch{{getSelection().selectAllChildren(o);c.textContent="Selected, press Ctrl+C"}}}};
</script></body></html>"""


def score(answers: str, key: list[dict]) -> str:
    if len(answers) != len(key) or set(answers) - set("ABS"):
        raise SystemExit(f"Needs {len(key)} letters, each A, B or S.")
    said = [(a, k) for a, k in zip(answers, key) if a != "S"]
    lines = [f"{n}. you {a}, coach {k['more']} (A {k['A']:.0f}, B {k['B']:.0f})" for n, (a, k) in enumerate(zip(answers, key), 1) if a not in ("S", k["more"])]
    return "\n".join([f"Agreed on {sum(a == k['more'] for a, k in said)} of {len(said)}, {len(key) - len(said)} not answered.", *lines])


def main() -> None:
    if sys.argv[1:2] == ["score"]:
        print(score(sys.argv[2].upper(), json.loads(KEY.read_text(encoding="utf-8"))))
        return
    import torch

    if KEY.exists():
        raise SystemExit(f"The page has already been made: {PAGE}")
    torch.set_num_threads(2)
    model, allowed = torch.load(MODEL, weights_only=False), priced(json.loads(RESULT.read_text(encoding="utf-8")))
    newest = sorted((read(f) for f in (ROOT / "data" / "stack").glob("*.json.gz")), key=lambda g: g["info"]["date"])[-len(SPLIT):][::-1]
    rng, games, key = random.Random(20261224), [], []
    for g, count in zip(newest, SPLIT):
        ps = pairs(costs(g, model, allowed), count, rng)
        i = g["info"]
        games.append((f"{'Win' if i['win'] else 'Loss'}, {i['minutes']:.0f} min: {', '.join(i['champs'][:5] if i['blue'] else i['champs'][5:])}", ps))
        key += [{"A": a["price"], "B": b["price"], "more": "A" if a["price"] > b["price"] else "B"} for a, b in ps]
    PAGE.write_text(page(games), encoding="utf-8")
    KEY.write_text(json.dumps(key), encoding="utf-8")
    print(f"wrote {PAGE} ({len(key)} pairs)")


if __name__ == "__main__":
    main()
