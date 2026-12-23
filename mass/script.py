"""Every word in the game. Parody of the genre's habits, never of a real star or film."""
from __future__ import annotations

from dataclasses import dataclass

from mass.scene import Fight, Goal
from mass.ui import CREAM, GOLD, LEAF, MAGENTA, ORANGE, RED, TEAL


@dataclass(frozen=True)
class Speaker:
    name: str
    color: tuple
    face: str                 # painting name in cast.PAINTINGS; "" for someone only heard
    inner: bool = False       # a voice in Velu's head: italic, no quotation marks


@dataclass(frozen=True)
class Line:
    """check is a dice-roll tag shown before the text. cue is a bit of staging for the Talk scene:
    zoom (triple zoom on the speaker with thunder), thunder, dhan, flashback, back, pour, laugh, phone."""
    who: str
    text: str
    check: str = ""
    cue: str = ""


@dataclass(frozen=True)
class Choice:
    options: tuple            # ((what Velu says, (Line, ...)), ...)


WHO = {
    "velu": Speaker("VELU", GOLD, "face_velu"),
    "kamala": Speaker("KAAPI KAMALA", (110, 190, 170), "face_kamala"),
    "amma": Speaker("AMMA", (232, 150, 120), "face_amma"),
    "kesavan": Speaker("COCONUT KESAVAN", (214, 90, 60), "face_kesavan"),
    "husk": Speaker("HUSK BOY", (176, 140, 96), "face_husk"),
    "husk2": Speaker("OTHER HUSK BOY", (150, 130, 80), "face_husk"),
    "uncle": Speaker("CART OWNER, OFF SCREEN", (200, 190, 150), ""),
    "unknown": Speaker("UNKNOWN NUMBER", (190, 190, 200), "face_twin"),
    "twin": Speaker("VELU (?)", RED, "face_twin"),
    "logic": Speaker("LOGIC", (120, 170, 214), "face_logic", True),
    "mass": Speaker("MASS", GOLD, "face_mass", True),
    "sentiment": Speaker("AMMA SENTIMENT", (232, 130, 150), "face_sentiment", True),
    "bgm": Speaker("BACKGROUND SCORE", (190, 140, 220), "face_bgm", True),
    "physics": Speaker("PHYSICS", (150, 200, 150), "face_physics", True),
}

TITLE = "MASS ENTRY"
TAGLINE = "Gravity is only a suggestion."
BILLING = "SAMBAR PICTURES presents  a DIRECTOR EXPLOSION film  starring VOLTAGE STAR VELU  and introducing THE COW"
MENU = (("FIRST DAY FIRST SHOW", "start"), ("HOW TO BE MASS", "controls"), ("LEAVE BEFORE THE CLIMAX", "quit"))
CONTROLS = (
    ("up left down right", "Walk, or drive"),
    ("light", "Slap"), ("heavy", "Heavy slap"), ("launch", "Send them to the next district"),
    ("dodge", "Dodge. Handbrake in a vehicle"), ("style", "STYLE. Do it near people, or near danger"),
    ("special", "Punch dialogue, when MASS is full"), ("use", "Borrow a vehicle. Forever"), ("horn", "Horn. Mandatory"),
)

CERTIFICATE = (
    "CENTRAL BOARD OF MASS CERTIFICATION",
    "This film is certified  M  for MASS",
    "Fights: 34     Songs: cut, due to more fights     Story: applied for",
    "Physics was harmed in the making of this film.",
    "No cow was harmed. The cow harmed eleven lorries.",
)
LOADING = ("Folding the lungi", "Tying the wind machine to the hero", "Feeding the pigeons for the slow-motion shot",
           "Paying the background score", "Removing the plot", "Polishing one coconut", "Oiling the moustache")

# -- the hero's entry ---------------------------------------------------------
ENTRY_CARD = ("KUZHAMBUPURAM", "Golden hour. It is always golden hour here.")
ENTRY_BEFORE = (
    ("husk", "From today, every coconut in this bazaar belongs to Kesavan!"),
    ("uncle", "But sir... without coconut, how will people make chutney?"),
    ("husk", "Chutney is cancelled."),
    ("husk", "Will any hero come and stop us? In this heat?"),
)
ENTRY_WIND = (("husk", "Why is there wind?"), ("husk2", "Boss... why are we moving slowly?"))
ENTRY_REVEAL = (("reveal_foot", "THE FOOT"), ("reveal_hand", "THE HAND"), ("reveal_hair", "THE HAIR"),
                ("reveal_foot", "THE FOOT, AGAIN"), ("reveal_face", ""))
ENTRY_CREDIT = ("VOLTAGE STAR", "VELU", "in  \u2022  as  \u2022  and  \u2022  with  \u2022  VELU")
ENTRY_PROMPT = "One slap"
ENTRY_AFTER = ("velu", "One slap. Three people. Bulk order.")

