// The question box. It reads a typed question, works the answer out from the page's own data and says so in plain words. There is no AI in it and nothing is sent anywhere:
// a question it doesn't know gets "I can't answer that", never a guess. Rules in docs/plans/ask.md, checks in tests/test_ask.py.
//
// makeAsk(DATA, now)(question, memory) gives {say, lines, note, links: [{text, sub, game | player | habit | page, who, at}], next: [question], pick: [name], source, memory}
function makeAsk(DATA, now = new Date()) {
  const list = x => Array.isArray(x) ? x : [], games = list(DATA.games), players = list(DATA.players), P = DATA.patterns || {};
  const plain = t => String(t).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f'\u2019.]/g, "").replace(/[^a-z0-9%]+/g, " ").trim();
  const cap = t => t.charAt(0).toUpperCase() + t.slice(1), low = t => /^[A-Z]{2}/.test(t) ? t : t.charAt(0).toLowerCase() + t.slice(1);
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many || one + "s"}`, count = n => Number(n).toLocaleString("en");
  const join = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
  const num = v => { const n = parseFloat(String(v).replace(/,/g, "")); return isFinite(n) ? n : null; }, mean = a => a.reduce((x, y) => x + y, 0) / a.length, round = n => Math.abs(n) >= 1000 ? count(Math.round(n)) : String(Math.round(n * 10) / 10);
  const ENOUGH = 20, ROLES = { top: "top", toplane: "top", toplaner: "top", jungle: "jungle", jungler: "jungle", jng: "jungle", jg: "jungle", jgl: "jungle", mid: "mid", middle: "mid", midlaner: "mid",
    bot: "bot", bottom: "bot", adc: "bot", botlane: "bot", sup: "support", supp: "support", support: "support" };
  const SEAT = { top: "top", jungle: "jng", mid: "mid", bot: "bot", support: "sup" }, NUMBERS = { two: 2, three: 3, four: 4, five: 5, ten: 10, twenty: 20 };
  const NICK = { kha: "Kha'Zix", k6: "Kha'Zix", tk: "Tahm Kench", tahm: "Tahm Kench", mf: "Miss Fortune", tf: "Twisted Fate", j4: "Jarvan IV", jarvan: "Jarvan IV", lb: "LeBlanc", asol: "Aurelion Sol", ez: "Ezreal", cait: "Caitlyn",
    kog: "Kog'Maw", rek: "Rek'Sai", trynd: "Tryndamere", vlad: "Vladimir", ww: "Warwick", mundo: "Dr. Mundo", nunu: "Nunu & Willump", yi: "Master Yi", lee: "Lee Sin", xin: "Xin Zhao", morde: "Mordekaiser", malph: "Malphite", kass: "Kassadin",
    kat: "Katarina", naut: "Nautilus", blitz: "Blitzcrank", fiddle: "Fiddlesticks", heca: "Hecarim", gp: "Gangplank", renata: "Renata Glasc", cass: "Cassiopeia", ori: "Orianna", seraph: "Seraphine", volt: "Volibear", voli: "Volibear", aphel: "Aphelios" };

  /* Reading the question */
  const names = new Map();  // plain name -> champion, as the page writes it
  for (const c of [...Object.keys(DATA.faces || {}), ...list(DATA.room && DATA.room.champs).map(c => c.name), ...games.flatMap(g => [...list(g.team).map(p => p.champ), ...list(g.against)])]) if (c) { names.set(plain(c), c); names.set(plain(c).replace(/ /g, ""), c); }
  for (const [k, v] of Object.entries(NICK)) if (names.has(plain(v)) && !names.has(k)) names.set(k, names.get(plain(v)));
  const roster = players.map(p => [plain(p.name), p.name]).filter(p => p[0]);
  const near = (a, b) => {  // one letter wrong, missing, extra, or two swapped
    if (a[0] !== b[0] || Math.abs(a.length - b.length) > 1) return false;
    let i = 0; while (i < a.length && a[i] === b[i]) i++;
    const x = a.slice(i), y = b.slice(i);
    return x.slice(1) === y.slice(1) || x === y.slice(1) || x.slice(1) === y || (x[0] === y[1] && x[1] === y[0] && x.slice(2) === y.slice(2));
  };
  const COMMON = new Set("will shall mastery master there their these those three where which while would could should about after before again against games other first dragon baron record losses losing winning together support bottom middle jungle vision wards control deaths death tower herald gold session streak better worst champion champions players player played plays playing practice pros team teams last long longest short range right left early later never always often times today yesterday month week lane laner close behind ahead throw throws threw leads improve improving wrong doing going being since think great greatest thing things kills killed called means what when with from have does more most many much best good like look find show tell give need want help work well also only just than then them they this that your ours mine very really overall usually average percent rate chance".split(" "));
  const PLAIN = new Set("the our out off how why what who you him her his she he it its one all any each everyone everybody anyone someone somebody nobody blue red side team us we they them me my flex ranked time minute minutes way it's average usual old new next past recent wins being having getting playing dying farming warding losing winning practising practicing cs kda csing ganks ganking scaling teamfights fights objectives towers turrets heralds drakes barons dragons kill kills assists damage tilt tilting map maps lead laning stats stat numbers data comebacks comeback pro stuff something anything everything".split(" "));
  function namesIn(words) {
    const found = [], used = new Set(), take = (i, n, x) => { found.push({ at: i, n, ...x }); for (let k = i; k < i + n; k++) used.add(k); };
    const free = (i, n) => i + n <= words.length && Array.from({ length: n }, (_, k) => i + k).every(k => !used.has(k)), part = (i, n) => words.slice(i, i + n).join(" ");
    for (let n = 3; n; n--) for (let i = 0; i + n <= words.length; i++) {
      if (!free(i, n)) continue;
      const t = part(i, n), bare = t.replace(/s$/, ""), who = roster.find(([k]) => k === t || k === bare);
      // A name made of everyday words, such as "will win", must not catch "how can we win" or "will we win"
      if (who && !(n > 1 && /^(we|they|you|i|to|how|who|which)$/.test(words[i - 1] || ""))) take(i, n, { player: who[1] });
      else if (!who && (names.has(t) || names.has(bare))) take(i, n, { champ: names.get(t) || names.get(bare) });
    }
    words.forEach((w, i) => {
      if (used.has(i) || w.length < 4 || COMMON.has(w) || /^\d+$/.test(w)) return;
      const bare = w.replace(/s$/, ""), who = roster.filter(([k]) => { const s = k.replace(/ /g, ""); return s.startsWith(bare) || (bare.length > 4 && (s.includes(bare) || near(bare, s) || near(bare, s.slice(0, bare.length)) || near(bare, s.slice(0, bare.length - 1)))); });
      if (who.length === 1) return take(i, 1, { player: who[0][1] });
      if (w.length < 5) return;
      const c = new Set([...names].filter(([k]) => near(w, k) || near(bare, k)).map(x => x[1]));
      if (c.size === 1) take(i, 1, { champ: [...c][0] });
    });
    return found.sort((a, b) => a.at - b.at);
  }
  const FOE = /^(against|vs|versus|into|facing|face|enemy|opposing|beat|beating)$/, OURS = /^(with|as|on|playing|play|plays|pick|picked|when|our|my)$/;
  function read(text) {
    const t = plain(text), words = t.split(" "), q = { players: [], champs: [], foes: [] }, found = namesIn(words);
    let foe = false;
    words.forEach((w, i) => {
      if (FOE.test(w)) foe = true; else if (OURS.test(w)) foe = false;
      const x = found.find(y => y.at === i);
      if (!x) return;
      const to = x.player ? q.players : foe ? q.foes : q.champs, v = x.player || x.champ;
      if (!to.includes(v)) to.push(v);
    });
    const taken = new Set(found.map(x => x.at)), own = t.replace(/\b(tell|show|give|let|remind|teach|write|make|sing) me\b/g, "").replace(/\bcan i (see|get|know|have|ask)\b/g, "");
    q.me = /\b(i|me|my|mine|im|ive|myself)\b/.test(own);
    words.forEach((w, i) => { if (ROLES[w] && !taken.has(i) && !/^(game|games|tower|champ|champs|champion|champions|picks?|\d+)$/.test(words[i + 1] || "") && !q.role) q.role = ROLES[w]; });
    const side = t.match(/\b(blue|red)( side)?\b/); if (side) q.side = side[1];
    let m = t.match(/\b(?:last|past|latest|previous|recent) (\d+|two|three|four|five|ten|twenty)\b/); if (m) q.last = NUMBERS[m[1]] || Math.max(1, +m[1]); else if (/\b(recent|recently|lately|these days)\b/.test(t)) q.last = ENOUGH;
    m = t.match(/\b(over|longer than|more than|past|after|under|shorter than|less than|before) (\d+) ?(m|min|mins|minutes?)\b/); if (m) q[/^(under|shorter|less|before)/.test(m[1]) ? "under" : "over"] = +m[2];
    else if (/\b(long|late) games?\b/.test(t)) q.over = 35; else if (/\b(short|quick|fast) games?\b/.test(t)) q.under = 25;
    m = t.match(/\b(today|yesterday|this week|this month)\b/); if (m) q.days = m[1];
    if (/\b(loss|losses|lost|losing|lose|loses)\b/.test(t) && !/\b(win|wins|won|winning|win rate|winrate)\b/.test(t)) q.lost = true;
    // The rules read the question without the names in it, so a player called "will win" doesn't make it about winning
    const gone = new Set(found.flatMap(x => Array.from({ length: x.n }, (_, k) => x.at + k)));
    q.text = words.map((w, i) => gone.has(i) ? "_" : w).join(" ").replace(/_( _)+/g, "_");
    m = q.text.match(/\b(?:does|did|has|about|with|against|vs|versus|into|on|as|for) ([a-z0-9]{3,})\b/);
    if (m && !COMMON.has(m[1]) && !ROLES[m[1]] && !PLAIN.has(m[1])) q.lostName = m[1];
    return q;
  }

  /* Picking what is asked. The first rule that fits is used, so narrow ones come first. */
  const GAME = /\b(last|latest|newest|previous|recent) (flex |ranked )?(game|match|loss|win|one|defeat|victory)\b|\b(this|that) game\b/;
  const RULES = [
    ["iam", (t, q) => /^(i am|im|its|it is|this is|call me|my name is)\b/.test(t) && q.players.length === 1 && t.split(" ").length < 7],
    ["live", t => /\b(scout|scouting|right now|live game|current game|in game|ingame|next opponents?|summoner spells?|flash timer)\b|\b(who|what) are we (against|facing|playing against)\b/.test(t)],
    ["room", t => /\b(should|to|can|could) (we |i |you |they )?(ban|pick|draft|counter|counterpick|first pick|blind)\b|\b(what|who|which)\b.* (ban|counters?)\b|\bdraft (room|help)\b|\bcounters? (to|for)\b/.test(t)],
    ["about", t => /\b(are you|is this|you an?) .*(ai|bot|robot|chatgpt|gpt|human|real)\b|\bhow do you (work|know)\b|\b(where|how).*\b(data|numbers?|answers?)\b.*(from|counted|made|get)|\bwho (made|built) (you|this)\b|^(who|what) are you\b/.test(t)],
    ["chance", t => /\b(what|explain|how)\b.*\b(win chance|the percent|percentage|chance mean)/.test(t)],
    ["mean", t => /\b(what (does|do|is|are)|whats|explain|define|meaning of)\b/.test(t) && (/\b(mean|means|stand for|meaning|explain|define)\b/.test(t) || /^what(s| is| are) (a |an |the )?(cs|kda|vision score|control wards?|mastery)$/.test(t)) && Object.keys(WORDS).some(w => new RegExp(`\\b${w}\\b`).test(t))],
    ["hello", t => /^(hi|hey|hello|yo|sup|help|what can (i|you)\b.*|how does this work|thanks|thank you|thx|ty|ok|okay|cool|nice|lol)( .{0,12})?$/.test(t)],
    ["rank", t => /\b(solo ?q|soloq|solo queue|duo queue|lp|elo|mmr|challenger|diamond|platinum|plat|emerald|gold rank|our rank|climb|ranks?|ranked up|aram|normals?|runes?|items?|builds?|itemi[sz]ation|patch|meta)\b/.test(t)],
    ["future", t => /\b(will|gonna|going to) (we|i|they)\b.*\b(win|lose|beat|reach|climb)\b/.test(t)],
    ["rankus", t => /\b(who|which (player|one|of us)|whos)\b.*\b(worst|best player|best one|better player|carr(y|ies|ied|ying)|ints?|inting|inter|feeds?|feeding|feeder|blame|fault|trolls?|trolling|kick|bench|sucks?|bad|hardstuck|weakest|strongest player)\b|\b(worst|best) player\b|\bwho is (the )?(best|worst|better)$|\bwhose fault\b|\bmvp\b|\bcompare\b/.test(t)],
    ["streak", t => /\bstreaks?\b|\bin a row\b/.test(t) && !/\btilt/.test(t)],
    ["tilt", t => /\btilt(ed|ing|s)?\b|\bafter (a |an |two |we )?(loss|losing|lose|losses)\b/.test(t)],
    ["goal", (t, q) => /\b(goals?|target)\b/.test(t) && (q.me || q.players.length === 1)],
    ["practice", (t, q) => /\b(practi[cs](e|es|ing)|goal|target)\b/.test(t) && !q.players.length && !q.me],
    ["twin", t => /\btwin\b|\bpros?\b.*\b(like me|similar|watch|look up|copy|learn from|study)\b|\b(watch|look up|copy|learn from|study)\b.*\bpros?\b|\bwhich pro\b|\bwhat pro\b|\bplays? (the )?(most )?like\b/.test(t)],
    ["wards", (t, q) => /\bwards?\b|\bwarding\b/.test(t) && /\b(where|pros?|spots?|place|bush|bushes)\b/.test(t) && !/\bhow many\b/.test(t)],
    ["longest", t => /\b(longest|shortest|quickest|fastest)\b/.test(t)],
    ["mostkills", t => /\b(most|highest) kills\b/.test(t)],
    ["session", t => /\bsession\b|\blast night\b|\btonight\b/.test(t)],
    ["game", (t, q) => (GAME.test(t) || /\bwhat happened\b/.test(t)) && !q.last],
    ["comeback", t => /\bcome ?backs?\b|\bfrom behind\b|\bcame back\b/.test(t)],
    ["firsts", t => /\bfirst (dragon|drake|tower|turret|baron|mid tower|blood)\b|\bherald\b|\b(win|wins|won|win rate|winrate|lose|lost)\b.*\b(with|without|get|getting|take|taking|after)\b.*\b(dragon|drake|baron|tower|herald)\b/.test(t)],
    ["totals", (t, q) => /\bhow many (dragons?|drakes?|barons?|towers?|turrets?|kills?)\b/.test(t) && !q.players.length && !q.me],
    ["throws", t => /\bthrow(s|ing|n)?\b|\bthrew\b|\bleads?\b|\bahead\b|\bchok(e|es|ed|ing)\b/.test(t)],
    ["where", t => /\bwhere\b.*\b(die|dies|dying|died|deaths?|caught)\b/.test(t)],
    ["why", (t, q) => /\bwhy\b.*\b(lose|losing|lost|loss|losses|bad)\b|\bhow do we (usually )?lose\b|\bhow (can|do|could|should|to) (we )?(win|improve|get better|climb)\b|\b(main|biggest|top|worst) (reasons?|problems?|issues?|weakness(es)?|habits?|mistakes?)\b/.test(t) && !q.players.length && !q.me && !q.champs.length && !q.foes.length],
    ["setups", t => /\b(dragons?|drakes?|barons?|objectives?|nash(or)?)\b/.test(t)],
    ["duo", t => /\b(duos?|pairs?|line ?ups?|synergy|combos?)\b|\bwho\b.*\b(play|plays|playing|win|wins) (best |better |well |most )?with\b|\bbest with\b/.test(t)],
    ["mastery", t => /\bmastery\b/.test(t)],
    ["stat", t => Boolean(statOf(t))],
    ["whoplays", (t, q) => /\bwho\b.*\b(plays?|mains?|is|goes)\b/.test(t) && Boolean(q.role) && !q.players.length && !q.champs.length],
    ["champs", (t, q) => (/\b(champs?|champions?|picks?|mains?|pool)\b/.test(t) || /\bwhat should\b.*\bplay\b|\bwhat (does|do|did) (_|i|we) (usually )?(play|main)\b|\bwho (should|do|does) .*\b(play|main)\b/.test(t)) && !q.champs.length && !q.foes.length],
    ["good", t => /\b(strengths?|good at|best at|doing (well|right|good)|what .*\bright|better than pros?)\b/.test(t)],
    ["work", (t, q) => ((q.me || q.players.length) && /\b(so|really|too) bad\b/.test(t)) || /\b(work on|working on|improve|get better|better at|wrong|weakness(es)?|bad at|worst at|tips?|advice|mistakes?|struggl(e|es|ing)|fix|focus|practi[cs](e|es|ing)|problems?|issues?)\b/.test(t)],
    ["list", t => /\b(show|list|see|find|which)\b.*\b(games?|match|matches|losses|wins)\b/.test(t)],
    ["record", t => /\b(win ?rates?|wr|records?|wins?|won|winning|lose|loses|losing|lost|loss|losses|how (many|often|much)|percent|%|together|overall|stats?)\b/.test(t)],
    ["record", t => /\bhow (are|have) we\b/.test(t)],
    ["record", (t, q) => Boolean(q.champs.length || q.foes.length || q.side || q.over || q.under || q.last || q.days || q.players.length > 1)],
    ["player", (t, q) => Boolean(q.players.length === 1 || (q.me && /\b(how|doing|about|play|playing|summary|review)\b/.test(t)))]];
  const WORDS = { cs: ["CS is how many minions and jungle camps a player has killed.", "farm"], kda: ["KDA is kills, deaths and assists. As one number, it's kills plus assists for each death."], vision: ["The vision score is Riot's own number for warding and clearing wards.", "vision"], "control wards?": ["Control wards are the pink ones you buy. They find and turn off enemy wards."], mastery: ["Mastery points are what Riot gives for playing a champion, in any mode.", "mastery"], throw: ["A throw is a loss where our win chance was once over 70%.", "throws"], tilt: ["Tilt is playing worse because the last death or game went badly."] };
  function statOf(t) {
    if (/\bkda\b/.test(t)) return "kda";
    if (/\b(cs|farm|farming|minions?|creeps?)\b/.test(t)) return /\b(after|late|later)\b/.test(t) ? "CS a minute after 15" : "CS at 15";
    if (/\bcontrol wards?\b|\bpinks?\b/.test(t)) return "Control wards";
    if (/\bvision\b|\bwards?\b|\bwarding\b/.test(t)) return "Vision a minute";
    if (/\bkill participation\b|\bkp\b|\bin on kills\b|\bkills?\b|\bteam ?fights?\b/.test(t)) return "In on kills";
    if (/\b(die|dies|died|dying|deaths?|int|ints|inting|feed|feeding)\b/.test(t)) return /\b(early|before|lane|laning|first)\b/.test(t) ? "Early deaths" : "Deaths";
    if (/\bgold\b/.test(t)) return "Gold at 15";
    return null;
  }

  const NICE = { "In on kills": "kill participation", "There before dragon or Baron": "time there before dragon or Baron" }, nice = s => NICE[s] || low(s);

  /* Counting */
  const parse = when => new Date(when + " 12:00"), dayStart = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const inDays = (g, days) => { const ago = Math.round((dayStart(now) - dayStart(parse(g.when))) / 864e5), d = parse(g.when); return days === "today" ? ago === 0 : days === "yesterday" ? ago === 1 : days === "this week" ? ago >= 0 && ago < 7 : d.getMonth() === now.getMonth() && d.getFullYear() === now.getFullYear(); };
  const seat = (g, name) => list(g.team).find(p => p.mine !== false && p.name === name);
  function fits(q) {
    let all = games.filter(g => {
      const team = list(g.team), who = q.players.map(n => seat(g, n));
      if (who.some(p => !p)) return false;
      if (q.role && q.players.length === 1 && who[0].role !== q.role) return false;
      // One player and one champion: that player was on it. Otherwise anyone of ours was.
      if (q.champs.length && !(q.players.length === 1 && q.champs.length === 1 ? who[0].champ === q.champs[0] : q.champs.every(c => team.some(p => p.champ === c && (p.mine !== false || !q.players.length))))) return false;
      if (q.foes.some(c => !list(g.against).includes(c))) return false;
      if (q.side && !(g.draft && g.draft.blue === (q.side === "blue"))) return false;
      return !(q.over && g.minutes <= q.over) && !(q.under && g.minutes >= q.under) && !(q.days && !inDays(g, q.days));
    });
    return q.last ? all.slice(0, q.last) : all;
  }
  const won = a => a.filter(g => g.win).length;
  const tally = a => `${won(a)} of ${plural(a.length, "game")}${a.length >= ENOUGH ? ` (${Math.round(100 * won(a) / a.length)}%)` : ""}`;
  function luck(a, b) {  // could a gap this size between two win rates be luck? Two-proportion z test
    if (a.length < ENOUGH || b.length < ENOUGH) return true;
    const p = (won(a) + won(b)) / (a.length + b.length), se = Math.sqrt(p * (1 - p) * (1 / a.length + 1 / b.length));
    return !se || Math.abs(won(a) / a.length - won(b) / b.length) / se < 2;
  }
  const filtered = q => Boolean(q.champs.length || q.foes.length || q.side || q.over || q.under || q.last || q.days || (q.role && q.players.length));
  const scope = q => [q.champs.length ? "on " + join(q.champs) : "", q.role && q.players.length === 1 ? "in " + (q.role === "support" || q.role === "jungle" ? "the " : "") + q.role + (q.role === "support" ? " role" : "") : "", q.foes.length ? "against " + join(q.foes) : "", q.side ? `on ${q.side} side` : "",
    q.over ? `lasting over ${q.over} minutes` : "", q.under ? `lasting under ${q.under} minutes` : "", q.days || ""].filter(Boolean).join(" ");
  const theirs = x => x.replace(/\b(Y|y)our\b/g, (_, y) => y === "Y" ? "Their own" : "their own").replace(/\b(Y|y)ou\b/g, (_, y) => y === "Y" ? "They" : "they");  // the game notes are written to the player
  const place = a => { const m = a.name.match(/^(\w+) lane, (our|their) half$/); return m ? `on ${m[2] === "our" ? "our" : "the enemy's"} half of ${m[1]} lane` : "in " + a.name; };
  const gameLink = (g, who) => ({ text: g.headline, sub: `${g.when}${who && seat(g, who) ? ", " + seat(g, who).champ : ""}`, game: g.id, who: who ? Math.max(0, list(g.players).findIndex(p => p.name === who)) : null });
  const playerLink = p => ({ text: "Open " + p.name, sub: "All their numbers", player: p.name }), habitLink = (key, text) => ({ text, sub: "Habits", habit: key });

  /* Answers. `me` is the name of whoever is asking, if they said so. */
  function answers(q, me) {
    const one = q.players.length === 1 ? players.find(p => p.name === q.players[0]) : null, you = one && one.name === me;
    const who = one ? you ? "You" : one.name : q.players.length ? join(q.players.map(n => n === me ? "you" : n)) : "We", its = one ? you ? "Your" : one.name + "'s" : "Our", is = (s, pl) => one && !you ? s : pl;
    const ask1 = you || !one ? "I" : one.name, does = you || !one ? "do I" : "does " + one.name;
    const nobody = () => ({ say: "Which player do you mean?", pick: players.map(p => p.name) });
    const record = () => {
      const all = fits(q), base = { ...q, champs: [], foes: [], role: null, side: null, over: 0, under: 0, last: 0, days: null }, rest = fits(q.last ? { ...q, last: 0 } : base).filter(g => !all.includes(g)), s = scope(q);
      if (!all.length) return { say: `I have no saved games${q.players.length ? " with " + join(q.players) : ""}${s ? " " + s : ""}.`, note: `I know ${games.length} Ranked Flex games, all with at least three of our regulars.`, next: one ? [`What does ${one.name} play?`] : ["What's our record?"], empty: true };
      const lines = [], few = all.length < ENOUGH, name = q.players.length > 1 ? cap(who) + " together" : who;
      if (filtered(q) && rest.length) lines.push(`In ${q.last ? "the games before that" : q.players.length ? is("their", "your") === "their" || q.players.length > 1 ? "their other games" : "your other games" : "our other games"}: ${tally(rest)}.`);
      const note = !filtered(q) && !q.players.length ? null : few ? "That's too few games to tell much." : rest.length && luck(all, rest) ? "The difference could be luck." : rest.length >= ENOUGH ? "That's a bigger gap than luck usually gives. It still doesn't say why." : null;
      const lead = q.lost ? `${name} lost ${all.length - won(all)} of ${plural(all.length, "game")}` : `${name} won ${tally(all)}`;
      const next = q.players.length === 1 ? [q.champs.length ? `What does ${one.name} play?` : `What should ${one.name} work on?`, `Who does ${one.name} win with?`] : q.foes.length ? ["Why do we lose?"] : q.side ? [`And on ${q.side === "blue" ? "red" : "blue"} side?`] : ["And on blue side?", "In the last 20 games?", "Why do we lose?"];
      return { say: `${lead}${s ? " " + s : ""}${q.last ? `, over the last ${all.length}` : ""}.`, lines, note, source: "record", next, links: filtered(q) || q.players.length ? (q.lost ? all.filter(g => !g.win) : all).slice(0, 3).map(g => gameLink(g, one && one.name)) : [{ text: "Open Games", sub: "Every game", page: "games" }] };
    };
    const TABLE = {
      record,
      list() { const wins = !q.lost && /\b(wins|won)\b/.test(q.text), all = fits(q).filter(g => q.lost ? !g.win : !wins || g.win), s = scope(q); return all.length ? { say: `${plural(all.length, q.lost ? "loss" : wins ? "win" : "game", q.lost ? "losses" : null)}${q.players.length ? " with " + join(q.players) : ""}${s ? " " + s : ""}. The newest:`, links: all.slice(0, 5).map(g => gameLink(g, one && one.name)), next: ["What's our record?"] } : record(); },
      iam() { return { say: `Got it, you're ${one.name}. "I" and "my" now mean you, on this device.`, next: ["What should I work on?", "What are my best champions?", "Which pro should I watch?"], me: one.name }; },
      live() { return { say: "I only know finished games.", note: "Riot doesn't allow tools that help during a game or look up opponents, so I leave that out." , next: ["What happened last game?"] }; },
      room() { return { say: "The Draft room does that.", lines: ["Put in the picks and bans, and it gives you several choices, with the ones each of you knows well first."], links: [DATA.room ? { text: "Open the Draft room", sub: "Picks and bans", page: "draft" } : null].filter(Boolean), next: one ? [`What does ${one.name} play?`] : ["What are our best champions?"] }; },
      about() { return { say: "I count answers from our saved games. I'm not an AI.", lines: [`I know ${games.length} Ranked Flex games up to ${games.length ? games[0].when : "now"}, and how pros played in 2026.`, "If I don't know something, I say so."], next: ["What can I ask?"] }; },
      chance() { return { say: "It's how often pro teams went on to win from the same position.", lines: ["It looks at gold, XP, towers, dragons and Baron each minute. 50% is level."], source: "chance", next: ["How often do we throw leads?"] }; },
      mean() { const w = WORDS[Object.keys(WORDS).find(k => new RegExp(`\\b${k}\\b`).test(q.text))]; return { say: w[0], source: w[1], next: ["What can I ask?"] }; },
      totals() { const want = /dragon|drake/.test(q.text) ? "Dragons" : /baron/.test(q.text) ? "Barons" : /tower|turret/.test(q.text) ? "Towers" : "Kills", all = fits(q).map(g => list(g.score).find(r => r[0] === want)).filter(Boolean); return all.length ? { say: `We average ${round(mean(all.map(r => r[1])))} ${low(want).replace("barons", "Barons")} a game. The other team averages ${round(mean(all.map(r => r[2])))}.`, lines: [`From ${plural(all.length, "game")}.`], source: "record", next: want === "Barons" ? ["Are we late to Baron?"] : want === "Dragons" ? ["Are we late to dragon?"] : ["Why do we lose?"] } : record(); },
      hello() { return /thank|thx|^ty|^ok|cool|nice|lol/.test(q.text) ? { say: "Any time.", next: ["Why do we lose?", "What happened last game?"] } : { say: "Ask me about our flex games.", lines: ["A player: \"What should I work on?\"", "A champion: \"How do we do against Darius?\"", "A game: \"Why did we lose the last one?\"", "The team: \"Do we throw leads?\""], next: ["What's our record?", "Why do we lose?", "What happened last game?"] }; },
      rank() { return { say: "I can't answer that.", note: "I only have our Ranked Flex games, so nothing about ranks, solo/duo, items or runes.", next: ["What's our record?", "What are we working on?"] }; },
      future() { return { say: "I can't predict that.", note: "I can tell you how it has gone so far.", next: ["What's our record?", "What are we working on?"] }; },
      rankus() { return { say: "I don't rank us against each other.", lines: ["Roles do different jobs, so the numbers can't settle it. I can compare each of us with pros in the same role."], next: ["What should I work on?", "What are we working on?", "Why do we lose?"] }; },
      streak() { const s = DATA.streak; return s ? { say: s.now ? `We're on ${s.now === 8 || s.now === 11 || s.now === 18 ? "an" : "a"} ${s.now}-win streak.` : "We have no streak right now.", lines: [s.now && s.now === s.best ? "That's our longest so far." : `Our longest is ${s.best}.`], source: "streak", next: ["How did the last 20 games go?"] } : null; },
      goal() {
        const mine = list(one.goals).filter(g => g.now), a = mine[0], hits = g => `Hit in ${g.done.filter(x => x.hit).length} of ${plural(g.done.length, "game")}`, next = [`What should ${ask1} work on?`];
        if (!a) return { say: `${who} ${is("has", "have")} no goal on the page yet.`, next };
        const waits = g => `after our team practice, in ${plural(g.waiting, "game")}`;
        if (mine.length > 1) return { say: `${who} ${is("has", "have")} ${mine.length} goals.`, lines: mine.map(g => `${g.title}. ${g.waiting ? `Starts ${waits(g)}` : g.done.length ? hits(g) : `Counts from the next game as ${g.role}`}. Before: ${g.before[0]} of ${g.before[1]}.${g.verdict ? " " + g.verdict : ""}`), source: "goal", links: [playerLink(one)], next };
        return { say: `${a.title}.`, lines: [a.waiting ? `It starts ${waits(a)}.` : a.done.length ? `${hits(a)}, out of ${a.of}.` : `It counts from the next game as ${a.role}.`, `Before: ${a.before[0]} of ${a.before[1]}.`, a.verdict || ""].filter(Boolean), note: a.tip, source: "goal", links: [playerLink(one)], next };
      },
      practice() { const p = DATA.practice; return p ? { say: `We're working on ${low(p.name)}.`, lines: [`Now ${p.level ?? p.start}. We started at ${p.start} and the target is ${p.target}.`, `${p.played} of ${p.of} games played.`, p.verdict || ""].filter(Boolean), note: p.tip, source: "practice", next: ["Why do we lose?", "What should I work on?"] } : { say: "No practice goal is set right now.", next: ["Why do we lose?"] }; },
      twin() { if (!one) return nobody(); const t = one.twin, c = t && list(t.watch).filter(w => w.pro && (!q.champs.length || q.champs.includes(w.champ))); if (!t || !(t.pro || c.length)) return { say: `I have no pro match for ${one.name} yet.`, links: [playerLink(one)] };
        return { say: q.champs.length && c.length ? `For ${c[0].champ}, look up ${c[0].pro.name} (${c[0].pro.team}).` : t.pro ? `${t.pro.name} (${t.pro.team}) plays most like ${you ? "you" : one.name}.` : `For ${c[0].champ}, look up ${c[0].pro.name}.`, lines: q.champs.length ? [] : c.slice(0, 4).map(w => `${w.champ}: ${w.pro.name}, ${w.pro.team}`), source: "twin", links: [playerLink(one)], next: [`What should ${ask1} work on?`] }; },
      wards() { return DATA.wards ? { say: "The map on the Habits page shows where pros ward, by role and side.", links: [habitLink("wards", "Open pro wards")], source: "wards", next: ["Where do we die?"] } : null; },
      longest() { const all = fits(q), short = !/longest/.test(q.text), g = all.slice().sort((a, b) => short ? a.minutes - b.minutes : b.minutes - a.minutes)[0]; return g ? { say: `Our ${short ? "shortest" : "longest"} game was ${g.minutes} minutes, and we ${g.win ? "won" : "lost"}.`, links: [gameLink(g)], next: ["How do we do in long games?"] } : record(); },
      mostkills() { const all = fits(q).flatMap(g => list(g.players).filter(p => p.name !== "Sub" && (!q.players.length || q.players.includes(p.name))).map(p => ({ g, p }))).sort((a, b) => b.p.kda[0] - a.p.kda[0])[0]; return all ? { say: `${all.p.name === me ? "You" : all.p.name} got ${all.p.kda[0]} kills on ${all.p.champ}, the most ${q.players.length ? is("in their games", "in your games") : "any of us has had"}.`, links: [gameLink(all.g, all.p.name)], next: [`How ${does === "do I" ? "do I" : does} do on ${all.p.champ}?`] } : null; },
      session() { const s = list(P.sessions)[0]; if (!s) return null; const n = s.ids.length, again = [...list(s.habits).map(h => `${h.label}: worse than them in ${h.count} of ${plural(n, "game")}`), ...list(s.players).map(p => `${p.name}, ${low(p.title)}: ${p.count} of ${plural(n, "game")}`)];
        return { say: `Last session, on ${s.when}: we won ${s.wins} of ${plural(n, "game")}.`, lines: again.length ? again : [n < 2 ? "One game is too few for anything to repeat." : "Nothing went wrong in most of the games."], source: "session", links: [habitLink("session", "Open the session"), ...list(s.watch).slice(0, 2).map(w => ({ text: w.title, sub: `Watch from ${w.at}`, game: w.id, who: null, at: w.swing }))], next: ["Why did we lose the last game?"] }; },
      game() {
        const m = q.text.match(/\b(loss|lost|lose|defeat|win|won|victory)\b/), result = m && /^(last|latest|newest|previous) (loss|win|defeat|victory)/.test((q.text.match(GAME) || [""])[0]) ? /^(win|victory)/.test(m[1]) : null;
        const g = fits({ ...q, last: 0 }).find(x => result == null || x.win === result); if (!g) return record();
        if (one) { const p = list(g.players).find(x => x.name === one.name), i = g.players.indexOf(p); return { say: `${who} went ${p.kda.join("/")} on ${p.champ}, and we ${g.win ? "won" : "lost"}.`, lines: [...list(p.work).slice(0, 2).map(w => `${w.title}: ${w.text}`), ...(list(p.good).length ? ["Good: " + p.good[0] + "."] : [])].map(x => you ? x : theirs(x)), links: [{ ...gameLink(g, one.name), who: i }], source: "work", next: [`What should ${ask1} work on?`] }; }
        const asksWhy = /\bwhy\b/.test(q.text) && /\b(lose|lost|loss)\b/.test(q.text) && g.win, size = x => Math.abs(x.after - x.before), up = list(g.swings).filter(x => x.good).sort((a, b) => size(b) - size(a))[0], i = g.win ? list(g.swings).indexOf(up) : g.first != null ? g.first : list(g.swings).findIndex(x => !x.good), x = i >= 0 ? list(g.swings)[i] : null, bad = list(g.habits).filter(h => h.shade < 0), good = list(g.habits).filter(h => h.shade > 0);
        return { say: `${asksWhy ? "We won the last one. " : ""}${g.headline}, ${/ min/.test(g.headline) ? "" : g.minutes + " minutes, "}${g.when}.`, lines: [x ? `${g.win ? "Our best moment" : "The moment to watch"}, at ${x.at}: ${low(x.title)}. Our win chance went from ${x.before}% to ${x.after}%.` : "", ...(g.win ? good : bad).map(h => `${h.label}: ${h.us}, them ${h.them}.`)].filter(Boolean),
          note: g.win ? null : "This is what went with the loss, not proof of what caused it.", source: "moment", links: [x ? { text: "Watch the moment", sub: `${x.at}, ${low(x.title)}`, game: g.id, who: null, at: i } : gameLink(g), ...(x ? [gameLink(g)] : [])], next: [asksWhy ? "What happened in the last loss?" : "How did I do last game?", "Why do we lose?"] };
      },
      comeback() { const all = fits(q).filter(g => g.win).map(g => ({ g, low: Math.round(Math.min(...list(g.chance))) })).sort((a, b) => a.low - b.low); if (!all.length) return record(); const n = all.filter(x => x.low < 30).length;
        return { say: `Our biggest comeback was from ${all[0].low}%.`, lines: [`We've won ${plural(n, "game")} where our win chance was once under 30%.`], source: "chance", links: all.slice(0, 3).map(x => gameLink(x.g)), next: ["How often do we throw leads?"] }; },
      firsts() {
        const want = /herald/.test(q.text) ? "Rift Herald" : /mid tower/.test(q.text) ? "First mid tower" : /tower|turret/.test(q.text) ? "First tower" : /baron/.test(q.text) ? "First Baron" : /dragon|drake/.test(q.text) ? "First dragon" : null;
        const all = fits(q).map(g => ({ g, f: list(g.firsts).find(f => f.label === want) })).filter(x => x.f); if (!all.length) return { say: "I don't have that one.", note: "I know the first dragon, Rift Herald, first tower, first mid tower and first Baron.", next: ["How often do we get first dragon?"] };
        const got = all.filter(x => x.f.us).map(x => x.g), not = all.filter(x => !x.f.us).map(x => x.g), name = want === "Rift Herald" ? "the Rift Herald" : "the " + low(want).replace("baron", "Baron");
        return { say: `We got ${name} in ${got.length} of ${plural(all.length, "game")} (${Math.round(100 * got.length / all.length)}%).`, lines: [`With it, we won ${tally(got)}.`, not.length ? `Without it, we won ${tally(not)}.` : "", `Pro teams that got it won ${all[0].f.pro}.`].filter(Boolean), note: "The team that is already ahead often gets it, so this doesn't show it wins games.", next: [want === "First Baron" ? "Are we late to Baron?" : "And first Baron?", "Why do we lose?"] };
      },
      throws() { const t = P.throws; if (!t) return null; const lost = list(P.losses).reduce((a, l) => a + l.count, 0), top = t.starts.filter(s => s.count).sort((a, b) => b.count - a.count).slice(0, 3);
        return { say: `We threw ${t.thrown} of our ${lost} losses, from over a 70% chance to win.`, lines: [`With a lead like that we win ${t.rate.us.share}%. Pros win ${t.rate.pro.share}%.`, top.length ? `Most often it starts with: ${join(top.map(s => `${low(s.title)} (${s.count})`))}.` : ""].filter(Boolean), note: t.clear ? null : "The gap to pros could be luck.", source: "throws", links: [habitLink("throws", "Open thrown leads")], next: ["Are we late to Baron?", "What's our biggest comeback?"] }; },
      where() {
        const d = P.deaths; if (!d) return null; const role = q.role || (one && one.role), rows = (role ? [role] : Object.keys(SEAT)).map(r => ({ r, m: d.maps[SEAT[r] + "|lane"] })).filter(x => x.m), of = x => list(x.m.marks).filter(a => a.us > a.pro).sort((a, b) => (b.us - b.pro) - (a.us - a.pro))[0];
        const hits = rows.map(x => ({ ...x, a: of(x) })).filter(x => x.a).sort((a, b) => (b.a.us - b.a.pro) - (a.a.us - a.a.pro)), late = role && d.maps[SEAT[role] + "|later"], after = late && of({ m: late });
        if (!hits.length) return { say: role ? `Our ${role} dies in about the same places as pros in the first 14 minutes.` : "We die in about the same places as pros.", lines: after ? [`After 14 minutes: ${after.us}% ${place(after)}, pros ${after.pro}%.`] : [], source: "deaths", links: [habitLink("deaths", "Open the death map")], next: ["Why do we lose?"] };
        return { say: `Early on, ${hits[0].a.us}% of our ${hits[0].r} deaths are ${place(hits[0].a)}. For pros it's ${hits[0].a.pro}%.`, lines: [...hits.slice(1).map(x => `${cap(x.r)}: ${x.a.us}% ${place(x.a)}, pros ${x.a.pro}%.`), after ? `After 14 minutes: ${after.us}% ${place(after)}, pros ${after.pro}%.` : ""].filter(Boolean), note: one ? "This is for the role, whoever of us played it." : null, source: "deaths", links: [habitLink("deaths", "Open the death map")], next: ["How many early deaths do I have?", "Why do we lose?"] };
      },
      why() {
        const kinds = list(P.losses).filter(l => l.count).sort((a, b) => b.count - a.count).slice(0, 2), lost = list(P.losses).reduce((a, l) => a + l.count, 0), d = P.deaths && TABLE_.where({ ...q, players: [], role: null }), s = late();
        return kinds.length ? { say: `Most often, we ${/threw/i.test(kinds[0].title) ? "throw a lead" : "end up like this: " + low(kinds[0].title)}: ${kinds[0].count} of ${plural(lost, "loss", "losses")}.`, lines: [kinds[1] ? `Next: ${low(kinds[1].title)}, ${kinds[1].count} losses.` : "", d && list(P.deaths.maps ? [1] : []).length && /%/.test(d.say) ? d.say : "", s ? s.say : ""].filter(Boolean), note: "This is what goes with our losses, not proof of what causes them.", source: "losses", links: [{ text: "Open Habits", sub: "Every habit, with the maps", page: "patterns" }], next: ["How often do we throw leads?", "Where do we die?", "What are we working on?"] } : null;
      },
      setups() { if (one) return statFor("There before dragon or Baron"); const s = late(/baron|nash/.test(q.text) ? "Baron" : /dragon|drake/.test(q.text) ? "Dragon" : null, q.role); return s || { say: "I have no numbers on that yet.", next: ["Why do we lose?"] }; },
      duo() {
        const all = []; for (const a of players) for (const b of players) if (a.name < b.name && (!q.players.length || q.players.includes(a.name) || q.players.includes(b.name))) { const g = fits({ ...q, players: [a.name, b.name], last: 0 }); if (g.length >= 15) all.push({ a: a.name, b: b.name, g }); }
        if (!all.length) return { say: "No two of us have 15 games together like that yet.", next: ["What's our record?"] };
        all.sort((x, y) => won(y.g) / y.g.length - won(x.g) / x.g.length); const line = x => `${one ? x.a === one.name ? x.b : x.a : x.a + " and " + x.b}: won ${tally(x.g)}`;
        return { say: one ? `${who} ${is("has", "have")} the best record with ${all[0].a === one.name ? all[0].b : all[0].a}.` : `${all[0].a} and ${all[0].b} have the best record together.`, lines: all.slice(0, 3).map(line), note: "With this many pairs, the top one is partly luck, so don't pick teams by it.", source: "record", next: ["What's our record?"] };
      },
      mastery() { if (!one) return nobody(); const all = list(one.champions).filter(c => c.mastery != null && (!q.champs.length || q.champs.includes(c.champ))).sort((a, b) => b.mastery - a.mastery), seen = all.filter((c, i) => all.findIndex(x => x.champ === c.champ) === i); if (!seen.length) return { say: `I have no mastery saved for ${one.name}${q.champs.length ? " on " + join(q.champs) : ""}.`, links: [playerLink(one)] };
        return { say: `${who} ${is("has", "have")} ${count(seen[0].mastery)} points on ${seen[0].champ}.`, lines: seen.slice(1, 4).map(c => `${c.champ}: ${count(c.mastery)}`), note: q.champs.length ? null : "Only champions played with the team are counted.", source: "mastery", links: [playerLink(one)], next: [`What are ${you ? "my" : one.name + "'s"} best champions?`] }; },
      stat() {
        const s = statOf(q.text) || q.stat;
        if (one) return statFor(s);
        const rows = players.map(p => ({ p, v: list(p.stats).find(x => x.label === s) })).filter(x => x.v && (!q.role || x.p.role === q.role));
        if (rows.length) return { say: `${s}, next to pros in the same role:`, lines: rows.map(({ p, v }) => `${p.name}, ${p.role}: ${v.you}, pros ${v.pro}`), note: "Roles do different jobs, so compare each of us with the pro, not with each other.", source: "pro", next: [`How is my ${s === "CS at 15" ? "CS" : nice(s)}?`, "What are we working on?"] };
        const all = s === "kda" ? null : fits(q).flatMap(g => list(g.players).filter(p => p.name !== "Sub").map(p => list(p.stats).find(x => x.label === s))).filter(Boolean).map(x => num(x.you)).filter(v => v != null);
        return all && all.length ? { say: `${s}: we average ${round(mean(all))} each.`, source: "pro", next: [`How ${s === "Deaths" ? "often do I die" : "is my " + low(s)}?`] } : nobody();
      },
      champs() {
        const worst = /\b(worst|avoid|stop|bad)\b/.test(q.text), most = /\b(most|main|mains|usually|played|pool|play|plays)\b/.test(q.text) && !/\b(best|better|good|worst|should|strongest)\b/.test(q.text), got = new Map();
        for (const g of fits(q)) for (const p of list(g.team)) if (p.mine !== false && (!q.players.length || q.players.includes(p.name)) && (!q.role || p.role === q.role)) got.set(p.champ, [...(got.get(p.champ) || []), g]);
        const all = [...got].map(([c, g]) => ({ c, g })), few = all.filter(x => x.g.length >= 5), use = most || !few.length ? all : few, even = x => (won(x.g) + 5) / (x.g.length + 10);  // pulled towards 50%, so 3 of 3 can't come first
        if (!all.length) return record();
        use.sort((a, b) => most || !few.length ? b.g.length - a.g.length : worst ? even(a) - even(b) : even(b) - even(a));
        const top = use.slice(0, 4), first = top[0];
        return { say: most || !few.length ? `${who} ${is("plays", "play")} ${first.c} the most${q.role ? " in " + q.role : ""}: ${plural(first.g.length, "game")}, ${won(first.g)} won.` : `${its} ${worst ? "weakest" : "best"} record${q.role ? " in " + q.role : ""} is on ${first.c}: won ${won(first.g)} of ${plural(first.g.length, "game")}.`, lines: top.slice(1).map(x => `${x.c}: won ${won(x.g)} of ${x.g.length}`),
          note: `${most || !few.length ? "" : "Only champions with 5 games or more. "}Small numbers like these can be luck.`, source: "record", links: one ? [playerLink(one)] : [], next: [`How ${one ? does : "do we"} do on ${first.c}?`, one ? `Which pro should ${ask1} watch?` : "What should I play?"] };
      },
      whoplays() { const n = new Map(); for (const g of games) for (const p of list(g.team)) if (p.mine !== false && p.role === q.role) n.set(p.name, (n.get(p.name) || 0) + 1); const all = [...n].sort((a, b) => b[1] - a[1]); return all.length ? { say: `${all[0][0]} plays ${q.role} the most: ${plural(all[0][1], "game")}.`, lines: all.slice(1, 5).map(([name, c]) => `${name}: ${plural(c, "game")}`), source: "record", next: [`Where does our ${q.role} die?`] } : null; },
      good() { if (!one) return { say: "I look at that per player.", pick: players.map(p => p.name) }; const good = list(one.stats).filter(s => s.shade > 0), close = list(one.stats).filter(s => s.shade === 0); return good.length || close.length ? { say: good.length ? `${who} ${is("matches", "match")} the average pro or ${is("does", "do")} better on ${join(good.map(s => nice(s.label)))}.` : `${who} ${is("comes", "come")} closest to pros on ${join(close.map(s => nice(s.label)))}.`, lines: (good.length ? good : close).map(s => `${s.label}: ${s.you}, pros ${s.pro}`), source: "pro", links: [playerLink(one)], next: [`What should ${ask1} work on?`] } : { say: "All the numbers I have are behind the average pro, which is normal for our rank.", links: [playerLink(one)], next: [`What should ${ask1} work on?`] }; },
      work() { if (!one) return DATA.practice ? TABLE.practice() : TABLE.why(); const w = list(one.work); return w.length ? { say: `${cap(w[0].text.split(". ")[0].replace(/[.]+$/, ""))}.`, lines: [w[0].text.split(". ").slice(1).join(". ").trim(), w[0].tip ? "Try: " + low(w[0].tip) : "", ...w.slice(1).map(x => `Then: ${x.text}`)].filter(Boolean), source: "work", links: [playerLink(one)], next: [`Which pro should ${ask1} watch?`, `What are ${you ? "my" : one.name + "'s"} best champions?`] } : { say: `Nothing stood out in ${low(its)} numbers.`.replace("our numbers", "the numbers"), links: [playerLink(one)] }; },
      player() { if (!one || filtered(q)) return record(); const g = fits({ ...q, players: [one.name] }), c = list(one.champions)[0], w = list(one.work)[0]; return { say: `${who} won ${tally(g)}, mostly ${one.role}.`, lines: [c ? `Most played: ${c.champ}, won ${c.wins} of ${c.games}.` : "", w ? `To work on: ${low(w.text)}` : ""].filter(Boolean), source: "record", links: [playerLink(one)], next: [`What should ${ask1} work on?`, `How did ${ask1} do last game?`] }; } };
    function late(name, role) {
      const all = list(P.setups).filter(o => !name || o.name === name).flatMap(o => Object.entries(SEAT).filter(([r]) => !role || r === role).map(([r, k]) => ({ o, r, us: o.us.there[k], pro: o.pro.there[k] }))).sort((a, b) => (a.us - a.pro) - (b.us - b.pro)); if (!all.length) return null;
      const x = all[0], pit = n => n === "Baron" ? "Baron" : "dragon", behind = x.us - x.pro <= -5, other = (name ? all.slice(1) : all.slice(1).filter(y => y.us - y.pro <= -5)).slice(0, 4);
      return { say: `Our ${x.r} is there in time for ${pit(x.o.name)} ${x.us}% of the time. For pros it's ${x.pro}%.`, lines: other.map(y => `${cap(y.r)}${name ? "" : ", " + pit(y.o.name)}: ${y.us}%, pros ${y.pro}%`), note: behind ? null : "That's about on time.", source: "setups", links: [habitLink("setups", "Open dragon and Baron")], next: [x.o.name === "Baron" ? "And dragon?" : "And Baron?", "How often do we get first dragon?"] };
    }
    function statFor(s) {
      const mine = fits({ ...q, last: 0 }), rows = mine.map(g => list(g.players).find(p => p.name === one.name)).filter(Boolean);
      if (!rows.length) return record();
      if (s === "kda" || s === "Deaths") {
        const k = [0, 1, 2].map(i => mean(rows.map(p => p.kda[i]))), part = scope(q), recent = rows.slice(0, 10), t = n => mean(recent.map(p => p.kda[n]));
        return { say: s === "kda" ? `${who} ${is("averages", "average")} ${k.map(round).join(" / ")}${part ? " " + part : ""}, a KDA of ${round((k[0] + k[2]) / Math.max(k[1], 1))}.` : `${who} ${is("dies", "die")} ${round(k[1])} times a game on average${part ? " " + part : ""}.`, lines: [`${plural(rows.length, "game")}. Last ${recent.length}: ${s === "kda" ? [0, 1, 2].map(t).map(round).join(" / ") : round(t(1))}.`], links: [playerLink(one)], next: [s === "kda" ? `How many early deaths ${does} have?` : `Where ${q.role ? "do we" : does} die?`, `What should ${ask1} work on?`] };
      }
      const role = q.role || one.role, all = rows.filter(p => p.role === role || filtered(q)).map(p => list(p.stats).find(x => x.label === s)).filter(Boolean).map(x => ({ v: num(x.you), pro: x.pro, unit: /%$/.test(String(x.you)) ? "%" : "" })).filter(x => x.v != null);
      if (!all.length) return { say: `I don't have ${nice(s)} for ${you ? "you" : one.name}${scope(q) ? " " + scope(q) : ""}.`, links: [playerLink(one)] };
      const v = all.map(x => x.v), u = all[0].unit, recent = v.slice(0, 10), before = v.slice(10), sum = filtered(q) ? null : list(one.stats).find(x => x.label === s);
      return { say: `${its} ${nice(s)}${filtered(q) ? "" : ` as ${role}`}${scope(q) ? " " + scope(q) : ""}: ${sum ? sum.you : round(mean(v)) + u}. The average pro${sum || all.length ? ` has ${sum ? sum.pro : all[0].pro}` : ""}.`, lines: before.length >= 10 ? [`Last 10 games: ${round(mean(recent))}${u}. Before that: ${round(mean(before))}${u}.`] : [`From ${plural(v.length, "game")}.`], note: before.length >= 10 ? steady(recent, before) : null, source: "pro", links: [playerLink(one)], next: [`What should ${ask1} work on?`] };
    }
    function steady(a, b) { const m = mean(a) - mean(b), sd = x => { const y = mean(x); return x.reduce((s, z) => s + (z - y) ** 2, 0) / Math.max(1, x.length - 1); }; return Math.abs(m) / Math.max(1e-9, Math.sqrt(sd(a) / a.length + sd(b) / b.length)) < 2 ? "A change that size could be luck." : "That's a bigger change than luck usually gives."; }
    const TABLE_ = { where: x => answers(x, me).where() };
    TABLE.tilt = () => { const t = DATA.tilt; if (!t) return null; const f = ([a, b]) => `${a} of ${b}`, n = t.next; return { say: t.pass ? "A little, going by our deaths." : "There's no clear sign that we tilt.", lines: [`Right after a win we won ${f(n.after_win)}. Right after a loss, ${f(n.after_loss)}.`, `After two losses in a row, ${f(n.after_two)}.`], source: "tilt", links: [habitLink("tilt", "Open the tilt check")], next: ["What's our longest streak?"] }; };
    return TABLE;
  }

  const KEEP = new Set(["record", "twin", "setups", "where", "firsts", "stat", "champs", "good", "work", "mastery", "duo", "game", "longest", "mostkills", "comeback", "whoplays"]), ROLE_ONLY = new Set(["setups", "where", "whoplays", "work"]);  // questions a follow-up can carry on
  const EMPTY = { players: [], champs: [], foes: [] }, given = v => Array.isArray(v) ? v.length : v;
  return function ask(question, memory = {}) {
    const q = read(question), before = memory.q || null, me = players.some(p => p.name === memory.me) ? memory.me : null;
    const unknown = { say: "I can't answer that one.", note: "I only know our flex games. Try a player, a champion, or something like one of these.", next: ["What should I work on?", "Why do we lose?", "What happened last game?"], memory: { ...memory, me } };
    if (!q.text) return { ...unknown, say: "Type a question first.", note: null };
    if (!games.length) return { say: "There are no games to ask about yet.", memory };
    let rule = (RULES.find(([, f]) => f(q.text, q)) || [])[0];
    const more = before && (/^(and|what about|how about|same|but|only|just|on|as|with|against|in|or|then)\b/.test(q.text) || (!rule && q.text.split(" ").length < 7)), about = before && before.players.length === 1 && !q.players.length && !q.me && /\b(he|she|they|him|her|his|hers|their)\b/.test(q.text);
    let use = q;
    if (about && !rule) { use = { ...q, players: before.players }; rule = "player"; } else if (more) {
      const own = Object.entries(q).filter(([k, v]) => k !== "text" && given(v)).length;
      // "And on Jax?" keeps the question and changes one part. A new subject with its own question starts fresh.
      const weak = !rule || (["record", "player"].includes(rule) && own && !/\b(win ?rate|record|won|wins?|lose|lost)\b/.test(q.text));
      const solid = Object.entries(q).filter(([k, v]) => !["text", "me", "lost"].includes(k) && given(v)).length;
      if (!rule && !solid && !(q.me && /^(and|what about|how about) me\b/.test(q.text))) return unknown;
      if (before.foes.length && !before.champs.length && q.champs.length && !q.foes.length && !q.players.length && !OURS.test(q.text.replace(/^(and|or|but|what about|how about) /, "").split(" ")[0])) { q.foes = q.champs; q.champs = []; }  // "against Darius", then "and Jinx?"
      if (weak && memory.rule) { const stat = before.stat || statOf(before.text); rule = KEEP.has(memory.rule) && !(ROLE_ONLY.has(memory.rule) && (q.champs.length || q.foes.length || q.side || q.over || q.under || q.last || q.days)) ? memory.rule : rule || "record"; use = { ...before, stat, last: 0, ...Object.fromEntries(Object.entries(q).filter(([k, v]) => k !== "text" && given(v))), text: `${before.text} ${q.text}`, fresh: q }; if (q.me) use.players = []; else if (q.players.length) use.me = false; }
      else if (before.players.length && !q.players.length && !q.me && !/\b(we|our|us|team)\b/.test(q.text)) use = { ...q, players: before.players };
    } else if (about) { use = { ...q, players: before.players }; rule = rule || "player"; }
    if (!rule) return unknown;
    if (use.me && !["iam", "room", "hello", "about", "live", "rank", "future", "chance", "rankus", "why", "tilt", "streak", "wards", "firsts"].includes(rule)) {
      if (!me) return { say: "Which player are you?", note: "I'll remember it on this device.", pick: players.map(p => p.name), pickMe: true, again: question, memory: { ...memory, me } };
      if (!use.players.includes(me)) use = { ...use, players: [me, ...use.players] };
    }
    let a = (answers(use, me)[rule] || (() => null))();
    if (a && a.empty && use.fresh) { const only = { ...EMPTY, ...use.fresh }; if (only.me && me) only.players = [me, ...only.players]; use = only; a = answers(only, me)[rule](); }  // the old part didn't fit the new one
    if (!a) return unknown;
    const { fresh, lostName, ...keep } = use;
    if (q.lostName) a = { ...a, note: `I didn't recognise "${q.lostName}", so I left it out.${a.note ? " " + a.note : ""}` };
    a.next = list(a.next).filter(n => plain(n) !== plain(question));
    return { ...a, rule, memory: { me: a.me || me, rule, q: keep }, ...(a.pick ? { again: question } : {}) };
  };
}
