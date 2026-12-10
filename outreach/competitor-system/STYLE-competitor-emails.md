# STYLE SPEC: competitor-outreach emails (Arabic, first contact)

Final and binding for every draft in `outreach/competitor-system/`. It replaces the free rotation in `gen_drafts2.py`.
Sources: `docs/outreach-style-guide.md`, `tools/agent/local_ai.py` (INTROS, CLOSES, OPT_OUT, AI_TELLS, ngo_letter, finish), sent_all.json, memories first-email-style / reply-style / no-free-work.
Core principle: **fixed text carries the voice, variable text carries the person.** Only two sentences are written per lead: the FACT and the IDEA. Everything else is chosen from the lists below.

> **UPDATE (Ahmad's decision):** block 2 (the fact line) is REMOVED from the email body. The email goes greeting → intro → idea → example → close → signature. The fact is kept only as internal data to anchor the idea.

## 1. Skeleton (exact order, 7 blocks, blank line between blocks)

| # | Block | Type | Rule |
|---|---|---|---|
| 1 | Greeting | FIXED | `السادة في {name} المحترمين،` ({name} = short Arabic name as on their own channel) |
| 2 | Fact | VARIABLE | one sentence, about them, checkable on their own site/IG/FB |
| 3 | Intro | FIXED | one line from the sector list (2.1), picked by md5(email) |
| 4 | Idea | VARIABLE | one sentence, built from block 2 (section 3) |
| 5 | Example | FIXED | label line + newline + Behance URL (2.2); exactly one work |
| 6 | Close + opt-out | FIXED | one close (2.3) + space + one opt-out (2.4), same paragraph |
| 7 | Signature | FIXED | exact 3 lines (2.5) |

No other block. No second link in the body, no "بقية أعمالي" line, no price, no meeting request outside close C1.

### 2.1 Intro lines (pick by `md5(email) % 2`)
- **food** (breakfast, traditional, shawarma, fast casual, upscale dining):
  - F1 `أنا أحمد حدّاد، مخرج ومدير تصوير، أصنع مع فريقي أفلاماً وإعلانات للمطاعم والمقاهي في الأردن.`
  - F2 `أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على أفلام وإعلانات للمطاعم والمقاهي.`
- **café** (coffee house, roaster):
  - K1 `أنا أحمد حدّاد، مخرج ومدير تصوير، أصنع مع فريقي أفلاماً وريلز للمقاهي وعلامات القهوة في الأردن.`
  - K2 `أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، صوّرت لمقاهٍ وعلامات قهوة، وأعرف كيف تُصوَّر الحبّة والفنجان والمكان.`
- **jewellery-brand** (jewellery, watches, other retail brands):
  - J1 `أنا أحمد حدّاد، مخرج ومدير تصوير، أصنع مع فريقي إعلانات وحملات موسمية لمحلات المجوهرات والعلامات التجارية في الأردن.`
  - J2 `أنا أحمد حدّاد، مخرج ومدير تصوير من الأردن، أعمل مع فريقي على إعلانات وأفلام لمحلات المجوهرات والعلامات التجارية.`

### 2.2 Example line (label, newline, URL). One work per sector; the label proves same-sector work without a client name.
| Sector | Key | Label (exact) | URL |
|---|---|---|---|
| breakfast / traditional | arafa | `إعلان صوّرته لمطعم فطور شامي:` | https://www.behance.net/gallery/233502359/Arafa |
| shawarma / fast casual | kz | `إعلانات صوّرتها لسلسلة شاورما أردنية:` | https://www.behance.net/gallery/215468403/KhanZaid- |
| same, Ramadan season only | kzr | `حملة رمضان التي صوّرتها لسلسلة شاورما أردنية:` | https://www.behance.net/gallery/220753233/khanzaid-Ramadan-2025 |
| café / roaster | astro | `فيلم صوّرته لمقهى في عمّان:` | https://www.behance.net/gallery/249893537/Astrolabe-coffee-house |
| upscale dining | em | `فيلم صوّرته لمطعم شامي راقٍ في عمّان:` | https://www.behance.net/gallery/206884241/Em-Sherif-Cafe-Amman |
| jewellery (gold, gifts, heritage) | mom | `إعلان عيد الأم الذي صوّرته لمحل مجوهرات:` | https://www.behance.net/gallery/193736153/Mothers-Day-Tabarak-Al-Rahman-Jewellery |
| jewellery (design collections) | genie | `إعلان صوّرته لإطلاق مجموعة تصميم:` | https://www.behance.net/gallery/154459483/genie-collection-commercial |

Decisions: the client's own sector beats a "closer-sounding" title. Café/roaster always `astro` (the Cartel gallery was matched by title only). Upscale restaurants always `em`, never the café film. Falafel/fried chicken/Mexican/watch links are not used in this campaign.

### 2.3 Closes (pick by `md5("close"+email) % 5`)
- C1 `إن رأيتم أن الفكرة تناسبكم، يسعدني أن نتحدث عنها.`
- C2 `يسعدني أن أسمع رأيكم فيها.`
- C3 `الفكرة قابلة للتعديل بما يناسبكم، وأرحّب بملاحظاتكم.`
- C4 `يسرّني أن أشرح الفكرة أكثر إن أحببتم.`
- C5 `وإن كان عندكم موسم أو افتتاح قادم، يسعدني أن نفكّر فيه معاً.`

### 2.4 Opt-out (always present; pick by `md5("out"+email) % 3`)
- O1 `وإن لم يكن الوقت مناسباً فلا بأس أبداً.`
- O2 `وإن لم يكن هذا ما تحتاجونه الآن فلا بأس، وكل التوفيق لكم.`
- O3 `وإن لم يكن الآن، فيسعدني أن نبقى على تواصل.`
Never C5+O3 together (two future lines): if hashed together, use O1. The old `OPT_OUT` lines with «سامحونا على الإزعاج» / «يعطيكم العافية» are banned here.

### 2.5 Signature (exact, as `ngo_letter`/`finish` build it)
```
أحمد حدّاد
مخرج ومدير تصوير، FAII HOUSE
بعض أعمالي ومن عملت معهم: https://ahmadhaddad.lovable.app
```

## 3. Variable parts

### 3.1 The FACT (block 2)
- Source: their own website, Instagram bio/highlights or Facebook page. Third-party lists, press and directories do not count. Store the URL in `fact_source`; the reviewer must find the fact there in one click.
- Allowed kinds: what they make and how (rolled to order, charcoal grill, heirloom wheat), when they started (year), where they are (city, branch), a named menu item, collection or season, a stated practice (delivery, academy, workshop).
- Banned kinds: follower counts, ratings, rankings, awards, "best", review scores, number of branches above one figure, prices, anything about their marketing quality or what they lack.
- Form: one clause, 6–16 words, plain statement, present tense, second person (`عندكم`، `لكم`، `قائمتكم`، `خبزكم`) or a time/place lead (`منذ 1921 وأنتم…`، `في العقبة كما في عمّان…`). Max one number.
- No perception or meta verb in front: never `لفت نظري`، `رأيتُ أن`، `لاحظتُ`، `انتبهتُ`، `موقعكم يذكر أن`، `قرأتُ في صفحتكم`. The fact stands alone.
- No evaluation after it: the sentence ends at the fact.
- No fact found → no email (do not fall back to a generic line).

### 3.2 The IDEA (block 4), built FROM the fact
- It must reuse the fact's anchor (the same noun: لفّ، فحم، قمح، العقبة، 1921) so the reader sees why this idea is for them.
- It must contain one **person** (زبون، طاهٍ، باريستا، جدّة وحفيدتها، عروسان، يد من يلفّ) and one **visible scene** (a moment, a table, a counter, two places). No abstract themes: هوية، ذاكرة، إرث، قصة نجاح، تجربة، روح، شغف.
- Proposed scenes are allowed (it is a proposal); claims about them beyond the fact are not: no invented staff names, views, recipes, founders, ovens, saj, branch looks.
- 14–30 words, one sentence. Format noun once: `فيلماً قصيراً` / `إعلاناً قصيراً` / `ريلاً قصيراً` / `حملة قصيرة` (rotate; same format in max 40% of a batch).
- Opening frame (rotate by `md5("idea"+email) % 4`): `يمكن أن نصوّر …` / `يمكننا تصوير …` / `أتخيّل … ` / `فكرة واحدة: …`. Never `أقترح أن نصوّر` (salesy), never `نودّ`.
- The `من X حتى/إلى Y` arc: max 30% of a batch. Alternatives: two-shot contrast (عمّان / العقبة), one moment (لحظة الطلب), one object passed on (قطعة، رغيف، فنجان).
- No reason tail: never `، فهي أقوى ما…`، `بما يليق…`، `ليرى الزبون…`، `يقدّم الشعار بالصورة`.

### 3.3 Subject line
- Derived from the idea's scene, not from the company: 2–5 Arabic words, max 32 characters, no name prefix, no `فيلم`/`إعلان`/`تعاون`/`عرض`/`فرصة`, no colon, no punctuation at the end, never cut mid-phrase.
- Patterns: `[object] + [place/time]` (فنجان بين عمّان والعقبة) · `[moment]` (لحظة الطلب) · `[object] + [qualifier from fact]` (رغيف من قمح قديم) · `[person] + [object]` (قطعة الحفيدة الأولى).
- Unique within the batch; no shared first word in more than 3 subjects.

### 3.4 Batch fingerprint rules (across all drafts sent in one week)
- No two drafts share any 4-word sequence in blocks 2+4.
- First word of the fact line: same word in max 3 drafts.
- Same intro/close/opt-out combination: max 2 drafts per day (send pacing 30/day).

## 4. Banned phrases and automated lint (`lint_competitor(draft, batch)`)

Banned anywhere in the body (Arabic regex, normalise hamza/tashkeel first):
- Meta/perception: `لفت نظري|رأيتُ? أن|لاحظتُ?|انتبهتُ?|موقعكم يذكر|صفحتكم تقول|قرأتُ? (في|على)|كما ورد`
- Flattery/evaluation: `رائع|مذهل|ملهم|مبهر|مميز|فريد|استثنائي|أصيل|عريق|أفضل|الأقوى|أقوى ما|يليق|نثمّن|نقدّر|إعجاب|من أكبر`
- AI structure: `ليس(ت)? (مجرد|فقط).{0,80}بل|لا يقتصر.{0,80}بل|في جوهره|الحقيقة أن|شهادة على|محوري|لا مثيل|رحلة (القهوة|الطعم|النكهة)|حكاية (المكان|العلامة)`
- Abstract themes in idea: `هوية|ذاكرة|إرث|روح|شغف|تجربة|قصة نجاح|بنَفَس|بطابع`
- Sales/pressure: `أقترح|نودّ|عرض خاص|خصم|سعر|مجاناً|مجاني|عينة|تجربة مجانية|في أقرب وقت|لا تتردد|متاح(ون)? ل`
- Competitor/client: any of `ALL_CLIENT_NAMES` + `عرفة|خان زيد|أم شريف|أسترولاب|تبارك` outside URLs; `منافس|بدل(اً)? من|أفضل من|مثل .* لكن`
- Apology: `سامحونا|نعتذر|عذراً على الإزعاج|يعطيكم العافية`
- Stats: `\d+\s?(K|ألف|متابع)|متابع|تقييم|المرتبة|قائمة 50|نجوم`

Coded checks (fail = draft blocked):
1. Block count = 7; blocks 1, 3, 5, 6, 7 match the fixed lists byte-for-byte.
2. Fact: 6–16 words, ≤1 number, ends with `.`, no comma tail after the main clause starting with `ف|مما|وهذا`.
3. Idea: 14–30 words, starts with one of the 4 frames, shares ≥1 stem with the fact (light stemmer: strip `ال|و|ف|ب|ل|ك` prefixes and `ة|ات|ين|ون|كم|ها` suffixes, compare first 4 letters).
4. Repeated root: within the idea, any stem (≥3 letters, not in stoplist `عن من في إلى حتى على قصير`) appearing twice → fail. Within blocks 2+4 together, a stem 3+ times → fail.
5. `ai_tells(body)` from `local_ai.py` returns empty; all banned regexes above return no match.
6. Exactly one `behance.net/gallery/` URL and one `ahmadhaddad.lovable.app` URL; URL belongs to the sector in 2.2.
7. No Latin words in blocks 2+4 except a brand/collection name that appears in `fact_source`.
8. Subject rules 3.3; batch rules 3.4 (4-gram overlap, first-word count, subject uniqueness, format and arc quotas).
9. Fact text found (fuzzy ≥0.6 token overlap) in the cached text of `fact_source`; source host = their own domain/IG/FB.

## 5. Sector idea banks (slots in {}; fill only with words from the fact)

**Breakfast / traditional restaurant**
1. One family table: {item1} and {item2} first, then {item3} arrives hot.
2. The first customer of the morning at {place/branch}, until the table is full.
3. The hands that prepare {named dish}, then the first bite at the table.
4. Two tables, same {dish}: one old customer, one first-timer (only if "since {year}" is in the fact).
5. Ramadan/Eid table built around {dish} (only if they post a season).
6. {open hour} at the door: the shutter goes up, the first plate goes out (only if hours are in the fact).
7. A plate of {grill} from the {charcoal/fire stated} to the table.

**Shawarma / fast casual**
1. The moment the order is placed and {stated method} happens in front of the customer.
2. One customer's order: from the counter to the first bite in the car/office.
3. Two branches in {city1} and {city2}: the same sandwich, two customers.
4. Late order at {stated hours}: the last customer of the night.
5. {named sandwich/meal} built layer by layer as a 15-second reel.
6. Ramadan iftar rush around {item} (only with a seasonal post; use `kzr`).
7. Friends sharing {family/box meal stated} at one table.

**Café / coffee roaster**
1. The same cup made in {branch1} and {branch2}: two baristas, two cities.
2. A regular's morning order at {named branch}.
3. Beans from {stated roastery/origin} to one cup at the bar.
4. A trainee's first cup at {stated academy/workshop}.
5. Delivery: a bag of {stated product} arriving at a door.
6. {named drink/season} poured in one shot sequence for a reel.
7. One table across the day at {stated hours}: morning study, evening friends.

**Upscale dining**
1. One {signature item from fact} from the kitchen to the guest who breaks it.
2. The chef plating {seasonal dish stated} as the season changes.
3. A table of guests on {stated night/event}.
4. The {stated place: garden, villa, terrace} before opening and at the first booking.
5. A guest's first visit, one course at a time (no dish names unless stated).
6. The {stated local ingredient} at the pass, then on the plate.

**Jewellery / watches**
1. A grandmother choosing with her granddaughter her first piece (heritage year in fact).
2. A couple choosing {rings} for {stated wedding season/collection}.
3. A gift chosen at {branch} and opened by the person it was for.
4. One piece of {named collection} from sketch to the final polish (only if they show design/workshop).
5. Mother's Day: a son/daughter choosing at the counter (use `mom`).
6. A watch checked and handed over under {stated warranty/service}.
7. Two branches {place1}/{place2}, two customers, the same counter light.

## 6. Gold examples (built only from facts in `drafts-v2.json` / `master-confirmed.json`)

**6.1 سيجنتش شاورما** (shawarma, F1, kz, C3+O1). Subject: `لفّة لحظة الطلب`
```
السادة في سيجنتش شاورما المحترمين،

الشاورما عندكم تُلف عند الطلب، ولا شيء منها جاهز مسبقاً.

أنا أحمد حدّاد، مخرج ومدير تصوير، أصنع مع فريقي أفلاماً وإعلانات للمطاعم والمقاهي في الأردن.

يمكن أن نصوّر إعلاناً قصيراً يبدأ لحظة يطلب الزبون، ويبقى على اليد التي تلفّ شطيرته أمامه حتى يستلمها.

إعلانات صوّرتها لسلسلة شاورما أردنية:
https://www.behance.net/gallery/215468403/KhanZaid-

الفكرة قابلة للتعديل بما يناسبكم، وأرحّب بملاحظاتكم. وإن لم يكن الوقت مناسباً فلا بأس أبداً.

أحمد حدّاد
مخرج ومدير تصوير، FAII HOUSE
بعض أعمالي ومن عملت معهم: https://ahmadhaddad.lovable.app
```

**6.2 مطاعم أبو زغلة** (traditional, F2, arafa, C2+O2). Subject: `صحن المشاوي على الطاولة`
```
السادة في مطاعم أبو زغلة المحترمين،

قائمتكم تجمع الحمص والفول والمندي والمشاوي على الفحم.

أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على أفلام وإعلانات للمطاعم والمقاهي.

يمكننا تصوير فيلم قصير عن طاولة عائلة واحدة: الحمص والفول أولاً، ثم صحن المشاوي يصل من الفحم وهو ما زال ساخناً.

إعلان صوّرته لمطعم فطور شامي:
https://www.behance.net/gallery/233502359/Arafa

يسعدني أن أسمع رأيكم فيها. وإن لم يكن هذا ما تحتاجونه الآن فلا بأس، وكل التوفيق لكم.

أحمد حدّاد
مخرج ومدير تصوير، FAII HOUSE
بعض أعمالي ومن عملت معهم: https://ahmadhaddad.lovable.app
```

**6.3 قهوة ديميتري** (café, K1, astro, C5+O1). Subject: `فنجان بين عمّان والعقبة`
```
السادة في قهوة ديميتري المحترمين،

في العقبة لكم فرع، إلى جانب فروعكم في عمّان.

أنا أحمد حدّاد، مخرج ومدير تصوير، أصنع مع فريقي أفلاماً وريلز للمقاهي وعلامات القهوة في الأردن.

أتخيّل ريلاً قصيراً بلقطتين متقابلتين: باريستا يحضّر الفنجان نفسه صباحاً في عمّان، وزميله يقدّمه في العقبة.

فيلم صوّرته لمقهى في عمّان:
https://www.behance.net/gallery/249893537/Astrolabe-coffee-house

وإن كان عندكم موسم أو افتتاح قادم، يسعدني أن نفكّر فيه معاً. وإن لم يكن الوقت مناسباً فلا بأس أبداً.

أحمد حدّاد
مخرج ومدير تصوير، FAII HOUSE
بعض أعمالي ومن عملت معهم: https://ahmadhaddad.lovable.app
```

**6.4 شمس البلد** (upscale, F2, em, C1+O3). Subject: `رغيف من قمح قديم`
Hold before send: the wheat fact's stored source is the50.com; confirm it on shamselbalad.com or their IG first. The ranking is never used.
```
السادة في شمس البلد المحترمين،

خبزكم يُصنع من قمح محلي قديم الأصل.

أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على أفلام وإعلانات للمطاعم والمقاهي.

فكرة واحدة: فيلم قصير يتبع رغيفاً واحداً، من العجين بين يدي من يخبزه حتى يُكسر على طاولة الضيوف.

فيلم صوّرته لمطعم شامي راقٍ في عمّان:
https://www.behance.net/gallery/206884241/Em-Sherif-Cafe-Amman

إن رأيتم أن الفكرة تناسبكم، يسعدني أن نتحدث عنها. وإن لم يكن الآن، فيسعدني أن نبقى على تواصل.

أحمد حدّاد
مخرج ومدير تصوير، FAII HOUSE
بعض أعمالي ومن عملت معهم: https://ahmadhaddad.lovable.app
```

**6.5 مجوهرات أبو سارة** (jewellery, J2, mom, C4+O2). Subject: `قطعة الحفيدة الأولى`
```
السادة في مجوهرات أبو سارة المحترمين،

منذ 1921 وأنتم في الذهب والألماس.

أنا أحمد حدّاد، مخرج ومدير تصوير من الأردن، أعمل مع فريقي على إعلانات وأفلام لمحلات المجوهرات والعلامات التجارية.

يمكننا تصوير إعلان قصير لموسم الهدايا عن جدّة تختار مع حفيدتها قطعتها الأولى من الذهب.

إعلان عيد الأم الذي صوّرته لمحل مجوهرات:
https://www.behance.net/gallery/193736153/Mothers-Day-Tabarak-Al-Rahman-Jewellery

يسرّني أن أشرح الفكرة أكثر إن أحببتم. وإن لم يكن هذا ما تحتاجونه الآن فلا بأس، وكل التوفيق لكم.

أحمد حدّاد
مخرج ومدير تصوير، FAII HOUSE
بعض أعمالي ومن عملت معهم: https://ahmadhaddad.lovable.app
```

## 7. Ahmad's 20-second review

1. Fact line: would they say "yes, that is us"? Is it on their own page (source link)?
2. Idea: does it use the fact, and can I picture one person in one shot?
3. Anything I cannot film, or a claim they never made? Then reject.
4. Link: is the work from their sector?
5. Subject: short, a picture, no company name?
6. Read it aloud: does any line sound like praise, selling, or a machine? Then cut it.
Approve = all six yes. One edit max; if it needs more, reject and regenerate.

## 8. Eight common failures and the fix

| # | Failure | Fix |
|---|---|---|
| 1 | Same opener in every email (`لفت نظري أن`، `رأيتُ أن`) | Delete the verb; the fact is a bare statement (3.1) |
| 2 | Idea ignores the fact (fact = branches, idea = "the brand film") | Reuse the fact's anchor noun; lint check 3 |
| 3 | Abstract idea (`خمسين عاماً في ذاكرة الناس`، `مئة عام من الصنعة`) | Replace with person + scene from the bank (section 5) |
| 4 | Evaluative tail (`فهي أقوى ما تقولونه`، `بما يليق`) | End the sentence at the scene |
| 5 | Stat/ranking fact (`المرتبة 26`، `45 فرعاً`، followers) | Use a how/when/where fact from their own channel |
| 6 | Subject = name + truncated idea (`قهوة ديميتري: فيلم قصير عن … بين فرع`) | 2–5 word scene subject, ≤32 chars (3.3) |
| 7 | Repeated roots (`فرع عمّان وفرع العقبة`، `الفرعين… كل منهما`) | Name each place once; lint check 4 |
| 8 | Wrong work link (café film for a restaurant, Cartel by title only) | Use the sector table in 2.2 only |