# -- the coffee stall ------------------------------------------------------------
BRIEFING = (
    Line("kamala", "Velu. You destroyed four shops to come and drink one coffee."),
    Line("velu", "Entry is entry, akka."),
    Line("mass", "You could have walked in. But would the wind have walked in with you?"),
    Line("kamala", "One filter coffee. Strong. Unlike your employment history.", cue="pour"),
    Line("logic", "Ask her who those men were. Use nouns. Do not pose.", check="Trivial: Failure"),
    Choice((
        ("Who are these coconut people?", (
            Line("kamala", "Kesavan's men. The Husk Boys. Every coconut from here to the beach is locked in his godown. "
                           "He is holding them for ransom."),)),
        ("Nice coffee. Who should I hit?", (
            Line("kamala", "Finish the coffee first. Violence after. It is the same man for everything, anyway: Coconut Kesavan."),)),
        ("[Stare at the horizon for no reason.]", (
            Line("bgm", "Dhan. Dhan. DHANANA.", cue="dhan"),
            Line("kamala", "Are you posing? There is nobody there."),
            Line("mass", "There is always somebody there."),
            Line("kamala", "It is Coconut Kesavan you want. When you are finished."),)),
    )),
    Line("kamala", "No coconut, no chutney. Three days now, this whole town is eating dry idli."),
    Line("velu", "People are strong, akka. They will adjust."),
    Line("kamala", "Velu... this morning, your Amma ate a dry idli.", cue="thunder"),
    Line("velu", "...", cue="zoom"),
    Line("velu", "Amma.", cue="zoom"),
    Line("velu", "DRY?", cue="zoom"),
    Line("sentiment", "Flashback loading. You are six. It is raining. Indoors also.", check="Automatic: Success", cue="flashback"),
    Line("amma", "Eat, kanna. Take my chutney. I already ate."),
    Line("sentiment", "She had not already ate."),
    Line("physics", "Sir, this is Physics. Whatever you are about to do, please submit it in writing.",
         check="Impossible: Ignored", cue="back"),
    Line("velu", "Where is this godown?"),
    Line("kamala", "By the beach. But three of his white jeeps are on the road, looking for you."),
    Line("velu", "No, akka. They are looking for the ground. I will help them find it."),
    Line("kamala", "Take any vehicle. People here are used to it."),
    Line("mass", "Fold the lungi. It is time."),
)
JEEPS_DONE = (
    Line("physics", "Three jeeps. Combined air time: eleven seconds. I am taking voluntary retirement."),
    Line("mass", "Now the godown. Do not use the door like a normal person."),
)

GOALS = (
    Goal("stall", "reach", "Meet Kaapi Kamala at her coffee stall", place="stall"),
    Goal("jeeps", "wreck", "Flatten the Husk Boys' jeeps", count=3),
    Goal("godown", "reach", "Go to Kesavan's godown by the beach", place="godown"),
)
ROAM = "Free roam. The second half has not been written yet."

# -- the streets -----------------------------------------------------------------
BARK = {
    "husk_chase": ("That's him! The man with the wind!", "Get him! One at a time, politely!", "Kesavan will give bonus!",
                   "Give back our chutney!", "Hit him before the song starts!"),
    "husk_flying": ("I can see my house!", "Tell my wife I flew!", "AMMAAA!", "Why am I still going up?", "Is this overtime?"),
    "husk_jeep": ("The jeep is on EMI!", "Boss, the road has left us!", "I just washed this jeep!"),
    "extra_landed": ("SUPER, SIR!", "Once more! Once more!", "Selfie, thalaiva?", "My back pain is gone!",
                     "First time in business class!", "Best day of my life!", "My son will never believe this!"),
    "extra_dive": ("Hero is driving! Move!", "Ayyo!", "Not again!", "My tiffin!"),
    "extra_style": ("THALAIVAAA!", "Look at the hair!", "Whistle! WHISTLE!", "I am fainting, hold my bag!", "Goosebumps, sir!"),
    "driver_robbed": ("Take it, sir! It's on EMI!", "Second gear is sticking, sir!", "Please rate five stars!",
                      "Meter is already broken, sir!", "Keep it, sir! I wanted to be a singer!"),
    "cart": ("My mangoes!", "Every film! EVERY film!", "Why is there always a fruit cart?", "Send the bill to the producer!"),
    "kamala": ("Coffee, Velu? Or only explosions?", "You owe me for eleven coffees and one wall."),
}
COW = ("COW 1, YOU 0", "COW {n}, YOU 0", "The cow has not noticed.", "The cow is on its lunch break.")
STUNT = {"air": "FLYING AUTO!", "air_big": "AIRCRAFT PERMIT?!", "near": "NEAR MISS!", "launch": "DISHYUM!", "wreck": "SCRAP VALUE!",
         "style": "MASS!", "fans": "MASS x{n}!", "cart": "FRESH JUICE!", "no_look": "DID NOT LOOK BACK!"}
