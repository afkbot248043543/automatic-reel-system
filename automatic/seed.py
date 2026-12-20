"""Demo seed data — sab DEMO labelled hai, asli data nahi."""
from .db import now_iso

CHANNELS = [
    ("Itihas Shorts", "Hindi history shorts",
     "Tone: hairani + sach. Har kahani mein saal/naam/jagah specific rakho. "
     "Hook pehli line mein, reveal aakhri 10 second mein. Jhootha claim bilkul nahi. "
     "Hindi simple, chhote vakya. CTA: comment mein raay + follow."),
    ("Darr Ki Kahani", "Hindi horror stories",
     "Tone: dheere-dheere badhta darr. Awaaz, khamoshi, mana ki gayi jagah — "
     "yeh teen cheezein har kahani mein. Kahani ko kahani bolke rakho, asli insaan "
     "par ilzaam nahi. End mein ek sawal chhodo. CTA: comment + follow."),
]

# (channel_index, creator, title, views, creator_avg_views, likes, comments, transcript)
DEMO_REELS = [
    (0, "@demo.itihas", "DEMO: 1919 mein gud ki lehar ne sheher dubo diya",
     2400000, 180000, 145000, 3200,
     "1919 mein ek din gud ki lehar ne poora sheher dubo diya.\n"
     "Tank itna bada tha ki usmein 23 lakh gallon gud bhara tha.\n"
     "Jab tank phata, lehar deewaar ki tarah aayi.\n"
     "Logon ko bhaagne ka waqt hi nahi mila.\n"
     "Aaj bhi wahan ki hawa mein meethi khushboo aati hai.\n"
     "Tum hote to kya karte? Comment mein batao."),
    (0, "@demo.itihas", "DEMO: Woh sainik jo 29 saal jungle mein raha",
     980000, 180000, 72000, 1800,
     "Ek sainik 29 saal tak jungle mein chhupa raha.\n"
     "Use pata hi nahi tha ki ladai khatam ho chuki hai.\n"
     "Woh har din dushman ka intezaar karta tha.\n"
     "Jab sach pata chala, woh rone laga.\n"
     "Aisi kahani aur sunni hai to follow karo."),
    (0, "@demo.history", "DEMO: Nadi mein aag lag gayi thi",
     1500000, 420000, 89000, 2100,
     "Kya ek nadi mein aag lag sakti hai?\n"
     "1969 mein ek nadi sach mein jal uthi thi.\n"
     "Paani mein itna kachra tha ki aag pakad gayi.\n"
     "Us din ke baad kanoon badal gaya.\n"
     "Comment mein batao, aaj aisa ho to kya hoga?"),
    (0, "@demo.history", "DEMO: Billi jo space gayi thi",
     310000, 420000, 21000, 640,
     "Ek billi ko space bheja gaya tha.\n"
     "Uska naam tha Felicette.\n"
     "Woh sahi salamat wapas aayi.\n"
     "Lekin uski kahani koi nahi sunata.\n"
     "Follow karo aisi kahani ke liye."),
    (0, "@demo.itihas", "DEMO: Tower bechne wala aadmi",
     2600000, 180000, 198000, 5400,
     "Ek aadmi ne poora tower bech diya tha.\n"
     "Woh tower uska tha hi nahi.\n"
     "Usne nakli kagaz banaye aur khariddaar ko bula liya.\n"
     "Khariddaar ne paise de diye aur chup raha.\n"
     "Kyunki use sharam aa rahi thi ki woh thaga gaya.\n"
     "Tum hote to police ko batate? Comment karo."),
    (0, "@demo.history", "DEMO: Gaon jahan har ghar mein judwa hain",
     190000, 420000, 12000, 380,
     "Ek gaon hai jahan har ghar mein judwa bachche hain.\n"
     "Koi nahi jaanta aisa kyun hai.\n"
     "Doctor bhi hairan hain.\n"
     "Follow karo."),
    (1, "@demo.darr", "DEMO: Chhat par chaauthi thali",
     1800000, 150000, 132000, 4100,
     "Har raat chhat par chaar thali rakhi jati thi.\n"
     "Subah teen khaali milti, chaauthi bhari rehti.\n"
     "Ek raat usne chhup kar dekha.\n"
     "2:40 par seedhiyon par kadmon ki awaaz aayi.\n"
     "Jo upar aaya, woh insaan nahi tha.\n"
     "Tum darwaza kholte? Comment mein batao."),
    (1, "@demo.darr", "DEMO: Aakhri local train",
     720000, 150000, 48000, 1300,
     "Aakhri train mein woh akela tha.\n"
     "Phir ek buddha aadmi aakar saamne baith gaya.\n"
     "Usne kaha, agle station par mat utarna.\n"
     "Train ruki, darwaza khula, bahar andhera tha.\n"
     "Buddha gayab tha.\n"
     "Follow karo, kal dusra hissa."),
    (1, "@demo.horror", "DEMO: Tasveer mein ek aadmi zyada tha",
     2900000, 600000, 210000, 6800,
     "Photo mein paanch log the, lekin ghar mein chaar hi the.\n"
     "Paanchva aadmi peeche khada muskura raha tha.\n"
     "Kisi ne use pehle kabhi nahi dekha tha.\n"
     "Agli photo mein woh aur paas aa gaya tha.\n"
     "Uske baad unhone photo khinchna band kar diya.\n"
     "Comment mein batao, tum photo delete karte ya rakhte?"),
    (1, "@demo.horror", "DEMO: Band kamre se ghanti ki awaaz",
     410000, 600000, 26000, 720,
     "Band kamre se ghanti ki awaaz aati thi.\n"
     "Kamra 10 saal se band tha.\n"
     "Ek din taala khola gaya.\n"
     "Andar sirf ek ghanti thi, aur woh hil rahi thi.\n"
     "Follow karo."),
    (1, "@demo.darr", "DEMO: Naam pukarne wali awaaz",
     1350000, 150000, 97000, 2900,
     "Raat ko koi uska naam pukaarta tha.\n"
     "Awaaz uski maa jaisi thi, lekin maa so rahi thi.\n"
     "Dadi ne kaha tha, teesri baar jawab mat dena.\n"
     "Teesri raat awaaz darwaze ke bilkul paas se aayi.\n"
     "Usne jawab nahi diya. Subah darwaze par naakhun ke nishan the.\n"
     "Tum jawab dete? Comment karo."),
    (1, "@demo.horror", "DEMO: Purani haveli ka kuwaan",
     260000, 600000, 15000, 410,
     "Haveli ke kuwaan mein paani kabhi sookha nahi.\n"
     "Log kehte hain neeche kuch hai.\n"
     "Ek baar rassi neeche gayi, wapas nahi aayi.\n"
     "Follow karo aisi kahani ke liye."),
]


def seed_if_empty(conn):
    if conn.execute("SELECT COUNT(*) c FROM channels").fetchone()["c"]:
        return False
    channel_ids = []
    for name, niche, brain in CHANNELS:
        cur = conn.execute("INSERT INTO channels (name, niche, brain) VALUES (?,?,?)",
                           (name, niche, brain))
        channel_ids.append(cur.lastrowid)
    for idx, creator, title, views, avg, likes, comments, transcript in DEMO_REELS:
        conn.execute(
            """INSERT INTO reels (channel_id, url, creator, title, views,
                 creator_avg_views, likes, comments, transcript, is_demo, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,1,?)""",
            (channel_ids[idx], "", creator, title, views, avg, likes, comments,
             transcript, now_iso()))
    conn.commit()
    return True
