"""Core logic: outperformer ratio, breakdown, script generation, captions.

Sab kuch offline + template-based hai. Koi LLM API key nahi hai, isliye
script generator VIRAL_METHOD.md ke hook rules + channel brain ke tone
par chalta hai — dashboard mein yeh saaf likha hai.
"""
import re
import random
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VIRAL_METHOD_PATH = PROJECT_ROOT / "VIRAL_METHOD.md"
OUTPERFORMER_RATIO = 3.0


def ratio(views, creator_avg_views):
    """Outperformer ratio = views / creator average views."""
    try:
        views = float(views or 0)
        avg = float(creator_avg_views or 0)
    except (TypeError, ValueError):
        return 0.0
    if avg <= 0:
        return 0.0
    return round(views / avg, 2)


def is_outperformer(views, creator_avg_views):
    try:
        avg = float(creator_avg_views or 0)
        return avg > 0 and (float(views or 0) / avg) >= OUTPERFORMER_RATIO
    except (TypeError, ValueError):
        return False


def parse_hook_rules(text=None):
    """VIRAL_METHOD.md se numbered hook rules nikalo.

    Returns list of dicts: {num, category, text}
    """
    if text is None:
        text = VIRAL_METHOD_PATH.read_text(encoding="utf-8")
    rules = []
    category = "General"
    in_hooks = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("## Hook Rules"):
            in_hooks = True
            continue
        if in_hooks and line.startswith("## ") and not line.startswith("### "):
            in_hooks = False
        if not in_hooks:
            continue
        if line.startswith("### "):
            category = line[4:].strip()
            continue
        m = re.match(r"^(\d+)\.\s+(.+)$", line)
        if m:
            rules.append({"num": int(m.group(1)), "category": category,
                          "text": m.group(2).strip()})
    return rules


def hook_rule_count(text=None):
    return len(parse_hook_rules(text))


# ---------------------------------------------------------------- breakdown

_CTA_WORDS = ("comment", "follow", "subscribe", "share", "like karo",
              "batao", "likho", "dekho", "part 2", "next")


def split_lines(transcript):
    text = (transcript or "").strip()
    if not text:
        return []
    # newline pehle, phir sentence punctuation
    parts = []
    for chunk in text.splitlines():
        chunk = chunk.strip()
        if not chunk:
            continue
        for sent in re.split(r"(?<=[।.!?])\s+", chunk):
            sent = sent.strip()
            if sent:
                parts.append(sent)
    return parts


def make_breakdown(transcript, title=""):
    """Transcript se hook / beats / scenes / CTA ka breakdown banao."""
    lines = split_lines(transcript)
    if not lines:
        return {"hook": title or "", "beats": [], "scenes": [], "cta": ""}
    hook = lines[0]
    cta = ""
    body = lines[1:]
    if body and any(w in body[-1].lower() for w in _CTA_WORDS):
        cta = body[-1]
        body = body[:-1]
    beats = []
    labels = ["Hook", "Stakes / Setup", "Escalation", "Twist / Mechanism",
              "Reveal", "Payoff"]
    n = len(body)
    for i, line in enumerate(body):
        if n <= 1:
            label = "Escalation"
        else:
            idx = min(int(i / max(n, 1) * (len(labels) - 1)) + 1, len(labels) - 1)
            label = labels[idx]
        beats.append({"label": label, "text": line})
    scenes = [{"scene": i + 1, "text": line} for i, line in enumerate(lines)]
    return {"hook": hook, "beats": beats, "scenes": scenes, "cta": cta}


# ------------------------------------------------------------- script gen

# Channel tone ke hisaab se hook templates. {topic} bhara jata hai.
_HOOK_TEMPLATES = {
    "history": [
        "{topic} — iske baare mein ek baat hai jo koi nahi batata.",
        "Jo tumne {topic} ke baare mein suna hai, woh aadha sach hai.",
        "Ek din aisa aaya jab {topic} ne sabko hairan kar diya.",
        "Sabko lagta hai {topic} aam si baat hai. Lekin asal kahani kuch aur hai.",
        "{topic} ki kahani shuru hoti hai ek chhoti si galti se.",
        "Kya tum jaante ho {topic} ke peeche chhupa raaz kya hai?",
    ],
    "horror": [
        "{topic} — us raat jo hua, woh koi bhool nahi paya.",
        "Us jagah jaana mana tha. Phir bhi woh gaya. {topic} ki kahani yahi se shuru hoti hai.",
        "Raat ke 2:40 baje the, jab {topic} wali ghatna shuru hui.",
        "Kehte hain {topic} ke baad wahan khamoshi chha gayi thi.",
        "Jo dikhai diya, woh wahan tha hi nahi. Yeh hai {topic} ki kahani.",
        "Agar tum hote, to kya darwaza kholte? {topic} suno, phir batao.",
    ],
    "general": [
        "{topic} — iske baare mein ek baat hai jo koi nahi batata.",
        "Jo tumne {topic} ke baare mein suna hai, woh aadha sach hai.",
        "Ek din aisa aaya jab {topic} ne sabko hairan kar diya.",
        "{topic} ki asal kahani tumne pehle nahi suni hogi.",
    ],
}