COMBO = ((5, "SEMMA!"), (10, "VERA LEVEL!"), (16, "THARU MAARU!"), (24, "WHOLE THEATRE IS STANDING!"))
NOISE = ("DISHYUM!", "DUMEEL!", "PALAAR!", "DAMAAL!", "GUMUK!", "TOINGG!", "DISHKYAON!")
WARNINGS = (
    "STATUTORY WARNING: Physics is injurious to entertainment",
    "Do not try this at home. Try it in someone else's auto",
    "No logic was used in this scene",
    "Stunt performed by a man who failed science",
    "This much air time requires a boarding pass",
    "Gravity could not be reached for comment",
)

# -- the godown -------------------------------------------------------------------
GODOWN = Fight(arena="godown", waves=(("husk", "husk"), ("husk", "tank", "husk")), boss="kesavan")
WAVE_LINES = ("He is one man! We are many! We will attack ONE BY ONE!", "New plan! One by one... but FASTER!")
BOSS_INTRO = (
    Line("kesavan", "HA. HA. HA. HA. HA.", cue="laugh"),
    Line("kesavan", "HA.", cue="laugh"),
    Line("velu", "Finished?"),
    Line("kesavan", "I have ten thousand coconuts. Eleven lorries. A godown with a beach view. What do YOU have?"),
    Line("bgm", "...", cue="dhan"),
    Line("velu", "I have Amma.", cue="zoom"),
    Line("logic", "That does not answer the question.", check="Medium: Failure"),
    Line("sentiment", "It answers EVERY question.", check="Automatic: Success"),
)
BOSS_RAGE = (
    Line("kesavan", "My shirt! You have made me remove my shirt!"),
    Line("velu", "It left on its own. Even the shirt has self-respect."),
    Line("kesavan", "Now we fight without shirts. This is the RULE."),
)
BOSS_BARKS = ("Do you know who my FATHER is?", "Coconut is not a fruit! It is a LIFESTYLE!", "I will make you into barfi!",
              "Stand still! This is a dramatic moment!", "My coconuts have coconuts!")
BOSS_HURT = ("My good moustache!", "That was my speaking tooth!", "Cut! CUT!")
BOSS_DOWN = "Wait... for the... second half..."
PUNCH_DIALOGUES = (
    "You brought a COCONUT to a CHUTNEY fight.",
    "I don't come late. TIME comes early.",
    "I don't call the police. The police call ME.",
    "Gravity asked my permission today. I said NO.",
    "Even my SHADOW has a fan club.",
    "Count to three. I will finish at TWO.",
    "When I sneeze, it rains in the NEXT DISTRICT.",
    "My LUNGI has seen more fights than your whole family.",
    "I am not in danger. Danger is in ME.",
)
FINISH = "THE END. (of the first half)"
REPLAY = ("ANGLE ONE", "ANGLE TWO", "ANGLE THREE, FOR THE BALCONY")
RETAKE = ("CUT! CUT!", "Velu sir, you are the hero. The hero cannot lose.", "One more take", "TAKE {n}")

# -- the interval -------------------------------------------------------------------
INTERVAL_CALL = (
    Line("unknown", "Well fought, Velu.", cue="phone"),
    Line("velu", "Who is this?"),
    Line("unknown", "Kesavan only held the coconuts. I hold... the idli batter.", cue="thunder"),
    Line("velu", "WHO ARE YOU?", cue="zoom"),
    Line("twin", "I am you.", cue="zoom"),
    Line("twin", "From the SECOND HALF."),
)
INTERVAL_WORDS = (("INTERVAL", None), ("\u0b87\u0b9f\u0bc8\u0bb5\u0bc7\u0bb3\u0bc8", "tamil"),
                  ("\u0c35\u0c3f\u0c30\u0c3e\u0c2e\u0c02", "telugu"), ("\u0d07\u0d1f\u0d35\u0d47\u0d33", "malayalam"),
                  ("\u0cae\u0ca7\u0ccd\u0caf\u0c82\u0ca4\u0cb0", "kannada"))
INTERVAL_NOTES = ("Dual role. Single salary.", "Coffee, samosa and popcorn are available at unreasonable prices.",
                  "Second half begins when the producer finds money.")
STAT_LINES = (("launched", "People launched", "{:.0f}"), ("highest", "Highest flight", "{:.1f} m"),
              ("borrowed", "Vehicles borrowed", "{:.0f}"), ("style", "Times you did style", "{:.0f}"),
              ("cow", "Lost to the cow", "{:.0f}"), ("takes", "Takes needed", "{:.0f}"))
INTERVAL_MENU = (("BACK TO THE STREETS", "streets"), ("ONCE MORE! ONCE MORE!", "again"), ("GO HOME", "quit"))
