# AUTOMATIC Reel System — Poori Explanation (Hinglish)

Yeh file poore system ko aasan bhasha mein samjhati hai: yeh kya hai, har file
kya karti hai, kaise chalana hai, aur kya-kya ismein sach mein kaam karta hai
aur kya nahi.

---

## 1. Yeh system hai kya?

Yeh @ibran_tech ki Instagram reel wala idea hai, tumhare liye bana hua:
ek aisa system jo

1. tumhare niche ki reels ka data jama karta hai,
2. unmein se viral (outperformer) reels pehchanta hai,
3. unka hook / structure / scenes ka breakdown banata hai,
4. 132 hook rules wali `VIRAL_METHOD.md` file se nayi Hindi script likhta hai,
5. tumhari Atharv voiceover ke saath 1080×1920 reel render karta hai
   (word-by-word subtitles, current shabd orange highlight),
6. tumse sirf **Approve** dabwata hai,
7. phir reel ko schedule karke Instagram par auto-publish karta hai,
8. aur viral topic se 3 Trial Reel variants bhi banata hai.

Do channels pehle se bane hain: **Itihas Shorts** (Hindi history) aur
**Darr Ki Kahani** (Hindi horror). Dono ka "brain" (tone, rules, guardrails)
dashboard se edit ho sakta hai.

---

## 2. Kaise chalaye (step by step)

### Zaroorat (requirements)
- Python 3.10+ (3.12 par test hua hai)
- Pillow (`pip install pillow`) — video ke frames banane ke liye
- ffmpeg system par installed ho — MP4 render ke liye
- Baaki sab Python ki apni library hai, koi aur install nahi chahiye.

### Chalana
```bash
cd automatic-reel-system
python3 app.py
```
Phir browser mein kholo: **http://127.0.0.1:8766**

Band karna: terminal mein `Ctrl+C`.
Background mein chal raha ho to: `fuser -k 8766/tcp`

### Night Run (bina dashboard khole poora pipeline)
```bash
python3 app.py --night-run
```
Yeh scan → outperformer → breakdown → script draft → demo render →
approval queue tak sab karke log bana deta hai.

### Tests
```bash
python3 -m unittest discover -s tests -v
```
18 tests hain, sab pass hone chahiye.

---

## 3. Dashboard mein kaam kaise kare (roz ka flow)

1. **Reels add karo** — "Niche Scan" mein reel ka URL, creator, views,
   creator ke average views, likes, comments aur transcript bharo.
   CSV import bhi hai. Instagram URL paste karke "URL se metadata lao"
   dabane se caption/author/likes/comments apne aap aa jate hain
   (views khud bharne hote hain).
2. **Outperformer dekho** — Jis reel ke views creator ke average se
   **3 guna ya zyada** hain, uspar orange badge lag jata hai. Yahi
   asli viral pattern hai, sirf zyada views nahi.
3. **Breakdown banao** — Outperformer reel chuno, system uske transcript
   se hook, structure beats, scenes aur CTA alag karke deta hai.
   Edit karke save bhi kar sakte ho.
4. **Script banao** — Topic likho, channel chuno, chaaho to outperformer
   ka structure lagao. ~45–60 second ki Hindi script banegi.
   Script ko padh kar asli facts edit karke bharo.
5. **Voiceover banao** — `script.txt export` dabao, woh file Cartesia mein
   daal kar Atharv voice bana lo.
6. **Render karo** — Voiceover audio upload karo, system 1080×1920 MP4
   bana dega: animated gradient scenes, badi text, word-by-word
   subtitles orange highlight ke saath, progress bar.
   Bina audio ke DEMO render banta hai (video par DEMO badge).
7. **Approve dabao** — Draft dekho, pasand aaye to Approve, na aaye to
   Reject. Yahi woh "bas Approve dabaya" wala moment hai.
8. **Schedule karo** — Date/time do. Auto-publish ON ho aur Instagram
   connected ho to reel Instagram par usi time ke liye schedule ho
   jayegi. Warna publish-ready package (video + caption + script zip)
   download mil jayega.
9. **Trial variants** — Kisi draft se 3 alag-hook wale variants ek click
   mein bante hain.

---

## 4. Har file kya karti hai

### Root files
- **`README.md`** — System ki main guide: chalana, har stage, limits.
- **`EXPLANATION.md`** — Yeh file, poori explanation Hinglish mein.
- **`VIRAL_METHOD.md`** — System ka dimaag. **132 hook rules** 12 categories
  mein (curiosity, number, contradiction, story, fear, mistake, secret,
  comparison, question, time, emotion, challenge) + script structure
  rules + guardrails. Dashboard se edit hoti hai.
- **`app.py`** — Entry point. `python3 app.py` se dashboard,
  `python3 app.py --night-run` se pipeline.

