# AUTOMATIC — Instagram Reel Automation System

@ibran_tech wali reel jaisa system, lekin honestly bana hua: jo cheez sach mein
kaam karti hai woh chalti hai, jo nahi (voice clone) woh saaf likha hai —
fake "Published" kabhi nahi dikhega. Instagram auto-publish ab jud gaya hai
(account connect hote hi chalega, neeche dekho).

## Chalao kaise

```bash
cd ~/workspace/projects/automatic-reel-system
python3 app.py
# phir browser mein: http://127.0.0.1:8766
```

Band karna: terminal mein `Ctrl+C`. Background mein chalaya ho to:
`fuser -k 8766/tcp` — phir upar wale command se dobara chalao.

Night Run (poora pipeline ek baar, bina dashboard khole):

```bash
python3 app.py --night-run
```

Tests:

```bash
python3 -m unittest discover -s tests -v
```

## Har stage kya karta hai

1. **Niche Scan** — Reels haath se add karo (URL, creator, views, creator ke
   average views, likes, comments, transcript), CSV import karo, ya Instagram
   URL paste karke "URL se metadata lao" dabao (caption/author/likes/comments
   approved lookup se aate hain; views khud bharne hote hain). Pehle se 12
   **DEMO** reels hain (Itihas Shorts + Darr Ki Kahani), sab DEMO labelled.
2. **Outperformer Detection** — Ratio = views ÷ creator average views.
   **≥3x wali reel outperformer** badge ke saath upar dikhti hai, ratio ke
   hisaab se sorted.
3. **Breakdown** — Kisi reel ka transcript se hook, structure beats, scene
   list aur CTA banta hai. Dashboard mein edit karke save kar sakte ho.
4. **VIRAL_METHOD.md** — Project root mein asli file hai, **132 hook rules**
   (curiosity, number, contradiction, story, fear, mistake, secret,
   comparison, question, time, emotion, challenge) + script structure rules
   + guardrails. Dashboard se dekho/edit karo; rule count wahi se gina jata hai.
5. **Script Generator** — Topic + channel brain + (optional) outperformer ka
   structure lekar ~45–60 second ki Hindi script banata hai. **Template-based
   hai** (LLM API key nahi hai) — isliye script ko edit karna pad sakta hai.
   `script.txt export` se Cartesia mein Atharv voiceover banane ke liye file
   milti hai.
6. **Voice + Render** — Voiceover audio (mp3/wav) upload karo, ya bina audio
   ke **DEMO silent render** banao (video par DEMO badge lagta hai). Render
   asli **1080×1920 MP4** hai: har line par animated gradient scene, badi
   Hindi text, neeche word-by-word subtitle jisme current shabd orange
   highlight hota hai, aur progress bar. Voiceover ho to duration usi ki,
   warna shabd-ginti se andaaza.
7. **Approve Flow** — Drafts queue mein **Approve / Reject** button hain —
   reel wala "bas Approve dabaya" moment. Approved draft ko date/time dekar
   schedule karo; **export package** (video.mp4 + caption.txt + script.txt,
   zip mein) download bhi milta hai.
8. **Instagram Auto-Publish** — Dashboard par live status dikhta hai
   (connected username ya "connect nahi hai") aur **Auto-publish toggle**
   (default ON) hai. Flow:
   - Pehle Instagram account connect karo (Meta Accounts Center se link
     hota hai; Muse tumhe connect link dega). Connect ke baad dashboard par
     **"Instagram status refresh + scheduled drafts bhejo"** dabao.
   - Approved + future-scheduled draft, jiska render **asli voiceover**
     wala hai, Instagram par usi time ke liye schedule ho jata hai
     (`post-feed --publish-at`, Asia/Kolkata time). Cover image video ke
     frame se apne aap banti hai (`data/covers/`), caption + hashtags
     2200 characters ke andar kat kar jate hain.
   - **DEMO/silent render kabhi publish nahi hoga** — hard block hai.
   - Schedule time nikal gaya ho to reel khud **nahi** jayegi (safer
     choice); draft "overdue" dikhega aur **Publish now** tumhe dabana hoga.
   - Publish ke samay **approval card aa sakta hai** — approve karne par hi
     reel jayegi. Ek se zyada account connected hon to dashboard mein
     chunna hoga kis par publish karna hai.
   - Har koshish ka **publish log** dashboard par dikhta hai. Agar publish
     ka result uncertain ho (timeout wagera) to system **auto-retry nahi**
     karta — pehle Instagram app mein check karo. Rate limit (429) par
     1 ghante ka cooldown lag jata hai. Instagram ki daily publishing
     limit bhi hoti hai.
   - Dry-run test mode: `AUTOMATIC_PUBLISH_DRY_RUN=1 python3 app.py` —
     command banta hai, kuch publish nahi hota.
9. **Trial Reels** — Kisi bhi draft se 3 trial variants bante hain: wahi
   topic, teen alag hook lines, naye drafts ke roop mein.
10. **Night Run** — Dashboard ka "🌙 Night Run chalao" button ya
   `python3 app.py --night-run`: scan → outperformer → breakdown → script
   draft → demo render → approval queue. Har run ka log dashboard par aur
   `data/logs/` mein save hota hai. Koi cron/systemd job nahi banaya gaya —
   raat ko apne aap chalana ho to baad mein schedule karna hoga.
11. **Dashboard** — Stats (scanned, outperformers, approval baaki, scheduled,
    ready, hook rules), pipeline visual, aur dono channels ka editable brain.

## Honest limits (jo nahi hai, saaf likha hai)

- **Auto-publish ke liye Instagram connect zaroori hai.** Account connect
  na ho to system "Published" ka jhootha daava nahi karta — draft
  `not_connected` state mein rukta hai aur package ready milta hai.
  Scheduled reel ko Instagram app se hi dekhna/cancel karna hoga (yeh
  system scheduled content list/cancel nahi kar sakta).
- **Koi scraping nahi.** Instagram ko scroll/scrape nahi kiya jata, koi login
  automation nahi, koi DM/comment automation nahi (account ban ka risk).
  Reels haath se ya CSV se aati hain; URL metadata approved lookup tool se.
- **Script generator template-based hai**, LLM nahi. Hook rules + structure
  follow karta hai, lekin kahani ke asli facts tumhe bharne/edit karne honge.
- **Voice clone nahi hai.** Atharv voiceover Cartesia se bana kar upload karo
  (script.txt export isiliye hai), ya DEMO silent render dekho.
- **Trial Reels yahan variants hain** — yahan 3 alag-hook drafts bante hain;
  woh normal reels ki tarah schedule/publish hote hain, Instagram ka asli
  Trial feature isse on nahi hota.
- Demo data DEMO labelled hai; asli reels add karte hi wohi asli kaam karega.

## Files

- `app.py` — entry point (server + `--night-run`)
- `automatic/core.py` — ratio, breakdown, script generator, captions
- `automatic/render.py` — Pillow + ffmpeg 1080×1920 render
- `automatic/pipeline.py` — night run, package, metadata lookup
- `automatic/publish.py` — Instagram auto-publish engine (DEMO guard, dry-run)
- `automatic/server.py` — HTTP server + JSON API (port 8766)
- `automatic/db.py`, `automatic/seed.py` — SQLite + DEMO seed
- `static/` — dashboard (HTML/CSS/JS)
- `VIRAL_METHOD.md` — 132 hook rules + structure + guardrails
- `data/` — SQLite DB, uploads, renders, exports, logs
- `tests/` — smoke + publish tests (fake runner, asli publish kabhi nahi)