_BODY_TEMPLATES = {
    "history": [
        "Shuruaat bilkul aam thi, bilkul roz jaisi. Kisi ko zara bhi andaza nahi tha ki aage kya hone wala hai.",
        "Lekin phir ek aisi baat hui, ek chhota sa pal, jisne poori kahani ka rukh badal diya.",
        "Log hairan the. Kuch ko yakeen nahi hua, kuch bilkul chup reh gaye, aur kuch ne to dekhna hi band kar diya.",
        "Asal mein hua yeh tha ki haalaat dheere-dheere bigadte gaye, din-ba-din, aur kisi ne waqt par dhyaan hi nahi diya.",
        "Jab sach saamne aaya, to sabse zyada hairani unhi logon ko hui jo is kahani ke sabse paas the.",
        "Aaj bhi jab is baat ka zikr hota hai, log ruk kar poori kahani sunte hain, kyunki end sabse ajeeb hai.",
    ],
    "horror": [
        "Shuruaat mein sab bilkul aam laga. Hawa thandi thi, gali mein khamoshi thi, aur door kahin kutte bhonk rahe the.",
        "Phir ek awaaz aayi. Bahut halki si, jaise koi door se usi ka naam pukaar raha ho, baar-baar.",
        "Usne peeche mudke dekha. Wahan koi nahi tha. Lekin ehsaas pakka tha ki koi hai, bilkul paas.",
        "Asal mein woh jagah bahut purani thi, aur uski kahani us jagah se bhi zyada purani thi.",
        "Us raat ke baad usne wahan jaana hamesha ke liye chhod diya. Wajah usne aaj tak kisi ko nahi batayi.",
        "Kehte hain aaj bhi wahan raat ko, theek usi time par, wahi awaaz sunai deti hai.",
    ],
    "general": [
        "Shuruaat bilkul aam thi, bilkul roz jaisi. Kisi ko zara bhi andaza nahi tha ki aage kya hone wala hai.",
        "Lekin phir ek aisi baat hui, ek chhota sa pal, jisne poori kahani ka rukh badal diya.",
        "Log hairan the. Kuch ko yakeen nahi hua, kuch bilkul chup reh gaye, aur kuch ne to dekhna hi band kar diya.",
        "Asal mein hua yeh tha ki haalaat dheere-dheere badalte gaye.",
        "Jab sach saamne aaya, to sab ruk kar sunne lage.",
        "Aaj bhi yeh kahani sunai jati hai, aur har baar naya lagta hai.",
    ],
}

_CTA_TEMPLATES = [
    "Tum hote to kya karte? Comment mein batao, aur aisi kahani ke liye follow karo.",
    "Agar kahani achhi lagi to follow karo, kal ek aur aisi hi kahani launga.",
    "Apni raay comment mein likho, aur doston ke saath share karo.",
]


def _tone_key(channel_name="", brain=""):
    text = (channel_name + " " + brain).lower()
    if any(w in text for w in ("horror", "darr", "bhoot", "kahani")):
        return "horror"
    if any(w in text for w in ("history", "itihas", "historical")):
        return "history"
    return "general"


def generate_script(topic, channel_name="", brain="", breakdown=None,
                    seed=None, hook_override=None):
    """Template-based Hindi script (~45-60s, 120-150 shabd).

    breakdown diya ho to uske structure (beats ki ginti) ko follow karta hai,
    shabd copy nahi karta.
    """
    rng = random.Random(seed if seed is not None else topic)
    tone = _tone_key(channel_name, brain)
    topic_clean = (topic or "yeh kahani").strip().rstrip(".।")
    hook = hook_override or rng.choice(_HOOK_TEMPLATES[tone]).format(topic=topic_clean)
    # body ka order kahani ka order hai (setup->twist->reveal), shuffle nahi
    body_pool = list(_BODY_TEMPLATES[tone])
    # breakdown ke beats jitni body lines (4-6 ke beech)
    n_body = 6
    if breakdown and breakdown.get("beats"):
        n_body = max(5, min(6, len(breakdown["beats"])))
    lines = [hook] + body_pool[:n_body] + [rng.choice(_CTA_TEMPLATES)]
    script = "\n".join(lines)
    return {"script": script, "hook": hook, "tone": tone,
            "word_count": len(script.split()),
            "est_seconds": round(len(script.split()) / 2.4)}


def trial_variants(topic, channel_name="", brain="", seed=None):
    """3 trial variants: alag hook, wahi topic."""
    tone = _tone_key(channel_name, brain)
    templates = list(_HOOK_TEMPLATES[tone])
    rng = random.Random(seed if seed is not None else (topic or "") + "-trial")
    rng.shuffle(templates)
    variants = []
    for i, tpl in enumerate(templates[:3]):
        hook = tpl.format(topic=(topic or "yeh kahani").strip().rstrip(".।"))
        gen = generate_script(topic, channel_name, brain,
                              seed=f"{topic}-trial-{i}", hook_override=hook)
        variants.append(gen)
    return variants


def make_caption(topic, channel_name="", script=""):
    topic_clean = (topic or "Nayi Kahani").strip()
    hook = split_lines(script)[0] if script else topic_clean
    tags = ["#HindiShorts", "#Kahani", "#ReelsIndia", "#ViralReels"]
    low = (channel_name + topic_clean).lower()
    if any(w in low for w in ("horror", "darr", "bhoot")):
        tags = ["#HindiHorror", "#DarrKiKahani", "#HorrorStory", "#ReelsIndia"]
    elif any(w in low for w in ("itihas", "history")):
        tags = ["#ItihasShorts", "#HindiHistory", "#HistoryFacts", "#ReelsIndia"]
    return f"{hook}\n\n{topic_clean} — poori kahani video mein dekho.\n\n" + " ".join(tags) + "\n"