### `automatic/` — asal code
- **`core.py`** — Outperformer ratio, transcript breakdown, Hindi script
  generator, caption + hashtags banana.
- **`render.py`** — Pillow se frames + ffmpeg se 1080×1920 MP4 render.
  Word-by-word subtitle aur orange highlight yahi banata hai.
- **`pipeline.py`** — Night Run ka poora flow, export package banana,
  Instagram URL se metadata lana.
- **`publish.py`** — Instagram auto-publish engine. Account status,
  DEMO hard-block, cover image banana, caption ko 2200 characters mein
  kaatna, schedule/publish, publish log, rate-limit cooldown,
  uncertain result par auto-retry band.
- **`server.py`** — Dashboard ka HTTP server aur JSON API (port 8766).
- **`db.py`** — SQLite database: channels, reels, drafts, settings,
  publish log.
- **`seed.py`** — Pehli baar chalane par 12 DEMO reels aur 2 channels
  bhar deta hai (sab DEMO labelled).
- **`__init__.py`** — Python package ki pehchan file.

### `static/` — dashboard ka chehra
- **`index.html`** — Dashboard ka page.
- **`app.js`** — Buttons, forms, API calls — dashboard ki saari harkat.
- **`style.css`** — Dark theme design.

### `data/` — system ka data
- **`automatic.db`** — SQLite database (channels, reels, drafts, settings).
- **`renders/`** — Bani hui MP4 videos. `draft-1.mp4` sample DEMO render
  hai (48.75 second, 1080×1920, silent).
- **`exports/`** — Publish-ready packages (video + caption.txt + script.txt).
- **`logs/`** — Night Run ke logs.

### `tests/` — jaanch
- **`test_smoke.py`** — Ratio, breakdown, script, hook count, night run,
  approve → schedule → package ke tests.
- **`test_publish.py`** — Auto-publish ke tests: DEMO block, schedule,
  double-publish rok, caption limit. Asli publish kabhi nahi hota,
  fake runner use hota hai.

---

## 5. Instagram auto-publish — sach kya hai

- Auto-publish tabhi chalega jab **Instagram account connected** ho
  (Meta Accounts Center se link hota hai). Dashboard par live status
  dikhta hai — connected username ya "connect nahi hai".
- Sirf **approved + scheduled + asli voiceover** wali reel jati hai.
  **DEMO/silent video hard-block hai**, woh publish ho hi nahi sakti.
- Schedule time nikal gaya ho to reel khud nahi jati; "Publish now"
  tumhe dabana hoga.
- Publish ke samay **approval card aa sakta hai** — approve karne par
  hi reel jayegi.
- Ek reel do baar kabhi nahi jati. Result uncertain ho to system
  auto-retry nahi karta — pehle Instagram app mein check karo.
- **Dhyaan do:** Auto-publish aur URL-metadata Muse ke environment ke
  approved Instagram tool se chalte hain. Agar tum is zip ko kisi aur
  computer par chalao ge to dashboard, script, render, approve, schedule
  queue aur package sab chalega, lekin Instagram auto-publish aur
  URL-metadata wahan kaam nahi karega jab tak wahan woh tool na ho.

---

## 6. Honest limits (jo nahi hai)

- **Koi scraping nahi.** Instagram scroll/scrape nahi hota, login
  automation nahi, DM/comment automation nahi — account ban ka risk
  hota hai. Data add/import/URL-metadata se aata hai.
- **Script generator template-based hai**, LLM nahi. Hook rules aur
  structure follow karta hai, lekin kahani ke asli facts tumhe edit
  karke bharne honge. Kabhi-kabhi hook ki grammar topic ke hisaab se
  thodi awkward ho sakti hai.
- **Voice clone nahi hai.** Atharv voiceover Cartesia se bana kar
  upload karna hota hai.
- **Render ke scenes gradient + text hain**, animated characters nahi.
  Ek ~49 second video render hone mein ~30 second lagte hain.
- **Trial Reels yahan 3 variant drafts hain**; Instagram ka asli Trial
  feature isse on nahi hota, woh normal reels ki tarah publish hote hain.
- **Night Run apne aap raat ko nahi chalta** — button ya command se
  chalana hota hai. Roz raat auto chalana ho to schedule alag se
  lagana hoga.
- Demo data DEMO labelled hai. Asli reels add karte hi system asli
  data par kaam karega.

---

## 7. Verification (jo test karke confirm hai)

- Tests: **18/18 pass**
- Dashboard live check: **200 OK** (http://127.0.0.1:8766)
- Sample render: 1080×1920, h264, 48.75 second (ffprobe se confirm)
- Voiceover render: 8 second audio → exactly 8.0 second video
- URL metadata: asli reel par test, sahi author/likes/comments aaye
- DEMO publish block: try karke confirm, publish nahi hua
- Abhi tak **kuch bhi Instagram par publish nahi hua hai** — account
  connect hona baaki hai.
