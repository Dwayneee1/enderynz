"""
ENDERYNZ - a Doodle Jump style climber with six blocky heroes to choose from.
Hop through 16 biomes: Forest -> Lake -> ... -> Tundra. Grab coins, then spend them in the
shop on boosts, Revivals and Death Totems.

Setup:   pip install pygame-ce      (or pygame)
Run:     python sky_hop.py
Controls: LEFT/RIGHT or A/D move, SPACE start / retry, 1-6 use boosts,
          R revive (game-over screen), ESC back to menu
New:      Shop > Trails (12 player trails, 1 free), Daily Login gift (top right, 30 days,
          day 30 = exclusive hero SERAPHIM, or buy it in Shop > Hero for 1000 diamonds)
Optional: put a .ttf file at  fonts/game.ttf  to restyle every piece of text,
          and/or  fonts/title.ttf  to restyle just the game name on the menu.
Boss:     sounds/boss_fight.mp3 plays for the Ice King (build-up in the 10 s calm, drop = he arrives).
"""
import array
import colorsys
import datetime
import json
import math
import os
import random
import sys

import pygame

GAME_NAME = "Enderynz"
TAGLINE = ("Rip through 16 biomes.", "Beat the Ice King.")      # shown as two centred lines

W, H = 480, 720
FPS = 60
SEG = 100          # meters of climbing per biome
AD_IDX = 12        # index of "Angels & Demons" - they hunt you here
CRACK_FRAMES = 60  # a cracking slab waits this long (1 second) before it falls
MAX_STOCK = 9
ALIEN_IDX = 14     # Alien Planet - a UFO hunts you here
ALIEN_WAIT = 20    # seconds before the alien UFO starts shooting
TUNDRA_IDX = 15    # Tundra - the Ice King Behemoth boss
BOSS_LEN = 300     # meters you must climb in the Tundra to defeat the boss
BOSS_START = TUNDRA_IDX * SEG
BOSS_END = BOSS_START + BOSS_LEN
BOSS_K = 1.5       # boss draw scale
BOSS_Y = 190       # boss hover height on screen
UFO_K = 1.1
UFO_Y = 112

# ---- Ice King entrance. sounds/boss_fight.mp3 (~140 BPM) has its beat DROP ~8.98 s into the file
# (measured at sample level: silence, then the full bass hit at 8.965 s - 8.99 s depending on the MP3 decoder's
# encoder-delay handling). The build-up therefore starts ~1.02 s after the Alien Planet -> Tundra black fade
# begins, so that the drop lands on the 10 s mark - the moment he arrives.
BOSS_COOLDOWN_MS = 10000   # calm before the Ice King arrives (counted from the biome change)
BOSS_DROP_MS = 8980        # where the beat drops inside boss_fight.mp3 (8965-8990 ms)
BOSS_SYNC_MS = 0           # nudge (+ later / - earlier) if the drop feels early or late on your speakers
FLY_SCROLL_WAIT = 1.0     # flight mode: px/frame the world drifts down while waiting for the Ice King
FLY_SCROLL_BOSS = 2.2     # flight mode: px/frame during the fight (the climb meter fills by itself)
DASH_FRAMES = 9           # dash: how long the burst lasts (frames)
DASH_SPEED = 17.0         # dash: px/frame during the burst (~150 px in total)
DASH_COOLDOWN = 120       # dash: frames before you can dash again (2 s)
ICE_COLS = ((255, 255, 255), (205, 238, 255), (160, 215, 255), (225, 247, 255))   # Ice King particle palette
CREDITS_TEXT = "MADE BY: Zir Dwayne"
BOSS_CEIL = int(BOSS_Y + 40 * BOSS_K)   # while the Ice King is alive you cannot fly above this line (his mouth level)
FLY_TOP = 112             # flight mode: highest the plane may go (keeps clear of the boss bar)
BOSS_VOL = 1.0             # boss theme volume (the normal background music plays at 0.5)

# ---- biomes (in climbing order): name, sky colour, platform colour
BIOMES = [
    ("Forest",           (160, 214, 240), (112, 192, 72)),
    ("Lake",             (130, 196, 238), (150, 104, 62)),
    ("Desert",           (252, 224, 156), (190, 120, 62)),
    ("Jungle",           (58, 134, 92),   (140, 92, 48)),
    ("Snow",             (226, 238, 250), (120, 196, 236)),
    ("Volcano",          (70, 26, 26),    (236, 112, 40)),
    ("Abyss Ocean",      (10, 42, 92),    (240, 120, 140)),
    ("Prehistoric",      (196, 166, 104), (112, 150, 70)),
    ("Stormlands",       (62, 72, 94),    (172, 184, 206)),
    ("Cosmic",           (20, 10, 52),    (184, 124, 255)),
    ("Cherry Blossom",   (255, 228, 238), (214, 106, 148)),
    ("Titan Temple",     (52, 30, 70),    (240, 196, 70)),
    ("Angels & Demons",  (176, 104, 144), (255, 214, 90)),
    ("Enchanted Forest", (30, 20, 62),    (120, 255, 172)),
    ("Alien Planet",     (40, 92, 74),    (255, 100, 200)),
    ("Tundra",           (172, 202, 228), (86, 140, 204)),
]

# one pet per biome (same order as BIOMES): name, drawing kind. It tags along and swaps as you climb.
PETS = [("Fox Kit", "fox"), ("Duckling", "duck"), ("Fennec", "fennec"), ("Parrot", "parrot"),
        ("Penguin", "penguin"), ("Fire Sprite", "flame"), ("Jellyfish", "jelly"), ("Baby Dino", "dino"),
        ("Thunder Cloud", "thunder"), ("Star Sprite", "star"), ("Sakura Bunny", "bunny"),
        ("Baby Gorilla", "gorilla"), ("Cherub Imp", "imp"), ("Fairy", "fairy"), ("Alien Blob", "blob"),
        ("Baby Mammoth", "mammoth")]

# pets are bought with coins in the Pets screen (one price per pet, same order as PETS)
PET_PRICES = [300, 400, 500, 600, 750, 900, 1050, 1200, 1400, 1600, 1850, 2100, 2400, 2700, 3000, 3500]
DIAMOND_VALUE = 200     # 1 diamond = 200 coins (earned by beating the Ice King; spent automatically when you are short)

# ---- player trails (Shop > Trails). Short, soft tails so they never hide the hero.
TRAIL_AGE = 22          # a trail dot lives 22 frames (~0.37 s)
TRAIL_MAX_LEN = 130     # the tail is never longer than ~130 px
TRAIL_ALPHA = 205       # opacity at the head (out of 255, about 80%) - fades to 0 at the tip
TRAILS = [
    dict(name="Starter Dust",  price=0,    kind="dust",     c1=(255, 226, 120), c2=(255, 255, 255)),
    dict(name="Sky Ribbon",    price=150,  kind="ribbon",   c1=(140, 215, 255), c2=(90, 150, 255)),
    dict(name="Flame Wisp",    price=250,  kind="flame",    c1=(255, 236, 120), c2=(255, 80, 30)),
    dict(name="Frost Shards",  price=300,  kind="frost",    c1=(220, 248, 255), c2=(110, 190, 255)),
    dict(name="Leaf Drift",    price=350,  kind="leaf",     c1=(120, 205, 80),  c2=(60, 150, 60)),
    dict(name="Pixel Pop",     price=400,  kind="pixel",    c1=(255, 90, 130),  c2=(90, 205, 255)),
    dict(name="Cosmic Stars",  price=500,  kind="star",     c1=(255, 230, 120), c2=(190, 150, 255)),
    dict(name="Shadow Smoke",  price=600,  kind="smoke",    c1=(130, 90, 180),  c2=(50, 26, 84)),
    dict(name="Sakura Petals", price=700,  kind="petal",    c1=(255, 170, 200), c2=(255, 228, 238)),
    dict(name="Neon Pulse",    price=850,  kind="neon",     c1=(255, 60, 200),  c2=(60, 230, 255)),
    dict(name="Electric Arc",  price=1000, kind="electric", c1=(255, 246, 150), c2=(120, 200, 255)),
    dict(name="Rainbow Streak", price=1300, kind="rainbow", c1=(255, 255, 255), c2=(255, 255, 255)),
]

# ---- redeem codes (menu > "Code", top left): code -> (coins, diamonds). Typing is case-insensitive; reusable.
REDEEM_CODES = {"ZIRDWAYNE": (100000, 100000)}
RESET_CODE = "RESETME"      # wipes ALL progress back to a fresh install (settings like music/difficulty are kept)

# ---- 30-day daily login: (coins, diamonds) for days 1-29. Day 30 = exclusive character.
LOGIN_DAYS = 30
LOGIN_REWARDS = [
    (50, 0), (75, 0), (0, 1), (100, 0), (125, 0), (150, 0),                 # 1-6
    (0, 2), (150, 0), (175, 0), (0, 2), (200, 0), (225, 0),                 # 7-12
    (250, 0), (0, 3), (250, 0), (275, 0), (0, 3), (300, 0),                 # 13-18
    (325, 0), (350, 0), (0, 4), (350, 0), (375, 0), (0, 4),                 # 19-24
    (400, 0), (450, 0), (500, 0), (0, 5), (600, 2),                         # 25-29
    (0, 0),                                                                 # 30 - SERAPHIM
]

# scenery per biome: hills (back/front), prop on the hills, floating thing, weather particles
SCENES = [
    dict(h1=(120, 190, 120), h2=(74, 156, 74), prop="tree", fl="cloud", pt="leaf", pc=(120, 190, 70)),
    dict(h1=(104, 170, 112), h2=(66, 140, 210), prop="water", fl="cloud", pt=None),
    dict(h1=(236, 196, 120), h2=(216, 164, 88), prop="cactus", fl="bird", pt="dust",
         pc=(235, 205, 150), bc=(70, 50, 40), sun=True),
    dict(h1=(34, 120, 66), h2=(22, 88, 48), prop="palm", fl="toucan", pt="leaf",
         pc=(60, 170, 70), bc=(220, 60, 60), vines=True, jungle=True, rays=True, rc=(230, 255, 170, 26),
         pxs=((30, 1.1), (110, 0.8), (190, 1.2), (275, 0.9), (350, 1.15), (430, 0.85))),
    dict(h1=(188, 206, 232), h2=(244, 248, 253), prop="pine", fl="cloud", pt="snow",
         fc=(240, 244, 250), mt=(150, 172, 206), cap=(250, 252, 255)),
    dict(h1=(96, 34, 28), h2=(52, 20, 20), prop="volcano", fl="cloud", pt="ember",
         fc=(84, 62, 62), glow=True, dragon=True, pxs=((110, 2.2), (360, 1.6))),
    dict(h1=(12, 56, 110), h2=(8, 38, 78), prop="kelp", fl="fish", pt="bubble", rays=True, kraken=True),
    dict(h1=(168, 146, 84), h2=(110, 134, 58), prop="fern", fl="ptero", pt="dust",
         pc=(200, 180, 120), mt=(124, 74, 52), cap=(255, 120, 50), trex=True),
    dict(h1=(44, 52, 70), h2=(30, 36, 50), prop="rock", fl="storm", pt="rain", storm=True),
    dict(h1=None, h2=None, prop=None, fl="planet", pt="star", cosmic=True, fn=4),
    dict(h1=(255, 206, 220), h2=(242, 164, 194), prop="cherry", fl="cloud", pt="petal",
         fc=(255, 242, 246), trunk=(100, 66, 54), blossom=(255, 176, 204), sakura=True),
    dict(h1=(92, 60, 96), h2=(62, 40, 74), prop="temple", fl=None, pt="dust",
         pc=(255, 224, 130), rays=True, rc=(255, 210, 110, 34), gorilla=True,
         pxs=((70, 0.9), (420, 1.0)), fn=0),
    dict(h1=None, h2=None, prop=None, fl=None, pt="spark", split=True, fn=0),
    dict(h1=(44, 32, 98), h2=(28, 22, 68), prop="mushroom", fl="moon", pt="firefly",
         trunk=(36, 24, 70), fn=5, pxs=((70, 1.3), (200, 1.0), (330, 1.4), (440, 1.1))),
    dict(h1=(34, 116, 104), h2=(22, 84, 84), prop="crystal", fl="ufo", pt="spore", fn=5),
    dict(h1=(150, 182, 212), h2=(228, 240, 250), prop="spike", fl="cloud", pt="snow",
         fc=(236, 244, 252), aurora=True, mt=(130, 160, 196), cap=(246, 250, 255)),
]
FLOAT_SPEED = {"bird": 4, "fish": 3, "ptero": 3.5, "storm": 1.2, "planet": 0.3, "block": 0.2,
               "wing": 0.5, "moon": 0.1, "ufo": 2, "toucan": 3}


OUTLINE = (34, 34, 34)
HEAD = (245, 205, 48)
TORSO = (13, 105, 172)
LEGS = (75, 151, 75)

HERE = os.path.dirname(os.path.abspath(__file__))
ANDROID = "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ
DATA = os.environ.get("ANDROID_PRIVATE", HERE) if ANDROID else HERE     # saves go to the app's private folder on Android
HS_FILE = os.path.join(DATA, "highscore.txt")
SET_FILE = os.path.join(DATA, "settings.json")
PROFILE_FILE = os.path.join(DATA, "profile.json")
FONT_FILE = os.path.join(HERE, "fonts", "game.ttf")
TITLE_FONT_FILE = os.path.join(HERE, "fonts", "title.ttf")      # optional: just for the game name

SND_DIR = os.path.join(HERE, "sounds")
LOBBY_MUSIC = os.path.join(SND_DIR, "Lobby_Bg_music.ogg")
GAME_MUSIC = os.path.join(SND_DIR, "BG_music.ogg")
DEATH_SOUND = os.path.join(SND_DIR, "Death_sfx.mp3")
BOSS_MUSIC = os.path.join(SND_DIR, "boss_fight.mp3")

# gap = (base, cap) between platforms, move/crumble = trap multipliers, width = platform width,
# reward = score & coin multiplier, chase = seconds before the Angels & Demons catch you
DIFFICULTY = {
    "Easy":   dict(gap=(70, 130), move=0.5, crumble=0.5, spring=0.10, width=82, reward=0.8, chase=40, boss=1.3, blen=250,
                   desc=("Wide platforms, fewer traps", "A&D wait 40s - Ice King 250 m - rewards x0.8")),
    "Medium": dict(gap=(95, 165), move=1.0, crumble=1.0, spring=0.06, width=66, reward=1.0, chase=25, boss=1.0, blen=300,
                   desc=("Balanced platforms and traps", "A&D wait 25s - Ice King 300 m - rewards x1.0")),
    "Hard":   dict(gap=(108, 185), move=1.5, crumble=1.5, spring=0.04, width=54, reward=1.3, chase=15, boss=0.75, blen=400,
                   desc=("Narrow platforms, many traps", "A&D wait 15s - Ice King 400 m - rewards x1.3")),
}
SPEEDS = {"Slow": 5.0, "Normal": 6.0, "Fast": 7.5}

# key, name, price, description
ITEMS = [
    ("rocket", "Rocket Boost", 50, "Key 1: blast up ~100 m"),
    ("boots", "Spring Boots", 45, "Key 2: 8 super bounces"),
    ("magnet", "Coin Magnet", 40, "Key 3: pulls coins, 20s"),
    ("shield", "Bubble Shield", 60, "Key 4: invincible, 10s"),
    ("double", "Double Coins", 55, "Key 5: coins worth x2, 30s"),
    ("mega", "Mega Rocket", 120, "Key 6: blast up ~300 m"),
    ("revive", "Revival", 80, "Press R after you die"),
    ("totem", "Death Totem", 150, "Auto-saves you once"),
]

SFX_DEFS = {
    "coin": ((988, 1319), 0.06, 0.35), "coin5": ((784, 988, 1319, 1568), 0.06, 0.35),
    "buy": ((660, 880, 1175), 0.08, 0.4), "deny": ((200, 150), 0.1, 0.4),
    "totem": ((523, 659, 784, 1047, 1319, 1568), 0.11, 0.4), "revive": ((392, 523, 659, 784), 0.09, 0.4),
    "boost": ((300, 420, 560, 760), 0.05, 0.35), "warn": ((220, 185, 220, 185), 0.12, 0.4),
    "click": ((700,), 0.03, 0.25),
    "dash": ((330, 480), 0.04, 0.08),          # soft whoosh - much quieter than "boost" so it never drowns the boss theme
    "thunder": ((110, 85, 65, 50), 0.14, 0.4),
}


def lerpc(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def theme(alt):
    idx = min(int(alt // SEG), len(BIOMES) - 1)
    name, bg, plat = BIOMES[idx]
    frac = (alt % SEG) / SEG
    if idx < len(BIOMES) - 1 and frac > 0.8:      # fade into the next biome
        t = (frac - 0.8) / 0.2
        _, nbg, nplat = BIOMES[idx + 1]
        bg, plat = lerpc(bg, nbg, t), lerpc(plat, nplat, t)
    return idx, name, bg, plat


def load_best():
    try:
        with open(HS_FILE) as f:
            return int(f.read().strip())
    except Exception:
        return 0


def save_best(v):
    try:
        with open(HS_FILE, "w") as f:
            f.write(str(v))
    except Exception:
        pass


def load_settings():
    s = {"difficulty": "Medium", "speed": "Normal", "music": True, "sfx": True, "pets": True, "character": 0}
    try:
        with open(SET_FILE) as f:
            data = json.load(f)
        d = data.get("difficulty")
        if d == "Normal":                 # old name for the middle level
            d = "Medium"
        if d in DIFFICULTY:
            s["difficulty"] = d
        if data.get("speed") in SPEEDS:
            s["speed"] = data["speed"]
        for k in ("music", "sfx", "pets"):
            if isinstance(data.get(k), bool):
                s[k] = data[k]
        c = data.get("character")
        if isinstance(c, int) and 0 <= c < len(CHARACTERS):
            s["character"] = c
    except Exception:
        pass
    return s


def save_settings(s):
    try:
        with open(SET_FILE, "w") as f:
            json.dump(s, f)
    except Exception:
        pass


def load_profile():
    p = {"coins": 0, "inv": {it[0]: 0 for it in ITEMS}, "diamonds": 0, "pets": [],
         "trails": [], "trail": -1, "chars": [], "login": {"claimed": 0, "last": ""}}
    try:
        with open(PROFILE_FILE) as f:
            data = json.load(f)
        p["coins"] = max(0, int(data.get("coins", 0)))
        p["diamonds"] = max(0, int(data.get("diamonds", 0)))
        p["pets"] = [i for i in data.get("pets", []) if isinstance(i, int) and 0 <= i < len(PETS)]
        for k in p["inv"]:
            p["inv"][k] = int(clamp(int(data.get("inv", {}).get(k, 0)), 0, MAX_STOCK))
        p["trails"] = [i for i in data.get("trails", []) if isinstance(i, int) and 0 <= i < len(TRAILS)]
        t = data.get("trail", -1)
        p["trail"] = t if isinstance(t, int) and t in p["trails"] else -1
        p["chars"] = [i for i in data.get("chars", []) if isinstance(i, int) and 0 <= i < len(CHARACTERS)]
        lg = data.get("login", {})
        p["login"] = {"claimed": int(clamp(int(lg.get("claimed", 0)), 0, LOGIN_DAYS)), "last": str(lg.get("last", ""))}
    except Exception:
        pass
    return p


def save_profile(coins, inv, diamonds=0, pets=(), extra=None):
    try:
        data = {"coins": coins, "inv": inv, "diamonds": diamonds, "pets": list(pets)}
        if extra:
            data.update(extra)
        with open(PROFILE_FILE, "w") as f:
            json.dump(data, f)
    except Exception:
        pass


def make_tone(freqs, dur, vol):
    """Tiny synthesized beep sequence (no extra audio files needed)."""
    try:
        init = pygame.mixer.get_init()
        if not init or init[1] != -16:
            return None
        rate, _, ch = init
        buf = array.array("h")
        for f in freqs:
            n = int(rate * dur)
            for i in range(n):
                v = int(32767 * vol * (1 - i / n) * math.sin(2 * math.pi * f * i / rate))
                for _ in range(ch):
                    buf.append(v)
        return pygame.mixer.Sound(buffer=buf.tobytes())
    except Exception:
        return None


# ---------------------------------------------------------------- characters
def draw_wing(s, x, y, k, sg, flap, col, edge, bat):
    if bat:
        pts = [(x, y), (x + sg * 10 * k, y - 30 * k + flap), (x + sg * 34 * k, y - 46 * k + flap),
               (x + sg * 30 * k, y - 24 * k + flap), (x + sg * 54 * k, y - 28 * k + flap),
               (x + sg * 38 * k, y - 8 * k + flap / 2), (x + sg * 46 * k, y + 6 * k + flap / 2),
               (x + sg * 20 * k, y + 2 * k), (x + sg * 10 * k, y + 16 * k)]
    else:
        pts = [(x, y), (x + sg * 8 * k, y - 38 * k + flap), (x + sg * 34 * k, y - 52 * k + flap),
               (x + sg * 58 * k, y - 36 * k + flap), (x + sg * 54 * k, y - 14 * k + flap / 2),
               (x + sg * 40 * k, y + 2 * k), (x + sg * 16 * k, y + 12 * k)]
    pygame.draw.polygon(s, col, pts)
    pygame.draw.polygon(s, edge, pts, 2)
    for p in pts[2:-1]:                                    # feather / bone lines
        pygame.draw.line(s, edge, (x, y), p, 1)


def draw_angel(s, x, y, k, t):
    """(x, y) = top-centre of the head."""
    flap = math.sin(t * 0.12) * 7 * k
    for sg in (-1, 1):
        draw_wing(s, x + sg * 8 * k, y + 26 * k, k, sg, flap, (255, 255, 255), (230, 190, 90), False)
    robe = [(x - 12 * k, y + 16 * k), (x + 12 * k, y + 16 * k), (x + 17 * k, y + 52 * k), (x - 17 * k, y + 52 * k)]
    pygame.draw.polygon(s, (250, 250, 255), robe)
    pygame.draw.polygon(s, OUTLINE, robe, 2)
    pygame.draw.rect(s, (255, 215, 80), (x - 12 * k, y + 28 * k, 24 * k, 4 * k))          # gold sash
    for ax in (-18, 12):
        pygame.draw.rect(s, HEAD, (x + ax * k, y + 18 * k, 6 * k, 18 * k))
        pygame.draw.rect(s, OUTLINE, (x + ax * k, y + 18 * k, 6 * k, 18 * k), 2)
    pygame.draw.line(s, (255, 225, 110), (x + 22 * k, y + 52 * k), (x + 22 * k, y + 2 * k), max(2, int(3 * k)))
    pygame.draw.line(s, (255, 245, 190), (x + 14 * k, y + 22 * k), (x + 30 * k, y + 22 * k), max(2, int(3 * k)))
    pygame.draw.rect(s, HEAD, (x - 8 * k, y, 16 * k, 16 * k))
    pygame.draw.rect(s, OUTLINE, (x - 8 * k, y, 16 * k, 16 * k), 2)
    pygame.draw.rect(s, OUTLINE, (x - 4 * k, y + 5 * k, 2 * k, 3 * k))
    pygame.draw.rect(s, OUTLINE, (x + 2 * k, y + 5 * k, 2 * k, 3 * k))
    pygame.draw.ellipse(s, (255, 230, 90), (x - 12 * k, y - 12 * k, 24 * k, 8 * k), max(2, int(3 * k)))   # halo


def draw_demon(s, x, y, k, t):
    flap = math.sin(t * 0.14 + 1) * 7 * k
    for sg in (-1, 1):
        draw_wing(s, x + sg * 8 * k, y + 26 * k, k, sg, flap, (70, 10, 34), (255, 70, 50), True)
    tail = [(x, y + 44 * k), (x + 14 * k, y + 54 * k), (x + 26 * k, y + 48 * k), (x + 32 * k, y + 56 * k)]
    pygame.draw.lines(s, (200, 30, 40), False, tail, max(2, int(3 * k)))
    pygame.draw.polygon(s, (230, 40, 40), [(x + 28 * k, y + 52 * k), (x + 40 * k, y + 58 * k), (x + 30 * k, y + 64 * k)])
    for lx in (-10, 1):
        pygame.draw.rect(s, (60, 10, 20), (x + lx * k, y + 38 * k, 9 * k, 16 * k))
        pygame.draw.rect(s, OUTLINE, (x + lx * k, y + 38 * k, 9 * k, 16 * k), 2)
    pygame.draw.rect(s, (160, 24, 34), (x - 11 * k, y + 16 * k, 22 * k, 24 * k))
    pygame.draw.rect(s, OUTLINE, (x - 11 * k, y + 16 * k, 22 * k, 24 * k), 2)
    for ax in (-17, 11):
        pygame.draw.rect(s, (222, 52, 52), (x + ax * k, y + 18 * k, 6 * k, 18 * k))
        pygame.draw.rect(s, OUTLINE, (x + ax * k, y + 18 * k, 6 * k, 18 * k), 2)
    pygame.draw.line(s, (60, 40, 40), (x - 22 * k, y + 56 * k), (x - 22 * k, y + 6 * k), max(2, int(3 * k)))   # trident
    for dx in (-26, -22, -18):
        pygame.draw.line(s, (255, 90, 60), (x + dx * k, y + 14 * k), (x + dx * k, y + 4 * k), max(1, int(2 * k)))
    pygame.draw.rect(s, (222, 52, 52), (x - 8 * k, y, 16 * k, 16 * k))
    pygame.draw.rect(s, OUTLINE, (x - 8 * k, y, 16 * k, 16 * k), 2)
    for sg in (-1, 1):                                                      # horns
        pygame.draw.polygon(s, (30, 8, 8), [(x + sg * 3 * k, y + 1 * k), (x + sg * 9 * k, y + 1 * k), (x + sg * 11 * k, y - 12 * k)])
    pygame.draw.line(s, (255, 235, 70), (x - 6 * k, y + 4 * k), (x - 2 * k, y + 7 * k), max(2, int(2 * k)))
    pygame.draw.line(s, (255, 235, 70), (x + 6 * k, y + 4 * k), (x + 2 * k, y + 7 * k), max(2, int(2 * k)))
    pygame.draw.lines(s, (255, 255, 255), False,
                      [(x - 5 * k, y + 12 * k), (x - 2 * k, y + 10 * k), (x + 1 * k, y + 12 * k), (x + 5 * k, y + 10 * k)], 1)


# ---------------------------------------------------------------- exclusive hero: SERAPHIM
SER_CYAN, SER_GOLD, SER_WHITE, SER_VIOLET = (96, 236, 255), (255, 212, 90), (244, 248, 255), (158, 110, 255)
SER_VOID = (18, 14, 40)


def _seraph_shards(s, x, y, k, t, front):
    """Fractured crystal shards orbiting the hero. front=False draws the ones passing behind the body."""
    for j in range(6):
        ang = t * 0.045 + j * (math.pi / 3)
        depth = math.sin(ang)
        if (depth >= 0) != front:
            continue
        cx = x + (17 + math.cos(ang) * 35) * k
        cy = y + (31 + depth * 9 + math.sin(t * 0.08 + j) * 3) * k
        rot = ang * 2 + j
        size = (2.6 + (j % 3) * 0.7) * k
        pts = []
        for px, py in ((0, -1.3), (0.55, 0), (0, 1.3), (-0.55, 0)):
            lx, ly = px * size, py * size
            pts.append((cx + lx * math.cos(rot) - ly * math.sin(rot), cy + lx * math.sin(rot) + ly * math.cos(rot)))
        pygame.draw.polygon(s, (SER_CYAN, SER_GOLD, SER_VIOLET)[j % 3], pts)
        pygame.draw.polygon(s, SER_WHITE, pts, 1)


def draw_seraph_back(s, x, y, k, t, up):
    """Aura, back shards and the two wings: left = pure feathered light, right = shattered crystal."""
    def P(px, py):
        return (x + px * k, y + py * k)

    pulse = 0.5 + 0.5 * math.sin(t * 0.07)
    gw = max(8, int(108 * k))
    aura = pygame.Surface((gw, gw), pygame.SRCALPHA)
    for i in range(8):
        pygame.draw.circle(aura, (150, 110, 255, 8 + i * 3 + int(pulse * 5)), (gw // 2, gw // 2),
                           max(1, int((52 - i * 6) * k)))
    s.blit(aura, (int(x + (17 - 54) * k), int(y + (30 - 54) * k)))
    _seraph_shards(s, x, y, k, t, False)

    flap = math.sin(t * 0.11) * (0.2 if up else 0.12) - (0.16 if up else 0.0)
    lengths = (30, 38, 43, 38, 29)
    for side in (-1, 1):
        broken = side == 1
        ax, ay = 17 + side * 7, 21
        for i in range(5):
            a = math.radians(-80 + i * 19) - flap * (0.7 + 0.12 * i)
            dx, dy = side * math.cos(a), math.sin(a)
            nx, ny = -dy, dx
            L = lengths[i]
            cut = broken and i in (1, 3)
            Lf = L * (0.6 if cut else 1.0)
            w = 4.2 + i * 0.25
            pts = [P(ax + nx * 1.6, ay + ny * 1.6),
                   P(ax + dx * Lf * 0.55 + nx * w, ay + dy * Lf * 0.55 + ny * w),
                   P(ax + dx * Lf, ay + dy * Lf),
                   P(ax + dx * Lf * 0.55 - nx * w * 0.6, ay + dy * Lf * 0.55 - ny * w * 0.6),
                   P(ax - nx * 1.6, ay - ny * 1.6)]
            if broken:
                col, edge = lerpc((44, 34, 98), SER_VIOLET, i / 8), SER_CYAN
            else:
                col, edge = lerpc(SER_WHITE, SER_CYAN, i / 9), SER_GOLD
            pygame.draw.polygon(s, col, pts)
            pygame.draw.polygon(s, edge, pts, max(1, int(k)))
            if broken:
                pygame.draw.line(s, SER_CYAN, P(ax + dx * 3, ay + dy * 3), P(ax + dx * Lf * 0.5, ay + dy * Lf * 0.5), 1)
                if cut:                                           # the missing tip floats away as a shard
                    cx = ax + dx * L * 0.95 + 5
                    cy = ay + dy * L * 0.95 - 4 + math.sin(t * 0.08 + i) * 3
                    tri = [P(cx, cy - 4), P(cx + 3.2, cy + 3), P(cx - 3.2, cy + 2)]
                    pygame.draw.polygon(s, SER_VIOLET, tri)
                    pygame.draw.polygon(s, SER_CYAN, tri, 1)
        for i, ang in enumerate((16, 34, 52)):                    # short lower feathers
            a = math.radians(ang) + flap * 0.3
            dx, dy = side * math.cos(a), math.sin(a)
            nx, ny = -dy, dx
            Lf = (17, 19, 15)[i]
            pts = [P(ax + nx * 1.5, ay + ny * 1.5),
                   P(ax + dx * Lf * 0.55 + nx * 3, ay + dy * Lf * 0.55 + ny * 3),
                   P(ax + dx * Lf, ay + dy * Lf),
                   P(ax + dx * Lf * 0.55 - nx * 2, ay + dy * Lf * 0.55 - ny * 2),
                   P(ax - nx * 1.5, ay - ny * 1.5)]
            pygame.draw.polygon(s, lerpc(SER_GOLD, SER_VOID, 0.5 if broken else 0.0), pts)
            pygame.draw.polygon(s, OUTLINE, pts, 1)


def draw_seraph_front(s, x, y, k, t, up):
    """Front shards, the fractured halo and twinkles."""
    def P(px, py):
        return (int(x + px * k), int(y + py * k))

    _seraph_shards(s, x, y, k, t, True)
    cx, cy = 17, -18 + math.sin(t * 0.08) * 1.5
    rx, ry = 14, 4.6
    pulse = 0.5 + 0.5 * math.sin(t * 0.12)
    glow = pygame.Surface((max(8, int(44 * k)), max(6, int(26 * k))), pygame.SRCALPHA)
    for i in range(4):
        pygame.draw.ellipse(glow, (255, 214, 90, 16 + int(pulse * 8)),
                            (int(i * 2 * k), int(i * 1.4 * k), max(2, int((44 - i * 4) * k)), max(2, int((26 - i * 2.8) * k))))
    s.blit(glow, P(cx - 22, cy - 13))
    rect = pygame.Rect(P(cx - rx, cy - ry), (max(6, int(rx * 2 * k)), max(4, int(ry * 2 * k))))
    wd = max(2, int(2.4 * k))
    spin = t * 0.05
    for a0, ln in ((0.0, 2.0), (2.5, 1.5), (4.6, 0.9)):           # the ring is broken into three arcs
        pygame.draw.arc(s, SER_GOLD, rect, spin + a0, spin + a0 + ln, wd)
        pygame.draw.arc(s, SER_WHITE, rect.inflate(-2, -1), spin + a0 + 0.1, spin + a0 + ln - 0.2, 1)
    fx, fy = cx + 17 + math.sin(t * 0.06) * 2, cy - 5 + math.cos(t * 0.07) * 2   # loose halo fragment
    frag = [P(fx, fy), P(fx + 5, fy - 2), P(fx + 6, fy + 1), P(fx + 1, fy + 3)]
    pygame.draw.polygon(s, SER_GOLD, frag)
    pygame.draw.polygon(s, OUTLINE, frag, 1)
    for j, (sx, sy) in enumerate(((-26, 4), (62, 12), (-18, 40), (54, 36))):
        r = 1.5 + 3.5 * max(0.0, math.sin(t * 0.09 + j * 1.9))
        if r > 2.2:
            px_, py_ = P(sx, sy)
            rr, q = r * k, r * 0.28 * k
            pygame.draw.polygon(s, SER_WHITE, [(px_, py_ - rr), (px_ + q, py_ - q), (px_ + rr, py_), (px_ + q, py_ + q),
                                               (px_, py_ + rr), (px_ - q, py_ + q), (px_ - rr, py_), (px_ - q, py_ - q)])


# ---------------------------------------------------------------- playable climbers
CHARACTERS = [
    dict(name="CJ", style="cj", blurb="Block party legend",
         skin=(122, 76, 48), top=(244, 244, 238), pants=(50, 84, 152), shoe=(236, 236, 230), hair=(22, 18, 16)),
    dict(name="Girard", style="girard", blurb="Gentleman climber",
         skin=(246, 214, 184), top=(248, 246, 240), pants=(60, 60, 76), shoe=(28, 24, 26), hair=(228, 190, 98)),
    dict(name="Zir Dwayne", style="zir", blurb="Rift knight",
         skin=(176, 128, 98), top=(44, 46, 72), pants=(36, 38, 60), shoe=(20, 20, 30), hair=(200, 210, 230)),
    dict(name="Andre", style="andre", blurb="Court ace",
         skin=(190, 132, 88), top=(244, 126, 28), pants=(190, 132, 88), shoe=(200, 40, 44), hair=(24, 18, 16)),
    dict(name="Sky", style="sky", blurb="Cloud chaser",
         skin=(240, 200, 160), top=(240, 246, 255), pants=(68, 128, 208), shoe=(250, 250, 250), hair=(110, 192, 255)),
    dict(name="Seraphim", style="seraph", blurb="Fractured angel", exclusive=True, card_k=1.1,
         skin=(228, 224, 240), top=(30, 28, 56), pants=(24, 22, 46), shoe=(255, 208, 80), hair=(236, 244, 255)),
]
EXCLUSIVE_IDX = next(i for i, c in enumerate(CHARACTERS) if c.get("exclusive"))     # unlocked on login day 30
EXCLUSIVE_PRICE = 1000       # ...or bought in Shop > Hero with this many DIAMONDS (diamonds only, coins don't count)


def draw_char(s, ch, x, y, k=1.0, face=1, up=False, t=0):
    """Draw a climber. (x, y) is the top-left of the 34x56 sprite box, k scales it."""
    style, skin, top, pants, shoe, hair = ch["style"], ch["skin"], ch["top"], ch["pants"], ch["shoe"], ch["hair"]
    e = 1 if face >= 0 else -1
    lift = -6 if up else 0
    sp = 2 if up else 0
    ow = max(1, int(2 * k))
    gold, orange, white = (255, 208, 60), (244, 126, 28), (250, 250, 246)

    def P(px, py):
        return (int(x + px * k), int(y + py * k))

    def R(rx, ry, rw, rh):
        return (int(x + rx * k), int(y + ry * k), max(1, int(rw * k)), max(1, int(rh * k)))

    def box(rx, ry, rw, rh, col, bevel=True, edge=True):
        r = R(rx, ry, rw, rh)
        pygame.draw.rect(s, col, r)
        if bevel and rw >= 10:
            tw = max(1, int(2 * k))
            bw = max(1, int(3 * k))
            pygame.draw.rect(s, lerpc(col, (255, 255, 255), 0.26), (r[0] + ow, r[1] + ow, r[2] - 2 * ow, tw))
            pygame.draw.rect(s, lerpc(col, (0, 0, 0), 0.2),
                             (r[0] + r[2] - ow - bw, r[1] + ow + tw, bw, max(1, r[3] - 2 * ow - tw)))
        if edge:
            pygame.draw.rect(s, OUTLINE, r, ow)

    def poly(pts, col, edge=True):
        q = [P(a, b) for a, b in pts]
        pygame.draw.polygon(s, col, q)
        if edge:
            pygame.draw.polygon(s, OUTLINE, q, max(1, int(1.5 * k)))

    def circ(cx, cy, r, col, edge=True):
        pygame.draw.circle(s, col, P(cx, cy), max(1, int(r * k)))
        if edge:
            pygame.draw.circle(s, OUTLINE, P(cx, cy), max(1, int(r * k)), max(1, int(k)))

    def seg(a, b, col, w=2):
        pygame.draw.line(s, col, P(*a), P(*b), max(1, int(w * k)))

    def face_on(smile=True):
        pygame.draw.rect(s, OUTLINE, R(12 + e, 5, 2, 3))
        pygame.draw.rect(s, OUTLINE, R(19 + e, 5, 2, 3))
        if smile:
            pygame.draw.lines(s, OUTLINE, False, [P(12 + e, 10), P(14 + e, 12), P(19 + e, 12), P(21 + e, 10)], 1)

    long_sleeve = style in ("girard", "zir", "sky", "seraph")
    if style == "seraph":
        draw_seraph_back(s, x, y, k, t, up)
    box(6 - sp, 38, 11, 18, pants)
    box(17 + sp, 38, 11, 18, pants)
    box(6 - sp, 52, 11, 4, shoe, False)
    box(17 + sp, 52, 11, 4, shoe, False)
    box(6, 16, 22, 22, top)
    arm = top if long_sleeve else skin
    box(-1, 16 + lift, 7, 20, arm)
    box(28, 16 + lift, 7, 20, arm)
    if long_sleeve and style != "zir":
        box(-1, 33 + lift, 7, 3, skin, False)
        box(28, 33 + lift, 7, 3, skin, False)
    box(9, 0, 16, 16, (52, 54, 84) if style == "zir" else skin)
    if style != "zir":
        face_on(style not in ("cj", "girard", "seraph"))

    if style == "cj":
        red = (214, 48, 52)
        box(6, 35, 22, 3, (36, 36, 46), False, False)                       # belt
        box(6 - sp, 48, 11, 3, (36, 62, 118), False, False)                  # baggy cuffs
        box(17 + sp, 48, 11, 3, (36, 62, 118), False, False)
        poly([(12, 16), (22, 16), (17, 24)], skin)                           # tank top neckline
        seg((12, 16), (17, 26), gold, 2)                                     # chain
        seg((22, 16), (17, 26), gold, 2)
        circ(17, 27, 2.4, gold)
        box(-1, 31 + lift, 7, 4, (30, 30, 36), False, False)                 # wristbands
        box(28, 31 + lift, 7, 4, (30, 30, 36), False, False)
        seg((15 + e, 11), (20 + e, 10), OUTLINE, 1)                          # smirk
        box(13, 12, 8, 3, hair, False, False)                                # goatee
        box(8, -3, 18, 7, red)                                               # backwards cap
        seg((17, -3), (17, 3), (160, 30, 36), 1)
        box(3 if e > 0 else 25, 1, 6, 3, (168, 30, 38), False)
        circ(17, 0, 1.3, white, False)
    elif style == "girard":
        burg = (128, 28, 52)
        box(6, 16, 22, 22, burg)                                             # waistcoat
        poly([(12, 16), (22, 16), (17, 27)], white)                          # shirt front
        circ(17, 31, 1.3, gold, False)
        circ(17, 35, 1.3, gold, False)
        poly([(17, 18), (12, 15), (12, 21)], (20, 20, 30))                   # bow tie
        poly([(17, 18), (22, 15), (22, 21)], (20, 20, 30))
        circ(17, 18, 1.6, (60, 60, 80), False)
        box(8, -3, 18, 6, hair)                                              # slicked-back hair
        poly([(9, -3), (13, -9), (21, -8), (25, -3)], hair)
        seg((12, -5), (20, -6), lerpc(hair, (255, 255, 255), 0.5), 1)
        box(9, 3, 2, 6, hair, False, False)
        box(23, 3, 2, 6, hair, False, False)
        box(13, 10, 8, 2, (168, 124, 56), False, False)                      # moustache
        seg((15 + e, 13), (19 + e, 13), OUTLINE, 1)
        pygame.draw.circle(s, gold, P(20 + e, 6), max(2, int(3.8 * k)), max(1, int(1.5 * k)))   # monocle
        seg((20 + e, 10), (17 + e * 8, 25), gold, 1)
    elif style == "zir":
        purple, cy = (112, 60, 190), (90, 235, 255)
        pulse = 0.5 + 0.5 * math.sin(t * 0.1)
        poly([(9, 17), (25, 17), (23, 30), (17, 35), (11, 30)], (76, 80, 122))   # chest plate
        circ(17, 25, 6.2, (60, 150, 190), False)
        circ(17, 25, 4, lerpc((60, 190, 230), cy, pulse))
        box(6, 35, 22, 3, purple, False, False)
        circ(17, 36.5, 1.8, cy, False)
        box(7 - sp, 43, 9, 5, purple, False)                                 # knee plates
        box(18 + sp, 43, 9, 5, purple, False)
        box(-4, 13 + lift, 11, 9, purple)                                    # shoulder pads
        box(27, 13 + lift, 11, 9, purple)
        box(-1, 30 + lift, 7, 6, purple, False)                              # gauntlets
        box(28, 30 + lift, 7, 6, purple, False)
        poly([(13, 0), (14, -9), (18, -15), (21, -9), (21, 0)], purple)      # helmet fin
        box(10, 5, 14, 5, lerpc((60, 190, 230), (150, 250, 255), pulse), False)   # visor
        seg((11, 7), (23, 7), (235, 255, 255), 1)
        box(11, 12, 12, 4, (30, 32, 52), False, False)
        seg((13, 14), (21, 14), (110, 112, 150), 1)
    elif style == "andre":
        for lx in (6 - sp, 17 + sp):                                         # shorts and socks
            box(lx, 38, 11, 10, white)
            box(lx, 47, 11, 5, white, False, False)
            seg((lx, 49), (lx + 11, 49), orange, 1)
        box(6 - sp, 38, 2, 10, orange, False, False)
        box(26 + sp, 38, 2, 10, orange, False, False)
        poly([(12, 16), (22, 16), (17, 23)], white)                          # jersey collar
        seg((12, 22), (21, 22), white, 3)                                    # number 7
        seg((21, 22), (16, 33), white, 3)
        box(6, 18, 2, 20, white, False, False)
        box(26, 18, 2, 20, white, False, False)
        box(28, 31 + lift, 7, 4, white, False, False)                        # wristband
        box(9, -1, 16, 4, hair, False, False)                                # curls
        for cx in (11, 15, 19, 23):
            circ(cx, 0, 4.2, hair, False)
        box(9, 3, 2, 5, hair, False, False)
        box(23, 3, 2, 5, hair, False, False)
        box(5 if e > 0 else 25, 1, 4, 6, orange, False)                      # headband tail
        box(9, 1, 16, 3, orange, False, False)
        seg((9, 2), (25, 2), white, 1)
    elif style == "sky":
        hood = (214, 226, 244)
        poly([(8, 4), (8, -6), (12, -2), (14, -11), (18, -4), (22, -10), (23, -3), (27, -6), (26, 4)], hair)
        box(9, 0, 16, 4, hair, False, False)
        seg((14, -11), (16, -5), lerpc(hair, (255, 255, 255), 0.55), 1)
        box(8, -2, 18, 3, (54, 56, 78), False, False)                        # goggles pushed up
        circ(14, 0, 3.4, (255, 190, 60))
        circ(21, 0, 3.4, (255, 190, 60))
        circ(13, -1, 1.1, white, False)
        circ(20, -1, 1.1, white, False)
        poly([(8, 15), (26, 15), (24, 20), (10, 20)], hood)                  # hood
        box(10, 29, 14, 7, hood)
        seg((15, 20), (15, 26), (120, 160, 210), 1)
        seg((19, 20), (19, 25), (120, 160, 210), 1)
        circ(14, 24, 2.8, (150, 200, 250), False)                            # cloud emblem
        circ(18, 23, 3.4, (150, 200, 250), False)
        circ(21.5, 25, 2.6, (150, 200, 250), False)
        box(-1, 30 + lift, 7, 3, (150, 200, 250), False, False)
        box(28, 30 + lift, 7, 3, (150, 200, 250), False, False)
        seg((6 - sp, 55), (17 - sp, 55), (255, 214, 70), 2)
        seg((17 + sp, 55), (28 + sp, 55), (255, 214, 70), 2)
    elif style == "seraph":
        cyan, gold, violet = (96, 236, 255), (255, 212, 90), (158, 110, 255)
        pulse = 0.5 + 0.5 * math.sin(t * 0.1)
        glow = lerpc((50, 160, 210), cyan, pulse)
        dark = (40, 32, 92)
        poly([(8, 17), (26, 17), (25, 31), (17, 38), (9, 31)], (40, 36, 78))                     # armoured chest
        poly([(17, 17), (26, 17), (25, 31), (17, 38), (19, 30), (15.5, 24)], (22, 18, 50), False)   # shattered half
        seg((17, 17), (15.5, 24), glow, 2)                                                       # glowing fracture
        seg((15.5, 24), (19, 30), glow, 2)
        seg((19, 30), (17, 38), glow, 2)
        seg((21, 22), (24, 27), violet, 1)
        circ(17, 27, 2.3, glow, False)
        box(7, 35, 20, 3, gold, False, False)                                                    # belt + gem
        circ(17, 36.5, 1.9, glow, False)
        box(7 - sp, 43, 9, 5, gold, False)                                                       # knee guards
        box(18 + sp, 43, 9, 5, dark, False)
        seg((20 + sp, 43), (24 + sp, 48), glow, 1)
        poly([(-4, 15), (8, 13), (9, 22), (0, 23)], (238, 242, 252))                             # winged pauldron
        poly([(-2, 14), (2, 5), (7, 13)], gold)
        seg((-1, 18), (8, 17), gold, 1)
        poly([(26, 13), (38, 16), (35, 23), (27, 22)], dark)                                     # cracked pauldron
        seg((30, 14), (33, 22), cyan, 1)
        poly([(38, 8), (42, 11), (38, 14)], violet)                                              # drifting piece
        box(-1, 27 + lift, 7, 6, gold, False)                                                    # gauntlets
        box(28, 27 + lift, 7, 6, dark, False)
        seg((29, 28 + lift), (34, 32 + lift), glow, 1)
        poly([(8, 5), (8, -3), (11, -9), (14, -4), (17, -12), (20, -4), (24, -9), (26, -3), (26, 5)], hair)   # silver spikes
        box(9, 0, 16, 4, hair, False, False)
        box(9, 3, 2, 6, hair, False, False)
        poly([(24, 2), (27, 5), (26, 15), (23, 9)], hair)
        seg((14, -4), (17, -11), cyan, 1)
        pygame.draw.rect(s, cyan, R(12 + e, 5, 3, 3))                                            # glowing mismatched eyes
        pygame.draw.rect(s, gold, R(19 + e, 5, 3, 3))
        seg((21, 1), (19, 6), glow, 1)                                                           # cracked face
        seg((19, 6), (21, 12), glow, 1)
        poly([(20, 12), (25, 11), (25, 16), (22, 16)], (20, 16, 44), False)
        seg((15 + e, 12), (19 + e, 12), OUTLINE, 1)
    if style == "seraph":
        draw_seraph_front(s, x, y, k, t, up)


def draw_trail(dst, pts, spec, t, ox=0, oy=0, k=1.0):
    """Paint a short fading tail onto an SRCALPHA surface. pts = [[x, y, seed, age], ...] oldest first."""
    n = len(pts)
    if n < 2:
        return
    kind, c1, c2 = spec["kind"], spec["c1"], spec["c2"]
    P = [(q[0] + ox, q[1] + oy, q[2], q[3], 1.0 - q[3] / TRAIL_AGE) for q in pts]   # x, y, seed, age, fade

    def A(f, mul=1.0):
        return int(clamp(TRAIL_ALPHA * (max(f, 0.0) ** 1.15) * mul, 0, 255))

    def rot(cx, cy, local, ang):
        ca, sa = math.cos(ang), math.sin(ang)
        return [(cx + px * ca - py * sa, cy + px * sa + py * ca) for px, py in local]

    if kind in ("ribbon", "rainbow", "neon"):
        for i in range(1, n):
            ax, ay, _, _, fa = P[i - 1]
            bx, by, _, _, fb = P[i]
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            if kind == "rainbow":
                col = tuple(int(v * 255) for v in colorsys.hsv_to_rgb(((i * 32 + t * 6) % 360) / 360.0, 0.72, 1.0))
            else:
                col = lerpc(c2, c1, fb)
            mul = 2.1 if kind == "neon" else 1.0
            wa, wb = (3.4 if kind == "neon" else 6.5) * fa * k * mul, (3.4 if kind == "neon" else 6.5) * fb * k * mul
            a = A(fb, 0.35 if kind == "neon" else 1.0)
            quad = [(ax + nx * wa, ay + ny * wa), (bx + nx * wb, by + ny * wb),
                    (bx - nx * wb, by - ny * wb), (ax - nx * wa, ay - ny * wa)]
            pygame.draw.polygon(dst, (*col, a), quad)
            pygame.draw.circle(dst, (*col, a), (int(bx), int(by)), max(1, int(wb)))
            if kind == "neon":
                pygame.draw.line(dst, (255, 255, 255, A(fb)), (int(ax), int(ay)), (int(bx), int(by)), max(1, int(2 * k)))
        return
    if kind == "electric":
        rng = random.Random(int(t // 2))
        path = []
        for x, y, _, _, f in P:
            path.append((int(x + (rng.random() - 0.5) * 9 * f * k), int(y + (rng.random() - 0.5) * 6 * f * k)))
        for i in range(1, n):
            f = P[i][4]
            pygame.draw.line(dst, (*c2, A(f, 0.45)), path[i - 1], path[i], max(2, int(5 * k * f) + 1))
            pygame.draw.line(dst, (*c1, A(f)), path[i - 1], path[i], max(1, int(2 * k)))
        for i in (n // 3, max(0, n - 2)):
            sx, sy = path[i]
            pygame.draw.circle(dst, (255, 255, 255, A(P[i][4])), (sx, sy), max(1, int(1.6 * k)))
        return

    for i, (x, y, sd, age, f) in enumerate(P):
        a = A(f)
        if a <= 0:
            continue
        if kind == "dust":
            jx, jy = (sd - 0.5) * 12 * k, ((sd * 7.31) % 1.0 - 0.5) * 10 * k
            col = c1 if i % 2 else c2
            r = max(1, int((1 + 2.4 * f) * k))
            cx, cy = int(x + jx), int(y + jy)
            pygame.draw.circle(dst, (*col, a), (cx, cy), r)
            if sd > 0.65:
                pygame.draw.line(dst, (*c2, a), (cx - r - 2, cy), (cx + r + 2, cy), 1)
                pygame.draw.line(dst, (*c2, a), (cx, cy - r - 2), (cx, cy + r + 2), 1)
        elif kind == "flame":
            cx = x + math.sin(sd * 20 + age * 0.6) * 3 * k
            cy = y - age * 0.9 * k
            r = max(1, int((2.0 + 5.0 * f) * k))
            col = lerpc(c1, c2, age / TRAIL_AGE)
            pygame.draw.circle(dst, (*col, a), (int(cx), int(cy)), r)
            pygame.draw.circle(dst, (*lerpc(col, (255, 255, 230), 0.55), a), (int(cx), int(cy)), max(1, r // 2))
        elif kind == "frost":
            cx, cy = x + (sd - 0.5) * 14 * (1 - f), y + age * 0.3
            sz = (2.6 + 3.4 * f) * k
            pts4 = rot(cx, cy, ((0, -sz * 1.5), (sz * 0.7, 0), (0, sz * 1.5), (-sz * 0.7, 0)), sd * math.pi)
            pygame.draw.polygon(dst, (*c1, a), pts4)
            pygame.draw.polygon(dst, (*c2, a), pts4, 1)
        elif kind == "leaf":
            cx, cy = x + math.sin(age * 0.5 + sd * 6) * 4 * k, y + age * 0.5 * k
            ang = sd * 6.28 + age * 0.35
            pts4 = rot(cx, cy, ((-4.5 * k, 0), (0, -2.3 * k), (4.5 * k, 0), (0, 2.3 * k)), ang)
            pygame.draw.polygon(dst, (*(c1 if sd > 0.5 else c2), a), pts4)
            pygame.draw.line(dst, (*c2, a), pts4[0], pts4[2], 1)
        elif kind == "star":
            cx, cy = x + (sd - 0.5) * 8 * k, y
            R_ = (2.5 + 4.5 * f) * k
            ang0 = age * 0.25 + sd * 3
            star = [(cx + math.cos(ang0 + j * math.pi / 4) * (R_ if j % 2 == 0 else R_ * 0.42),
                     cy + math.sin(ang0 + j * math.pi / 4) * (R_ if j % 2 == 0 else R_ * 0.42)) for j in range(8)]
            pygame.draw.polygon(dst, (*(c1 if i % 2 else c2), a), star)
        elif kind == "smoke":
            cx, cy = x + (sd - 0.5) * 10 * (1 - f), y - age * 0.4
            r = max(2, int((3 + (1 - f) * 6) * k))
            pygame.draw.circle(dst, (*lerpc(c2, c1, f), int(a * 0.8)), (int(cx), int(cy)), r)
        elif kind == "pixel":
            sz = max(2, int((3 + 2 * f) * k))
            cx = int((x + (sd - 0.5) * 10 * k) // 3) * 3
            cy = int((y + ((sd * 5.7) % 1.0 - 0.5) * 8 * k) // 3) * 3
            col = (c1, c2, (255, 255, 255))[i % 3]
            pygame.draw.rect(dst, (*col, a), (cx, cy, sz, sz))
        elif kind == "petal":
            cx, cy = x + math.sin(age * 0.45 + sd * 6) * 4 * k, y + age * 0.5 * k
            ang = sd * 6.28 + age * 0.3
            ell = [(math.cos(j * math.pi / 4) * 4.2 * k, math.sin(j * math.pi / 4) * 2.4 * k) for j in range(8)]
            pygame.draw.polygon(dst, (*(c1 if sd > 0.4 else c2), a), rot(cx, cy, ell, ang))




# ---------------------------------------------------------------- game objects
class Platform:
    W, H = 66, 14

    def __init__(self, x, y, kind="normal", spring=False, w=66):
        self.x, self.y = x, y
        self.W = w
        self.kind = kind          # normal / moving / breakable
        self.spring = spring
        self.dir = random.choice((-1, 1))
        self.speed = random.uniform(1.2, 2.4)
        self.broken = False
        self.crack = 0            # frames left until a cracking slab falls
        self.fall = 0.0

    def update(self):
        if self.kind == "moving":
            self.x += self.dir * self.speed
            if self.x < 0 or self.x > W - self.W:
                self.dir *= -1
        if self.crack > 0:
            self.crack -= 1
            if self.crack == 0:
                self.broken = True
        if self.broken:
            self.fall += 0.5
            self.y += self.fall


class Coin:
    def __init__(self, x, y, value=1, pl=None):
        self.x, self.y, self.value, self.pl = x, y, value, pl
        self.ox = x - pl.x if pl else 0
        self.oy = y - pl.y if pl else 0
        self.taken = False

    def sync(self):
        if self.pl:
            self.x, self.y = self.pl.x + self.ox, self.pl.y + self.oy


class Player:
    W, H = 34, 56

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.vx = 0.0
        self.vy = 0.0
        self.face = 1

    @property
    def feet(self):
        return self.y + self.H


class Button:
    def __init__(self, label, rect, action, font=None):
        self.label = label
        self.rect = pygame.Rect(rect)
        self.action = action
        self.font = font


class Game:
    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 2, 1024 if ANDROID else 512)          # low latency for sound effects
        pygame.init()
        pygame.display.set_caption(GAME_NAME)
        if ANDROID:
            self.screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.f_title = self.title_font(60)
        self.f_big = self.font(44, heavy=True)
        self.f_mid = self.font(28)
        self.f_btn = self.font(22)
        self.f_small = self.font(17)
        self.f_tiny = self.font(13)
        self._title_cache = {}
        self.best = load_best()
        self.settings = load_settings()
        self.char_idx = self.settings["character"]
        prof = load_profile()
        self.coins, self.inv = prof["coins"], prof["inv"]
        self.diamonds, self.pets_owned = prof["diamonds"], set(prof["pets"])
        self.trails_owned, self.trail_eq = set(prof["trails"]), prof["trail"]
        self.chars_owned = set(prof["chars"])
        self.login = prof["login"]
        self.shop_tab = "items"
        self.code_text = ""
        self.code_msg = ("", (255, 255, 255))
        self.trail_pts = []
        self.trail_surf = pygame.Surface((W, H), pygame.SRCALPHA)
        self.burst = []
        if CHARACTERS[self.char_idx].get("exclusive") and self.char_idx not in self.chars_owned:
            self.char_idx = self.settings["character"] = 0          # exclusive hero is still locked
        self.parts = [(random.uniform(0, W), random.uniform(0, H + 40), random.random(),
                       random.uniform(0, 6.28)) for _ in range(70)]
        self.floats = [(random.uniform(0, W), random.uniform(0, H + 260), random.uniform(0.7, 1.3),
                        random.uniform(0.2, 0.4), random.choice((-1, 1)) * random.uniform(0.15, 0.5))
                       for _ in range(7)]
        self.meteors = []
        self.overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        self.veil = pygame.Surface((W, H), pygame.SRCALPHA)
        self.black = pygame.Surface((W, H))                 # full-screen black for the fade-in / fade-out dips
        self.black.fill((0, 0, 0))
        self.tick = 0
        self.notice = ""
        self.notice_t = 0
        # ---- audio
        self.current_music = None
        self.music_vol = 0.5
        self.cur_vol = 0.5          # volume the music is at right now (moves during crossfades)
        self.mx = None              # running crossfade, driven by update_music()
        self.death_snd = None
        try:
            self.death_snd = pygame.mixer.Sound(DEATH_SOUND)
            self.death_snd.set_volume(0.8)
        except Exception:
            pass
        self.sfx = {name: make_tone(*args) for name, args in SFX_DEFS.items()}
        self.state = "menu"
        self.guide_back = "settings"   # where the How to Play screen returns to
        self.pause_t0 = 0
        self.reset()
        self.play_music(LOBBY_MUSIC)
        if self.can_claim_login():
            self.say("Daily reward ready - tap the gift!" + ("  FREE trail in Shop!" if 0 not in self.trails_owned else ""), 260)
        elif 0 not in self.trails_owned:
            self.say("A FREE trail is waiting in Shop > Trails!", 260)

    def font(self, size, heavy=False):
        if os.path.exists(FONT_FILE):
            try:
                return pygame.font.Font(FONT_FILE, size)
            except Exception:
                pass
        names = ("impact,haettenschweiler,arialblack,bahnschrift,arial" if heavy
                 else "bahnschrift,trebuchetms,segoeui,verdana,arial")
        if ANDROID:                                  # no system fonts on Android: use pygame's built-in bold font
            return pygame.font.Font(None, int(size * 1.2))
        try:
            return pygame.font.SysFont(names, size, bold=True)
        except Exception:
            return pygame.font.Font(None, int(size * 1.2))

    def title_font(self, size):
        """Wide, ultra-bold face for the game name (letters stay open and readable under the outline)."""
        for path in (TITLE_FONT_FILE, FONT_FILE):
            if os.path.exists(path):
                try:
                    return pygame.font.Font(path, size)
                except Exception:
                    pass
        if ANDROID:
            return pygame.font.Font(None, int(size * 1.3))
        for name, bold in (("arialblack", False), ("segoeuiblack", False), ("impact", False),
                           ("franklingothicheavy", False), ("bahnschrift", True), ("dejavusans", True),
                           ("verdana", True), ("arial", True)):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                try:
                    return pygame.font.Font(path, size)
                except Exception:
                    pass
        return pygame.font.SysFont("arial", size, bold=True)

    # ------------------------------------------------------------ audio
    def set_music_v(self, v):
        self.cur_vol = v
        try:
            pygame.mixer.music.set_volume(v if self.settings["music"] else 0.0)
        except Exception:
            pass

    def play_music(self, path, volume=0.5, start=0.0):
        self.music_vol = volume
        self.mx = None                        # a plain play cancels any running crossfade
        if self.current_music == path:        # already playing, don't restart
            self.set_music_v(volume)
            return
        self.current_music = path
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(volume if self.settings["music"] else 0.0)
            self.cur_vol = volume
            if start > 0:
                try:
                    pygame.mixer.music.play(-1, start=start, fade_ms=500)
                except Exception:
                    pygame.mixer.music.play(-1, fade_ms=500)
            else:
                pygame.mixer.music.play(-1, fade_ms=500)   # -1 = loop forever
        except Exception:
            pass                               # missing file: stay silent

    def stop_music(self, fade_ms=300):
        self.current_music = None
        self.mx = None
        try:
            pygame.mixer.music.fadeout(fade_ms)
        except Exception:
            pass

    def music_cross(self, path, volume, out_ms, in_ms, play_at, intro=None):
        """Non-blocking crossfade: the current song fades OUT over out_ms, then `path` starts at play_at
        (an absolute pygame.time.get_ticks() time) and fades IN over in_ms. update_music() runs it each frame."""
        self.mx = {"path": path, "vol": volume, "out_ms": max(1, out_ms), "in_ms": max(1, in_ms),
                   "t_out": pygame.time.get_ticks(), "play_at": play_at, "v0": self.cur_vol,
                   "phase": "out", "intro": intro}

    def update_music(self):
        m = self.mx
        if not m:
            return
        now = pygame.time.get_ticks()
        if m["phase"] == "out":
            self.set_music_v(m["v0"] * max(0.0, 1.0 - (now - m["t_out"]) / m["out_ms"]))
            if now < m["play_at"]:
                return
            try:                                      # the screen is black here, so a tiny load hitch is invisible
                pygame.mixer.music.load(m["path"])
                pygame.mixer.music.set_volume(0.0)
                pygame.mixer.music.play(-1)
            except Exception:
                self.mx = None
                self.current_music = None
                return
            t = pygame.time.get_ticks()               # the new song really starts now
            self.current_music = m["path"]
            m["phase"], m["t_play"] = "in", t
            it = m["intro"]
            if it:                                    # lock the Ice King's arrival to THIS moment + the drop time
                it["started"], it["drop_at"] = True, t + BOSS_DROP_MS + BOSS_SYNC_MS
            return
        k = (now - m["t_play"]) / m["in_ms"]
        self.set_music_v(m["vol"] * min(1.0, k))
        if k >= 1.0:
            self.music_vol = m["vol"]
            self.mx = None

    def play_sfx(self, name):
        snd = self.sfx.get(name)
        if snd and self.settings["sfx"]:
            try:
                snd.play()
            except Exception:
                pass

    def toggle_music(self):
        self.settings["music"] = not self.settings["music"]
        save_settings(self.settings)
        try:
            pygame.mixer.music.set_volume(self.cur_vol if self.settings["music"] else 0.0)
        except Exception:
            pass

    def toggle_sfx(self):
        self.settings["sfx"] = not self.settings["sfx"]
        save_settings(self.settings)
        self.play_sfx("click")

    def toggle_pets(self):
        self.settings["pets"] = not self.settings["pets"]
        save_settings(self.settings)
        self.play_sfx("click")

    # ------------------------------------------------------------ setup
    def reset(self):
        self.fly = False               # must exist before fill_platforms() runs below
        self.fingers = {}              # touch points {finger_id: (x, y)}
        self.tdy = 0
        self.fly_exit_at = None
        self.dash_t = self.dash_cd = 0   # dash burst frames left / cooldown frames left
        self.dash_vec = (1.0, 0.0)
        self.dash_ghosts = []            # after-images [x, y, life]
        self.bfx = []                    # Ice King particles [x, y, vx, vy, life, maxlife, size, colour, gravity]
        self.rings = []                  # expanding shockwave rings [x, y, r, dr, life, maxlife, colour, width]
        self.scroll = 0.0
        self.score = 0.0
        self.last_idx = 0
        self.banner = 150
        self.banner_text = BIOMES[0][0]
        self.meteors = []
        self.ground_y = H - 70
        self.plats = []
        self.pickups = []
        self.top_y = self.ground_y
        self.prev_pl = None       # last platform placed (used to lay coin arcs between platforms)
        self.pat_cd = 2           # platforms to skip before the next coin arc
        self.fill_platforms()
        self.player = Player(W / 2 - Player.W / 2, self.ground_y - Player.H)
        self.pet = [self.player.x - 30, self.player.y + 20]
        self.run_coins = 0
        self.run_diamonds = 0
        self.rocket = self.boots = self.magnet = self.i_frames = 0
        self.shield = self.double = 0
        self.ad_timer = 0
        self.chase = None
        self.totem_t = 0
        self.totem_parts = []
        self.death_reason = "fell"
        self.ufo = None
        self.ufo_timer = 0
        self.boss = None
        self.boss_dead = False
        self.boss_alt0 = BOSS_START    # altitude where the fight really begins (set when he arrives)
        self.intro = None              # the 10 s calm before the Ice King (None when not running)
        self.dip = None                # black-screen fade in/out
        self.fly = False               # flight mode (no slabs, free movement) - boss intro + fight
        self.fly_exit_at = None        # tick time when flight mode ends after the boss is beaten
        self.flash = self.shake = 0
        self.shots = []
        self.trail_pts = []

    def start(self):
        self.reset()
        self.player.vy = -14
        self.state = "play"
        self.play_music(GAME_MUSIC)

    def altitude(self):
        return self.scroll / 10.0

    def diff(self):
        return DIFFICULTY[self.settings["difficulty"]]

    def fill_platforms(self):
        if self.fly:
            return
        alt = self.altitude()
        D = self.diff()
        base, cap = D["gap"]
        pw = D["width"]
        while self.top_y > -80:
            max_gap = int(min(cap, base + alt * 0.06))
            gap = random.randint(55, max(56, max_gap))
            self.top_y -= gap
            x = random.randint(4, W - pw - 4)
            move_p = min(0.4, (0.04 + alt * 0.0003) * D["move"])
            kind = "moving" if random.random() < move_p else "normal"
            spring = kind == "normal" and random.random() < D["spring"]
            pl = Platform(x, self.top_y, kind, spring, pw)
            self.plats.append(pl)
            self.lay_coins(pl, gap)
            # cracking slab - it holds for a second after you land, then falls
            if random.random() < min(0.3, (0.1 + alt * 0.0002) * D["crumble"]):
                by = self.top_y + random.randint(18, max(19, gap - 18))
                self.plats.append(Platform(random.randint(4, W - pw - 4), by, "breakable", False, pw))

    def lay_coins(self, pl, gap):
        """Simple, readable coin layouts - only three kinds:
        1) a straight column above a spring (a reward for the big launch),
        2) a smooth arc of coins bridging the previous platform to this one (every few platforms),
        3) now and then a single coin sitting on a platform (orange 5-coin once in a while)."""
        prev, self.prev_pl = self.prev_pl, pl
        cx = pl.x + pl.W / 2
        if self.pat_cd > 0:
            self.pat_cd -= 1
        if pl.spring:
            for j in range(6):
                self.pickups.append(Coin(cx, pl.y - 64 - j * 38, 1))
            self.pat_cd = max(self.pat_cd, 2)
            return
        if (prev and self.pat_cd == 0 and pl.kind == "normal" and prev.kind == "normal" and gap >= 70):
            n = 3 if gap < 100 else 4
            px = prev.x + prev.W / 2
            for i in range(1, n + 1):
                f = i / (n + 1)
                self.pickups.append(Coin(px + (cx - px) * f,
                                         prev.y - gap * f - 34 * math.sin(math.pi * f) - 18, 1))
            self.pat_cd = random.randint(2, 4)
            return
        if random.random() < 0.28:
            big = random.random() < 0.08
            self.pickups.append(Coin(cx, pl.y - (46 if big else 34), 5 if big else 1, pl))

    # ------------------------------------------------------------ shop / items
    def use_item(self, key):
        if self.state != "play" or self.inv.get(key, 0) <= 0:
            return
        if self.fly and key in ("rocket", "boots", "mega"):
            self.say("Not needed in flight mode!", 90)
            return
        if key == "rocket" and self.rocket <= 0:
            self.rocket = 50
        elif key == "boots" and self.boots <= 0:
            self.boots = 8
        elif key == "magnet" and self.magnet <= 0:
            self.magnet = 1200
        elif key == "shield" and self.shield <= 0:
            self.shield = 600
        elif key == "double" and self.double <= 0:
            self.double = 1800
        elif key == "mega" and self.rocket <= 0:
            if self.boss and not self.boss["dying"]:
                self.say("Mega Rocket can't be used during the boss fight!", 120)
                return
            self.rocket = 150
        else:
            return
        self.inv[key] -= 1
        self.save()
        self.play_sfx("boost")

    def buy(self, key):
        item = next(i for i in ITEMS if i[0] == key)
        if self.inv[key] >= MAX_STOCK:
            self.say(f"You already own the max ({MAX_STOCK})")
            self.play_sfx("deny")
        elif not self.can_afford(item[2]):
            self.say("Not enough coins - go collect more!")
            self.play_sfx("deny")
        else:
            used = self.pay(item[2])
            self.inv[key] += 1
            self.save()
            self.say(f"Bought {item[1]}!" + (f"  (used {used} diamond{'s' if used > 1 else ''})" if used else ""))
            self.play_sfx("buy")

    def save(self):
        save_profile(self.coins, self.inv, self.diamonds, sorted(self.pets_owned),
                     {"trails": sorted(self.trails_owned), "trail": self.trail_eq,
                      "chars": sorted(self.chars_owned), "login": self.login})

    def can_afford(self, price):
        return self.coins + self.diamonds * DIAMOND_VALUE >= price

    def pay(self, price):
        """Spend coins; if short, cash in diamonds (1 diamond = 200 coins). Returns diamonds used."""
        used = 0
        while self.coins < price and self.diamonds > 0:
            self.diamonds -= 1
            self.coins += DIAMOND_VALUE
            used += 1
        self.coins -= price
        return used

    def buy_pet(self, i):
        name = PETS[i][0]
        if i in self.pets_owned:
            self.say(f"You already own {name}!")
            self.play_sfx("click")
        elif not self.can_afford(PET_PRICES[i]):
            self.say("Not enough coins - pets are pricey!")
            self.play_sfx("deny")
        else:
            used = self.pay(PET_PRICES[i])
            self.pets_owned.add(i)
            self.save()
            self.say(f"{name} is yours!" + (f"  (used {used} diamond{'s' if used > 1 else ''})" if used else ""))
            self.play_sfx("buy")

    def say(self, msg, frames=150):
        self.notice, self.notice_t = msg, frames

    # ------------------------------------------------------------ dying / reviving
    def die(self, reason="fell"):
        self.death_reason = reason
        if self.inv["totem"] > 0:                  # the Death Totem pops and saves you
            self.inv["totem"] -= 1
            self.save()
            self.state = "totem"
            self.totem_t = 0
            self.totem_parts = []
            self.stop_music(200)
            self.play_sfx("totem")
            return
        self.game_over()

    def game_over(self):
        self.state = "over"
        self.stop_music()
        if self.death_snd and self.settings["sfx"]:
            self.death_snd.play()
        if int(self.score) > self.best:
            self.best = int(self.score)
            save_best(self.best)
        self.save()

    def revive_at(self):
        p = self.player
        y = H * 0.62
        if self.fly:                                   # flight mode: just hover back in, no slab
            p.x, p.y, p.vx, p.vy = W / 2 - p.W / 2, H * 0.72, 0.0, 0.0
            self.dash_t = self.dash_cd = 0
        else:
            self.plats.append(Platform(W / 2 - 40, y, "normal", False, 80))
            p.x, p.y, p.vx, p.vy = W / 2 - p.W / 2, y - p.H, 0.0, -14
        self.pet = [p.x - 30, p.y + 20]
        self.i_frames = 150
        self.chase = None
        self.shots = []
        self.trail_pts = []
        if self.ufo:
            self.ufo["ph"], self.ufo["cd"] = 0, 120
        if theme(self.altitude())[0] == AD_IDX:
            self.ad_timer = max(self.ad_timer, 900)

    def revive(self):
        if self.state == "over" and self.inv["revive"] > 0:
            self.inv["revive"] -= 1
            self.save()
            self.revive_at()
            self.state = "play"
            self.play_sfx("revive")
            self.resume_music()

    def update_totem(self):
        self.tick += 1
        self.totem_t += 1
        for _ in range(4):
            a, sp = random.uniform(0, 6.28), random.uniform(1.5, 6)
            self.totem_parts.append([W / 2, H / 2, math.cos(a) * sp, math.sin(a) * sp - 1, random.randint(25, 55),
                                     random.choice(((90, 220, 90), (250, 220, 70), (140, 255, 120), (255, 240, 150)))])
        for q in self.totem_parts:
            q[0] += q[2]
            q[1] += q[3]
            q[3] += 0.05
            q[4] -= 1
        self.totem_parts = [q for q in self.totem_parts if q[4] > 0]
        if self.totem_t >= 110:
            self.revive_at()
            self.state = "play"
            self.resume_music()

    # ------------------------------------------------------------ update
    def bounce_v(self, spring):
        if self.boots > 0:
            self.boots -= 1
            return -30 if spring else -20
        return -26 if spring else -14

    def update(self):
        self.tick += 1
        p = self.player
        D = self.diff()
        keys = pygame.key.get_pressed()
        tdx, self.tdy = self.touch_dir()
        dirx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        if not dirx:
            dirx = tdx
        target = dirx * SPEEDS[self.settings["speed"]]
        if self.fly:
            self.update_fly(dirx, keys)
        else:
            p.vx += (target - p.vx) * 0.22
            if dirx:
                p.face = dirx
            p.x += p.vx
            if p.x > W:
                p.x = -p.W
            elif p.x < -p.W:
                p.x = W

        prev_feet = p.feet
        if self.intro:                              # untargetable from the black fade until the Ice King arrives
            self.i_frames = max(self.i_frames, 2)
        if self.fly:
            pass
        elif self.rocket > 0:
            self.rocket -= 1
            p.vy = -20
            self.i_frames = max(self.i_frames, 2)
        else:
            p.vy += 0.5
        if not self.fly:
            p.y += p.vy
        if self.i_frames > 0:
            self.i_frames -= 1
        if self.shield > 0:                        # Bubble Shield keeps you invincible
            self.shield -= 1
            self.i_frames = max(self.i_frames, 2)
        if self.double > 0:
            self.double -= 1

        for pl in self.plats:
            pl.update()
        for c in self.pickups:
            c.sync()

        if p.vy > 0 and not self.fly:
            if self.ground_y < H + 40 and prev_feet <= self.ground_y + 3 and p.feet >= self.ground_y:
                p.y = self.ground_y - p.H
                p.vy = -14
            else:
                for pl in self.plats:
                    if pl.broken:
                        continue
                    if (p.x + p.W - 6 > pl.x and p.x + 6 < pl.x + pl.W
                            and prev_feet <= pl.y + 3 and p.feet >= pl.y):
                        if pl.kind == "breakable" and pl.crack == 0:
                            pl.crack = CRACK_FRAMES          # starts the 1-second countdown
                        p.y = pl.y - p.H
                        p.vy = self.bounce_v(pl.spring)
                        break

        # camera follows the player upward
        line = H * 0.42
        if p.y < line and not self.fly:
            d = line - p.y
            p.y = line
            for pl in self.plats:
                pl.y += d
            for c in self.pickups:
                if not c.pl:
                    c.y += d
            self.top_y += d
            self.ground_y += d
            self.scroll += d
            mult = 1 + int(self.altitude() // SEG) * 0.4         # higher biome = more points
            self.score += d * 0.1 * mult * D["reward"]
            for m in self.meteors:
                m[1] += d * 0.5
            for q in self.trail_pts:
                q[1] += d

        self.push_trail(p.x + p.W / 2, p.y + p.H * 0.6)

        # ---- the pet trails behind you
        pet_x, pet_y = self.pet
        tx, ty = p.x + p.W / 2 - p.face * 40, p.y + 20 + math.sin(self.tick * 0.12) * 4
        if abs(tx - pet_x) > W * 0.6:                 # you wrapped around the screen edge
            pet_x = tx
        self.pet = [pet_x + (tx - pet_x) * 0.12, pet_y + (ty - pet_y) * 0.18]

        # ---- coins (and the magnet)
        cx, cy = p.x + p.W / 2, p.y + p.H / 2
        if self.magnet > 0:
            self.magnet -= 1
        for c in self.pickups:
            if self.magnet > 0:
                dx, dy = cx - c.x, cy - c.y
                dist = math.hypot(dx, dy)
                if 1 < dist < 170:
                    c.pl = None
                    step = min(9.0, dist)
                    c.x += dx / dist * step
                    c.y += dy / dist * step
            if abs(c.x - cx) < 26 and abs(c.y - cy) < 34:
                c.taken = True
                v = max(1, round(c.value * D["reward"])) * (2 if self.double > 0 else 1)
                self.coins += v
                self.run_coins += v
                self.play_sfx("coin5" if c.value > 1 else "coin")
        self.pickups = [c for c in self.pickups if not c.taken and c.y < H + 60]

        self.plats = [pl for pl in self.plats if pl.y < H + 60]
        self.fill_platforms()

        idx = theme(self.altitude())[0]
        if idx > self.last_idx:
            self.last_idx = idx
            self.banner = 150
            self.banner_text = BIOMES[idx][0]
            if self.settings["pets"] and idx in self.pets_owned:
                self.say(f"{PETS[idx][0]} joins you!", 120)
            if idx == AD_IDX:
                self.ad_timer = D["chase"] * FPS
                self.say(f"Reach {BIOMES[idx + 1][0]} in {D['chase']}s or they'll catch you!", 240)
            elif idx == ALIEN_IDX:
                self.ufo_timer = ALIEN_WAIT * FPS
                self.say(f"Reach {BIOMES[idx + 1][0]} within {ALIEN_WAIT}s or the alien attacks!", 240)
            elif idx == TUNDRA_IDX and not self.boss_dead and self.boss is None and not self.intro:
                self.begin_boss_intro()
        if self.banner:
            self.banner -= 1

        if idx == 8 and self.tick % 150 == 0:       # thunder rumble to match the lightning
            self.play_sfx("thunder")
        if idx == 9 and random.random() < 0.05:   # shooting stars in Cosmic
            self.meteors.append([random.randint(60, W + 100), -10, -random.uniform(3, 6),
                                 random.uniform(5, 9)])
        for m in self.meteors:
            m[0] += m[2]
            m[1] += m[3]
        self.meteors = [m for m in self.meteors if m[1] < H + 20 and m[0] > -40]

        self.update_chase(idx, p)
        if self.state != "play":
            return
        self.update_alien(idx, p)
        if self.state != "play":
            return
        self.update_intro()
        self.update_boss(p)
        if self.state != "play":
            return
        self.update_bfx()
        if self.fly and self.fly_exit_at and pygame.time.get_ticks() >= self.fly_exit_at:
            self.exit_fly()
        self.update_shots(p)
        if self.state != "play":
            return

        if p.y > H:
            if self.i_frames > 0:                  # protected: bounce back up
                p.y, p.vy = H - p.H - 1, -20
            else:
                self.die("fell")

    # ------------------------------------------------------------ flight mode (boss intro + fight)
    def enter_fly(self):
        """The black fade starts: slabs vanish, gravity is off, you steer freely like a plane."""
        self.fly = True
        self.fly_exit_at = None
        self.plats = []
        self.pickups = []
        self.rocket = self.boots = 0
        self.ground_y = H + 2000
        self.top_y = -2000
        self.say("FLIGHT MODE - steer (arrows/WASD or touch) and DASH!", 220)

    def exit_fly(self):
        """Ice King beaten (screen is black): slabs come back and you hop on again."""
        p = self.player
        self.fly = False
        self.fly_exit_at = None
        self.dash_t = self.dash_cd = 0
        self.dash_ghosts = []
        y = H * 0.66
        self.plats = [Platform(W / 2 - 45, y, "normal", False, 90)]
        self.pickups = []
        self.top_y = y
        self.ground_y = H + 2000
        p.x, p.y, p.vx, p.vy = W / 2 - p.W / 2, y - p.H, 0.0, -14
        self.pet = [p.x - 30, p.y + 20]
        self.trail_pts = []
        self.fill_platforms()

    def fly_ceiling(self):
        b = self.boss
        return BOSS_CEIL if (b and not b["dying"]) else FLY_TOP

    # ---- touch controls (Android)
    def ui_hit(self, q):
        """True if this touch point is on a button (pause / hotbar / dash), so it must not steer."""
        x, y = q
        if y < 56 and abs(x - W // 2) < 30:
            return True
        if y >= H - 60:
            if self.fly and x >= W - 128:
                return True
            if x < 10 + 6 * 56:
                return True
        return False

    def touch_pts(self):
        pts = list(self.fingers.values())
        if not ANDROID and pygame.mouse.get_pressed()[0]:      # desktop testing: hold the mouse like a finger
            pts.append(pygame.mouse.get_pos())
        return [q for q in pts if not self.ui_hit(q)]

    def touch_dir(self):
        """Normal climbing: hold the left / right half of the screen. Flight mode: fly toward your finger."""
        pts = self.touch_pts()
        if not pts or self.state != "play":
            return 0, 0
        p = self.player
        if self.fly:
            fx, fy = pts[0]
            cx, cy = p.x + p.W / 2, p.y + p.H / 2
            dx = 0 if abs(fx - cx) < 10 else clamp((fx - cx) / 24, -1, 1)
            dy = 0 if abs(fy - cy) < 10 else clamp((fy - cy) / 24, -1, 1)
            return dx, dy
        n = sum(1 if q[0] >= W / 2 else -1 for q in pts)
        return (n > 0) - (n < 0), 0

    def play_tap(self, pos):
        """A tap during play: pause button, dash button, or one of the hotbar slots."""
        x, y = pos
        if y < 56 and abs(x - W // 2) < 30:
            self.pause_game()
        elif y >= H - 58:
            if self.fly and x >= W - 128:
                self.try_dash()
                return
            i = (x - 10) // 56
            if 0 <= i < 6 and (x - 10) % 56 < 48:
                self.use_item(("rocket", "boots", "magnet", "shield", "double", "mega")[i])

    def try_dash(self):
        """SPACE / SHIFT in flight mode: a quick burst toward where you are steering (or where you face)."""
        if not self.fly or self.state != "play" or self.dash_t > 0 or self.dash_cd > 0:
            return
        keys = pygame.key.get_pressed()
        dx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        dy = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
        if not dx and not dy:
            dx, dy = self.touch_dir()
        if not dx and not dy:
            dx = self.player.face
        n = math.hypot(dx, dy)
        self.dash_vec = (dx / n, dy / n)
        if dx:
            self.player.face = 1 if dx > 0 else -1
        self.dash_t = DASH_FRAMES
        self.dash_cd = DASH_COOLDOWN
        self.i_frames = max(self.i_frames, DASH_FRAMES + 3)
        self.play_sfx("dash")

    def draw_dash_hud(self):
        r = pygame.Rect(W - 128, H - 58, 118, 48)
        ready = self.dash_cd <= 0
        pygame.draw.rect(self.screen, (12, 10, 36), r, border_radius=8)
        frac = 1.0 if ready else 1.0 - self.dash_cd / DASH_COOLDOWN
        pygame.draw.rect(self.screen, (60, 150, 210) if not ready else (110, 230, 255),
                         (r.x + 3, r.y + 3, int((r.w - 6) * frac), r.h - 6), border_radius=6)
        pygame.draw.rect(self.screen, (120, 255, 150) if ready else (120, 170, 240), r, 2, border_radius=8)
        self.text(self.f_small, "DASH", (r.centerx, r.y + 15), (255, 255, 255), center=True)
        self.text(self.f_tiny, "TAP / SPACE", (r.centerx, r.y + 34), (230, 245, 255), shadow=False, center=True)

    def update_fly(self, dirx, keys):
        p = self.player
        D = self.diff()
        diry = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
        if not diry:
            diry = self.tdy
        sp = SPEEDS[self.settings["speed"]]
        if dirx and diry:
            sp *= 0.7071
        if self.dash_cd > 0:
            self.dash_cd -= 1
        if self.dash_t > 0:                          # mid-dash: fixed direction, fast, untouchable
            self.dash_t -= 1
            p.vx, p.vy = self.dash_vec[0] * DASH_SPEED, self.dash_vec[1] * DASH_SPEED
            self.i_frames = max(self.i_frames, 2)
            self.dash_ghosts.append([p.x, p.y, 14])
        else:
            p.vx += (dirx * sp - p.vx) * 0.22
            p.vy += (diry * sp - p.vy) * 0.22
            if dirx:
                p.face = dirx
        for g_ in self.dash_ghosts:
            g_[2] -= 1
        self.dash_ghosts = [g_ for g_ in self.dash_ghosts if g_[2] > 0]
        p.x = clamp(p.x + p.vx, 0, W - p.W)
        ceil = self.fly_ceiling()
        ny = p.y + p.vy
        if ny < ceil:
            if p.y < ceil - 0.5:                      # the Ice King just arrived above you: you get pushed down smoothly
                ny = p.y + min(10.0, ceil - p.y)
            else:                                     # the barrier: you can't go above the boss
                ny = ceil
                p.vy = max(p.vy, 0.0)
        p.y = min(ny, H - p.H - 8)
        # the world drifts by itself: the climb meter (= boss health) keeps filling
        d = FLY_SCROLL_BOSS if (self.boss and not self.boss["dying"]) else FLY_SCROLL_WAIT
        self.scroll += d
        mult = 1 + int(self.altitude() // SEG) * 0.4
        self.score += d * 0.1 * mult * D["reward"]
        for m in self.meteors:
            m[1] += d * 0.5
        for q in self.trail_pts:
            q[1] += d

    def update_chase(self, idx, p):
        """In Angels & Demons you must reach the next biome before the timer runs out."""
        if idx != AD_IDX:
            if self.chase:                         # escaped into the next biome
                self.chase = None
                self.say("You escaped!", 120)
            return
        if self.chase is None and self.ad_timer > 0:
            self.ad_timer -= 1
            if self.ad_timer in (600, 300, 180, 120, 60):
                self.play_sfx("warn")
            if self.ad_timer == 0:
                self.chase = {"ax": -70.0, "ay": p.y - 40, "dx": W + 70.0, "dy": p.y - 40, "t": 0}
                self.play_sfx("warn")
        c = self.chase
        if c:
            c["t"] += 1
            tx, ty = p.x + p.W / 2, p.y + 10
            caught = False
            for k in ("a", "d"):
                dx, dy = tx - c[k + "x"], ty - c[k + "y"]
                dist = math.hypot(dx, dy)
                step = min(dist, 4.2 + c["t"] * 0.003)
                if dist > 1:
                    c[k + "x"] += dx / dist * step
                    c[k + "y"] += dy / dist * step
                if dist < 40 and self.i_frames <= 0:
                    caught = True
            if caught:
                self.die("caught")

    # ------------------------------------------------------------ scenery
    def hill_y(self, x, hy):
        return hy - 36 * (0.5 + 0.5 * math.sin(x * 0.017 + 4.0))

    def draw_hills(self, L, h1, h2, hy):
        for col, base, amp, fr, ph in ((h1, hy - 70, 50, 0.011, 1.0), (h2, hy, 36, 0.017, 4.0)):
            pts = [(0, H + 10)]
            for x in range(0, W + 16, 16):
                pts.append((x, base - amp * (0.5 + 0.5 * math.sin(x * fr + ph))))
            pts.append((W, H + 10))
            pygame.draw.polygon(L, col, pts)

    def draw_mountains(self, L, col, cap, hy):
        for x, w, h in ((70, 230, 170), (250, 260, 210), (430, 220, 150)):
            top = (x, hy - 60 - h)
            pygame.draw.polygon(L, col, [(x - w // 2, hy - 40), top, (x + w // 2, hy - 40)])
            if cap:
                k = 0.3
                pygame.draw.polygon(L, cap, [top, (x - w * k / 2, top[1] + h * k), (x + w * k / 2, top[1] + h * k)])

    def draw_water(self, L, hy):
        top = int(hy - 30)
        pygame.draw.rect(L, (66, 140, 210), (0, top, W, H - top + 10))
        for j in range(7):
            wy = top + 14 + j * 26
            for x0 in range(0, W + 60, 90):
                ox = (x0 + j * 37 + self.tick * (0.3 + j * 0.08)) % (W + 80) - 40
                pygame.draw.arc(L, (160, 212, 248), (ox, wy, 40, 10), 0, math.pi, 2)
        for lx in (70, 250, 400):                                  # lily pads
            pygame.draw.ellipse(L, (60, 160, 80), (lx, top + 70 + (lx % 50), 30, 12))
            pygame.draw.circle(L, (255, 170, 200), (lx + 15, top + 72 + (lx % 50)), 4)

    def draw_prop(self, L, kind, x, y, k, i):
        t = self.tick
        if kind == "tree":
            pygame.draw.rect(L, (92, 64, 40), (x - 4 * k, y - 38 * k, 8 * k, 38 * k))
            pygame.draw.circle(L, (34, 110, 46), (x, y - 50 * k), 24 * k)
            pygame.draw.circle(L, (52, 146, 60), (x - 9 * k, y - 56 * k), 14 * k)
        elif kind == "pine":
            pygame.draw.rect(L, (80, 56, 40), (x - 3 * k, y - 10 * k, 6 * k, 10 * k))
            for j in range(3):
                bw, by = (26 - j * 6) * k, y - (10 + j * 20) * k
                pygame.draw.polygon(L, (34, 96, 70), [(x - bw, by), (x + bw, by), (x, by - 30 * k)])
                pygame.draw.polygon(L, (240, 248, 255), [(x - bw * 0.45, by - 14 * k), (x + bw * 0.45, by - 14 * k), (x, by - 30 * k)])
        elif kind == "cactus":
            c = (60, 140, 70)
            pygame.draw.rect(L, c, (x - 6 * k, y - 50 * k, 12 * k, 50 * k), border_radius=5)
            pygame.draw.rect(L, c, (x - 20 * k, y - 36 * k, 14 * k, 8 * k), border_radius=3)
            pygame.draw.rect(L, c, (x - 20 * k, y - 48 * k, 8 * k, 20 * k), border_radius=3)
            pygame.draw.rect(L, c, (x + 6 * k, y - 28 * k, 14 * k, 8 * k), border_radius=3)
            pygame.draw.rect(L, c, (x + 14 * k, y - 40 * k, 8 * k, 20 * k), border_radius=3)
        elif kind == "palm":
            tx, ty = x + 8 * k, y - 60 * k
            pygame.draw.line(L, (110, 76, 40), (x, y), (tx, ty), int(5 * k) + 1)
            for dx, dy in ((-34, 10), (-22, -6), (0, -14), (22, -6), (34, 10)):
                pygame.draw.line(L, (30, 140, 60), (tx, ty), (tx + dx * k, ty + dy * k), 5)
        elif kind == "volcano":
            w, h = 150 * k, 130 * k
            pygame.draw.polygon(L, (74, 48, 44), [(x - w, y), (x - 22 * k, y - h), (x + 22 * k, y - h), (x + w, y)])
            pygame.draw.polygon(L, (255, 120, 40), [(x - 22 * k, y - h), (x + 22 * k, y - h), (x + 12 * k, y - h + 14 * k),
                                                    (x, y - h + 6 * k), (x - 12 * k, y - h + 16 * k)])
            pygame.draw.line(L, (255, 150, 50), (x, y - h + 8 * k), (x - 26 * k, y - 20 * k), 4)
            for j in range(3):
                pygame.draw.circle(L, (80, 66, 66, 210), (x + math.sin(t * 0.02 + j) * 8, y - h - (10 + j * 22) * k), (14 + j * 5) * k)
        elif kind == "kelp":
            pts = [(x + math.sin(t * 0.04 + j * 0.7 + i) * 8 * k, y - j * 10 * k) for j in range(8)]
            pygame.draw.lines(L, (40, 160, 110), False, pts, 5)
            pygame.draw.circle(L, (255, 130, 150), (x + 22 * k, y - 4 * k), 9 * k)       # coral
        elif kind == "fern":
            for a in (-1.0, -0.5, 0, 0.5, 1.0):
                pygame.draw.line(L, (60, 134, 50), (x, y), (x + a * 42 * k, y - 62 * k + abs(a) * 22 * k), 4)
        elif kind == "rock":
            pygame.draw.polygon(L, (60, 68, 88), [(x - 30 * k, y), (x - 18 * k, y - 34 * k), (x + 4 * k, y - 52 * k),
                                                  (x + 22 * k, y - 30 * k), (x + 34 * k, y)])
        elif kind == "cherry":
            pygame.draw.rect(L, (96, 62, 50), (x - 5 * k, y - 40 * k, 10 * k, 40 * k))
            for dx, dy, r, c in ((-12, -48, 16, (250, 160, 196)), (12, -50, 17, (255, 184, 212)), (0, -62, 15, (240, 140, 180))):
                pygame.draw.circle(L, c, (x + dx * k, y + dy * k), r * k)
        elif kind == "temple":
            sand, hi = (118, 90, 126), (158, 128, 160)
            for dx in (-20, 20):
                pygame.draw.rect(L, sand, (x + dx * k - 6 * k, y - 62 * k, 12 * k, 62 * k))
                pygame.draw.rect(L, hi, (x + dx * k - 9 * k, y - 68 * k, 18 * k, 8 * k))
            pygame.draw.rect(L, hi, (x - 32 * k, y - 78 * k, 64 * k, 10 * k))
            pygame.draw.polygon(L, sand, [(x - 36 * k, y - 78 * k), (x, y - 98 * k), (x + 36 * k, y - 78 * k)])
        elif kind == "mushroom":
            c = ((140, 90, 255), (80, 200, 255), (255, 120, 220))[i % 3]
            pygame.draw.circle(L, c + (60,), (x, y - 36 * k), 34 * k)
            pygame.draw.rect(L, (230, 220, 240), (x - 5 * k, y - 34 * k, 10 * k, 34 * k))
            pygame.draw.ellipse(L, c, (x - 22 * k, y - 52 * k, 44 * k, 28 * k))
            pygame.draw.circle(L, (255, 255, 255), (x - 8 * k, y - 40 * k), 3 * k)
            pygame.draw.circle(L, (255, 255, 255), (x + 9 * k, y - 36 * k), 2 * k)
        elif kind == "crystal":
            c = ((255, 110, 200), (120, 240, 230))[i % 2]
            pygame.draw.polygon(L, c, [(x - 8 * k, y), (x - 12 * k, y - 30 * k), (x, y - 64 * k), (x + 12 * k, y - 30 * k), (x + 8 * k, y)])
            pygame.draw.polygon(L, lerpc(c, (255, 255, 255), 0.5), [(x, y - 64 * k), (x + 12 * k, y - 30 * k), (x + 8 * k, y), (x + 1 * k, y)])
        elif kind == "spike":
            pygame.draw.polygon(L, (190, 225, 250), [(x - 10 * k, y), (x, y - 62 * k), (x + 10 * k, y)])
            pygame.draw.polygon(L, (230, 246, 255), [(x, y - 62 * k), (x + 10 * k, y), (x + 2 * k, y)])
            pygame.draw.polygon(L, (170, 210, 240), [(x + 8 * k, y), (x + 20 * k, y - 34 * k), (x + 30 * k, y)])

    def draw_floater(self, L, kind, i, x, y, k, dr, sc):
        t = self.tick
        if kind in ("cloud", "storm"):
            if kind == "storm":
                col, edge, k = (52, 58, 76), (34, 38, 52), k * 1.4
            else:
                col = sc.get("fc", (255, 255, 255))
                edge = tuple(int(c * 0.86) for c in col)
            for c, o in ((edge, 3), (col, 0)):
                pygame.draw.ellipse(L, c, (x - 40 * k - o, y - 4 * k - o, 80 * k + 2 * o, 26 * k + 2 * o))
                pygame.draw.ellipse(L, c, (x - 20 * k - o, y - 20 * k - o, 44 * k + 2 * o, 34 * k + 2 * o))
                pygame.draw.ellipse(L, c, (x + 6 * k - o, y - 14 * k - o, 38 * k + 2 * o, 28 * k + 2 * o))
        elif kind == "bird":
            d = math.sin(t * 0.18 + i) * 4 * k
            pygame.draw.lines(L, sc.get("bc", (50, 50, 50)), False,
                              [(x - 10 * k, y - 4 * k + d), (x, y), (x + 10 * k, y - 4 * k + d)], 2)
        elif kind == "ptero":
            d = math.sin(t * 0.12 + i) * 8 * k
            c = (96, 64, 48)
            pygame.draw.polygon(L, c, [(x - 2 * k, y - 2 * k), (x - 38 * k, y - 16 * k + d), (x - 18 * k, y + 2 * k)])
            pygame.draw.polygon(L, c, [(x + 2 * k, y - 2 * k), (x + 12 * k, y - 24 * k + d), (x + 22 * k, y - 2 * k)])
            pygame.draw.ellipse(L, c, (x - 10 * k, y - 5 * k, 24 * k, 10 * k))
            pygame.draw.polygon(L, c, [(x + 12 * k, y - 2 * k), (x + 30 * k, y + 1 * k), (x + 12 * k, y + 4 * k)])
        elif kind == "toucan":
            f, d = dr, math.sin(t * 0.2 + i) * 7 * k
            pygame.draw.polygon(L, (20, 20, 34), [(x - f * 12 * k, y - 1 * k), (x - f * 28 * k, y + 3 * k), (x - f * 12 * k, y + 6 * k)])
            pygame.draw.ellipse(L, (28, 28, 42), (x - 15 * k, y - 8 * k, 30 * k, 15 * k))
            pygame.draw.ellipse(L, (252, 250, 236), (x + f * 7 * k - 5 * k, y - 6 * k, 10 * k, 11 * k))
            pygame.draw.polygon(L, (30, 50, 120), [(x - f * 4 * k, y - 4 * k), (x - f * 16 * k, y - 20 * k + d), (x + f * 8 * k, y - 5 * k)])
            pygame.draw.circle(L, (28, 28, 42), (int(x + f * 14 * k), int(y - 5 * k)), max(2, int(6 * k)))
            pygame.draw.circle(L, (255, 240, 120), (int(x + f * 13 * k), int(y - 8 * k)), max(2, int(3 * k)))
            beak = [(x + f * 17 * k, y - 10 * k), (x + f * 40 * k, y - 4 * k), (x + f * 17 * k, y + 1 * k)]
            pygame.draw.polygon(L, (255, 156, 30), beak)
            pygame.draw.polygon(L, (200, 40, 30), [(x + f * 30 * k, y - 7 * k), (x + f * 40 * k, y - 4 * k), (x + f * 30 * k, y - 2 * k)])
            pygame.draw.polygon(L, (60, 30, 20), beak, 1)
        elif kind == "fish":
            col = ((255, 170, 60), (110, 210, 255), (255, 120, 170))[i % 3]
            pygame.draw.ellipse(L, col, (x - 14 * k, y - 7 * k, 28 * k, 14 * k))
            pygame.draw.polygon(L, col, [(x - dr * 12 * k, y), (x - dr * 24 * k, y - 8 * k), (x - dr * 24 * k, y + 8 * k)])
            pygame.draw.circle(L, (20, 20, 30), (x + dr * 8 * k, y - 2 * k), 2)
        elif kind == "planet" or (kind == "ufo" and i < 2):
            cols = ((255, 130, 200), (120, 240, 230)) if kind == "ufo" else \
                ((230, 130, 80), (110, 170, 255), (190, 130, 240), (240, 220, 130))
            col = cols[i % len(cols)]
            r = int(16 + 12 * k)
            if i % 2 == 0:
                pygame.draw.ellipse(L, lerpc(col, (255, 255, 255), 0.5), (x - r * 1.7, y - r * 0.35, r * 3.4, r * 0.7), 3)
            pygame.draw.circle(L, col, (x, y), r)
            pygame.draw.circle(L, lerpc(col, (0, 0, 0), 0.35), (x + r * 0.3, y + r * 0.2), r * 0.7)
            pygame.draw.circle(L, col, (x - r * 0.1, y - r * 0.1), r * 0.7)
        elif kind == "ufo":
            by = y + math.sin(t * 0.05 + i) * 5
            pygame.draw.circle(L, (130, 240, 200, 200), (x, by - 6 * k), 12 * k)
            pygame.draw.ellipse(L, (150, 160, 184), (x - 28 * k, by - 4 * k, 56 * k, 16 * k))
            pygame.draw.ellipse(L, (60, 66, 90), (x - 28 * k, by - 4 * k, 56 * k, 16 * k), 2)
            for dx in (-16, 0, 16):
                pygame.draw.circle(L, (255, 240, 120), (x + dx * k, by + 5 * k), 2)
        elif kind == "block":
            y += math.sin(t * 0.03 + i) * 4
            pygame.draw.rect(L, (150, 132, 100), (x - 20 * k, y - 12 * k, 40 * k, 24 * k))
            pygame.draw.rect(L, (186, 168, 132), (x - 20 * k, y - 12 * k, 40 * k, 6 * k))
            pygame.draw.rect(L, (90, 76, 56), (x - 20 * k, y - 12 * k, 40 * k, 24 * k), 2)
        elif kind == "wing":
            holy = x < W / 2
            col = (255, 250, 225) if holy else (60, 20, 40)
            edge = (240, 200, 110) if holy else (230, 60, 50)
            d = math.sin(t * 0.08 + i) * 6 * k
            for sg in (-1, 1):
                pts = [(x, y), (x + sg * 14 * k, y - 22 * k + d), (x + sg * 44 * k, y - 20 * k + d),
                       (x + sg * 34 * k, y - 6 * k + d), (x + sg * 40 * k, y + 6 * k + d), (x + sg * 14 * k, y + 8 * k)]
                pygame.draw.polygon(L, col, pts)
                pygame.draw.polygon(L, edge, pts, 2)
        elif kind == "moon":
            if i < 2:
                r = int(26 + 10 * k)
                pygame.draw.circle(L, (232, 232, 255), (x, y), r)
                pygame.draw.circle(L, (200, 200, 230), (x - r * 0.3, y - r * 0.2), r * 0.22)
                pygame.draw.circle(L, (200, 200, 230), (x + r * 0.3, y + r * 0.3), r * 0.15)
            else:
                pygame.draw.circle(L, (190, 150, 255, 90), (x, y), 14 * k)
                pygame.draw.circle(L, (235, 215, 255), (x, y), 4 * k)

    def draw_particles(self, L, kind, sc):
        t, sy = self.tick, self.scroll
        pc = sc.get("pc", (255, 255, 255))
        for x0, y0, sz, ph in self.parts:
            if kind == "snow":
                y = (y0 + t * (1.0 + sz * 1.6) + sy * 0.5) % (H + 20) - 10
                x = (x0 + math.sin(t * 0.03 + ph) * 14 - t * 0.3) % W
                pygame.draw.circle(L, (255, 255, 255, 230), (x, y), 1 + sz * 2)
            elif kind == "rain":
                y = (y0 + t * 16 + sy * 0.5) % (H + 40) - 20
                x = (x0 - t * 3) % W
                pygame.draw.line(L, (170, 190, 235, 190), (x, y), (x - 3, y + 14), 1)
            elif kind == "ember":
                y = (y0 - t * (0.6 + sz) + sy * 0.3) % (H + 20)
                x = x0 + math.sin(t * 0.04 + ph) * 10
                pygame.draw.circle(L, lerpc((255, 120, 40), (255, 220, 100), sz) + (230,), (x, y), 1 + sz * 2)
            elif kind == "bubble":
                y = (y0 - t * (0.5 + sz * 0.8) + sy * 0.3) % (H + 20)
                x = x0 + math.sin(t * 0.03 + ph) * 8
                pygame.draw.circle(L, (200, 240, 255, 170), (x, y), 2 + sz * 5, 1)
            elif kind in ("petal", "leaf"):
                y = (y0 + t * (0.8 + sz * 0.6) + sy * 0.4) % (H + 20) - 10
                x = (x0 + math.sin(t * 0.03 + ph) * 22 + t * 0.2) % W
                c = (255, 176, 204, 235) if kind == "petal" else pc + (235,)
                pygame.draw.ellipse(L, c, (x, y, 6 + sz * 3, 4 + sz * 2))
            elif kind == "dust":
                y = (y0 + sy * 0.4) % H
                x = (x0 + t * (2 + sz * 3)) % W
                pygame.draw.line(L, pc + (140,), (x, y), (x + 6 + sz * 10, y), 1)
            elif kind == "star":
                y = (y0 + sy * 0.05 * (0.2 + sz)) % H
                pygame.draw.circle(L, (255, 255, 240, int(150 + 100 * math.sin(t * 0.05 + ph))), (x0, y), 1 + (sz > 0.8))
            elif kind == "spark":
                if x0 < W / 2:
                    y = (y0 + t * (0.5 + sz * 0.5) + sy * 0.3) % (H + 20)
                    pygame.draw.circle(L, (255, 250, 210, 230), (x0 + math.sin(t * 0.03 + ph) * 12, y), 1 + sz * 2)
                else:
                    y = (y0 - t * (0.6 + sz) + sy * 0.3) % (H + 20)
                    pygame.draw.circle(L, (255, 90, 50, 230), (x0 + math.sin(t * 0.04 + ph) * 10, y), 1 + sz * 2)
            elif kind == "firefly":
                x = x0 + math.sin(t * 0.02 + ph) * 30
                y = (y0 + math.cos(t * 0.017 + ph) * 20 + sy * 0.3) % H
                b = max(0.0, math.sin(t * 0.05 + ph))
                pygame.draw.circle(L, (255, 240, 120, int(70 * b)), (x, y), 7)
                pygame.draw.circle(L, (255, 245, 150, int(100 + 155 * b)), (x, y), 2)
            elif kind == "spore":
                y = (y0 - t * (0.3 + sz * 0.5) + sy * 0.3) % (H + 20)
                x = x0 + math.sin(t * 0.03 + ph) * 12
                pygame.draw.circle(L, (140, 255, 200, 200), (x, y), 1 + sz * 3)

    def draw_biome(self, idx, a):
        if a <= 0:
            return
        sc, t, sy = SCENES[idx], self.tick, self.scroll
        L = self.overlay
        flash = 0
        ph = t % 150
        if sc.get("storm") and ph < 16:
            flash = int(110 * (1 - ph / 16))
        L.fill((255, 255, 255, flash) if flash else (0, 0, 0, 0))
        if sc.get("storm") and ph < 16:
            self.draw_lightning(L, t // 150, ph)

        # ---- backdrop effects
        if sc.get("cosmic"):
            for cx, cy, r, col in ((120, 220, 200, (150, 60, 220, 46)), (380, 480, 240, (60, 120, 255, 40)),
                                   (260, 80, 170, (255, 80, 160, 34))):
                y = (cy + sy * 0.08) % (H + 400) - 200
                pygame.draw.circle(L, col, (cx, y), r)
                pygame.draw.circle(L, col[:3] + (col[3] + 20,), (cx, y), r * 0.6)
            self.draw_black_hole(L)
            self.draw_asteroids(L)
            for mx, my, vx, vy in self.meteors:
                pygame.draw.line(L, (255, 190, 120), (mx, my), (mx - vx * 5, my - vy * 5), 3)
                pygame.draw.circle(L, (255, 240, 200), (int(mx), int(my)), 3)
        if sc.get("sun"):
            pygame.draw.circle(L, (255, 240, 170, 70), (390, 130), 72)
            pygame.draw.circle(L, (255, 238, 140), (390, 130), 50)
        if sc.get("split"):
            self.draw_split(L)
        if sc.get("rays"):
            for j in range(4):
                x = 60 + j * 120 + math.sin(t * 0.01 + j) * 20
                pygame.draw.polygon(L, sc.get("rc", (120, 220, 240, 30)), [(x, 0), (x + 34, 0), (x + 100, H), (x - 60, H)])
        if sc.get("kraken"):
            self.draw_kraken(L)
        if sc.get("aurora"):
            for j, col in enumerate(((90, 255, 170), (110, 190, 255), (190, 120, 255))):
                pts = [(x, 110 + j * 46 + math.sin(x * 0.02 + t * 0.03 + j * 2) * 26) for x in range(0, W + 20, 20)]
                pygame.draw.lines(L, col + (80,), False, pts, 22)
        if sc.get("jungle"):
            self.draw_jungle(L)
        if sc.get("vines"):
            for j, vx in enumerate((18, 88, 168, 300, 384, 452)):
                ln = 110 + (j * 53) % 110
                sw = math.sin(t * 0.03 + j) * 8
                pts = [(vx + sw * (yy / ln), yy) for yy in range(0, ln + 1, 10)]
                pygame.draw.lines(L, (36, 110, 50), False, pts, 4)
                for yy in range(30, ln, 34):
                    pygame.draw.ellipse(L, (60, 160, 70), (vx + sw * (yy / ln) - 10, yy, 20, 10))
                pygame.draw.circle(L, (255, 120, 160), pts[-1], 5)
        if sc.get("pillars"):
            for px in (14, W - 62):
                pygame.draw.rect(L, (176, 160, 124), (px, 0, 48, H))
                pygame.draw.rect(L, (140, 124, 92), (px + 8, 0, 6, H))
                for j in range(4):
                    cy = (sy * 0.3 + j * 240) % (H + 240) - 120
                    pygame.draw.rect(L, (214, 198, 156), (px - 8, cy, 64, 18))
                    pygame.draw.rect(L, (110, 96, 70), (px - 8, cy, 64, 18), 2)
        if sc.get("trunk"):
            col = sc["trunk"]
            if sc["prop"] == "cherry":
                tx = W - 64
                pygame.draw.rect(L, col, (tx, 0, 34, H))
                for j in range(3):
                    by = (sy * 0.25 + j * 300) % (H + 300) - 150
                    for dx, dy, r in ((-30, 0, 46), (14, -20, 52), (52, 10, 40), (-8, 30, 40)):
                        pygame.draw.circle(L, sc["blossom"], (tx + 17 + dx, by + dy), r)
            else:
                for tx in (-6, W - 30):
                    pygame.draw.rect(L, col, (tx, 0, 36, H))
                    for j in range(5):
                        ry = (sy * 0.3 + j * 150) % (H + 40) - 20
                        pygame.draw.circle(L, (120, 255, 210, 220), (tx + 18, ry), 4)

        if sc.get("sakura"):
            self.draw_sakura(L)
        if sc.get("gorilla"):
            self.draw_gorilla(L)

        # ---- horizon (hills + props), anchored to where the biome begins
        hy = H - 150 + (sy - idx * SEG * 10) * 0.4
        if sc["h1"] and hy < H + 170:
            if sc.get("glow"):
                pygame.draw.circle(L, (255, 90, 30, 50), (W // 2, hy + 120), 380)
                pygame.draw.circle(L, (255, 110, 30, 60), (W // 2, hy + 120), 250)
            if sc.get("mt"):
                self.draw_mountains(L, sc["mt"], sc.get("cap"), hy)
            self.draw_hills(L, sc["h1"], sc["h2"], hy)
            if sc["prop"] == "water":
                self.draw_water(L, hy)
            else:
                pxs = sc.get("pxs", ((40, 1.0), (150, 0.8), (262, 1.2), (372, 0.9), (446, 1.1)))
                for j, (px, k) in enumerate(pxs):
                    self.draw_prop(L, sc["prop"], px, self.hill_y(px, hy) + 4, k, j)

        if sc.get("dragon"):
            self.draw_lava_dragon(L)
        if sc.get("trex"):
            self.draw_trex_scene(L)

        # ---- floating things and weather
        for i, (x0, y0, k, par, vx) in enumerate(self.floats[:sc.get("fn", 7)]):
            spd = FLOAT_SPEED.get(sc["fl"], 1.0)
            x = (x0 + t * vx * spd) % (W + 160) - 80
            y = (y0 + sy * par) % (H + 260) - 130
            self.draw_floater(L, sc["fl"], i, x, y, k, 1 if vx > 0 else -1, sc)
        if sc["pt"]:
            self.draw_particles(L, sc["pt"], sc)
        L.set_alpha(a)
        self.screen.blit(L, (0, 0))

    # ------------------------------------------------------------ drawing
    def draw_background(self, bg):
        self.screen.fill(bg)
        alt = self.altitude()
        idx = min(int(alt // SEG), len(BIOMES) - 1)
        t = 0.0
        if idx < len(BIOMES) - 1:
            t = clamp(((alt % SEG) / SEG - 0.8) / 0.2, 0, 1)
        self.draw_biome(idx, int(255 * (1 - t)))
        if t > 0:
            self.draw_biome(idx + 1, int(255 * t))

    def draw_split(self, L):
        """Angels & Demons: heaven on the left half, hell on the right half."""
        t, sy = self.tick, self.scroll
        half = W // 2
        for j in range(0, H, 24):
            f = j / H
            pygame.draw.rect(L, lerpc((214, 230, 255), (150, 190, 250), f), (0, j, half, 24))
            pygame.draw.rect(L, lerpc((60, 6, 24), (172, 30, 20), f), (half, j, W - half, 24))
        for r, col in ((130, (230, 240, 255)), (95, (245, 248, 255)), (62, (255, 250, 214)), (40, (255, 255, 240))):
            pygame.draw.circle(L, col, (70, 100), r)                       # heavenly glow
        for r, col in ((150, (120, 20, 24)), (105, (170, 30, 20)), (66, (230, 70, 24))):
            pygame.draw.circle(L, col, (W - 40, H - 40), r)                # hellish glow
        for j in range(4):                                                  # heaven clouds
            x = (j * 140 + t * 0.25) % (half + 120) - 60
            y = (j * 210 + sy * 0.2) % (H + 200) - 100
            for dx, dy, w, h in ((-30, 0, 60, 22), (-14, -12, 40, 26), (6, -6, 34, 20)):
                pygame.draw.ellipse(L, (255, 255, 255), (x + dx, y + dy, w, h))
        for j in range(4):                                                  # floating hell rocks
            x = half + 40 + (j * 97) % (half - 80)
            y = (j * 190 + sy * 0.25) % (H + 200) - 100
            pts = [(x - 22, y), (x - 10, y - 22), (x + 8, y - 26), (x + 24, y - 4), (x + 12, y + 16), (x - 12, y + 14)]
            pygame.draw.polygon(L, (54, 22, 30), pts)
            pygame.draw.polygon(L, (255, 90, 40), pts, 2)
        pts = [(half + math.sin(y * 0.05 + t * 0.1) * 7, y) for y in range(0, H + 20, 20)]   # the rift
        pygame.draw.lines(L, (255, 240, 180), False, pts, 10)
        pygame.draw.lines(L, (255, 60, 40), False, pts, 4)
        for j in range(3):
            y = (j * 270 + sy * 0.3) % (H + 200) - 100
            draw_angel(L, 52 + j * 64 + math.sin(t * 0.03 + j) * 10, y + math.sin(t * 0.05 + j) * 6, 0.95 - j * 0.1, t + j * 20)
            y = (j * 270 + 130 + sy * 0.3) % (H + 200) - 100
            draw_demon(L, W - 52 - j * 64 + math.sin(t * 0.03 + j) * 10, y + math.sin(t * 0.05 + j + 1) * 6, 0.95 - j * 0.1, t + j * 20)

    def draw_ground(self):
        s = self.screen
        gy = int(self.ground_y)
        if gy >= H:
            return
        pygame.draw.rect(s, (128, 90, 56), (0, gy, W, H - gy))
        pygame.draw.rect(s, (98, 178, 68), (0, gy, W, 16))
        for x in range(10, W, 47):                       # pebbles in the dirt
            py = gy + 34 + (x * 7) % 40
            if py < H:
                pygame.draw.circle(s, (102, 70, 44), (x, py), 4)
        for x in range(0, W, 22):                        # grass tufts
            pygame.draw.line(s, (70, 150, 50), (x + 4, gy), (x + 7, gy - 7), 2)
            pygame.draw.line(s, (70, 150, 50), (x + 10, gy), (x + 9, gy - 5), 2)
        pygame.draw.line(s, OUTLINE, (0, gy), (W, gy), 3)
        pygame.draw.line(s, OUTLINE, (0, gy + 16), (W, gy + 16), 2)

    def draw_platform(self, pl, color):
        s = self.screen
        shake = random.randint(-2, 2) if pl.crack > 0 else 0
        r = pygame.Rect(int(pl.x) + shake, int(pl.y), pl.W, pl.H)
        if pl.kind == "moving":
            c = lerpc(color, (70, 120, 230), 0.75)
        elif pl.kind == "breakable":
            c = lerpc((176, 124, 78), (120, 70, 50), 1 - pl.crack / CRACK_FRAMES) if pl.crack > 0 else (176, 124, 78)
        else:
            c = color
        pygame.draw.rect(s, c, r, border_radius=6)
        pygame.draw.rect(s, OUTLINE, r, 2, border_radius=6)
        pygame.draw.line(s, lerpc(c, (255, 255, 255), 0.45), (r.x + 7, r.y + 4), (r.right - 9, r.y + 4), 2)
        if pl.kind == "breakable":
            a, b = pl.W // 3, pl.W * 2 // 3
            pygame.draw.line(s, OUTLINE, (r.x + a, r.y), (r.x + a + 6, r.bottom - 1), 2)
            pygame.draw.line(s, OUTLINE, (r.x + b, r.y + 1), (r.x + b - 6, r.bottom - 2), 2)
            if pl.crack > 0:                                  # more cracks the longer it has been stepped on
                pygame.draw.line(s, OUTLINE, (r.x + a + 6, r.y + 6), (r.x + a - 4, r.bottom - 1), 2)
                pygame.draw.line(s, OUTLINE, (r.x + b - 6, r.y + 5), (r.x + b + 5, r.bottom - 1), 2)
        if pl.spring:
            cx = r.centerx
            for i in range(3):
                pygame.draw.line(s, (200, 200, 205), (cx - 8, r.y - 3 - i * 4), (cx + 8, r.y - 7 - i * 4), 3)
            pygame.draw.rect(s, (220, 60, 60), (cx - 10, r.y - 18, 20, 6), border_radius=2)
            pygame.draw.rect(s, OUTLINE, (cx - 10, r.y - 18, 20, 6), 2, border_radius=2)

    def draw_coin(self, c):
        s = self.screen
        big = c.value > 1
        r = 13 if big else 9
        w = max(2, abs(math.cos(self.tick * 0.08 + c.x * 0.05)) * r)
        col, rim = ((255, 140, 50), (150, 70, 10)) if big else ((255, 214, 50), (150, 105, 10))
        rect = (c.x - w, c.y - r, w * 2, r * 2)
        pygame.draw.ellipse(s, col, rect)
        pygame.draw.ellipse(s, rim, rect, 2)
        if w > 5:
            pygame.draw.line(s, (255, 250, 200), (c.x - w * 0.4, c.y - r * 0.5), (c.x - w * 0.4, c.y + r * 0.2), 2)

    def draw_player(self, p, ox=0, oy=0):
        draw_char(self.screen, CHARACTERS[self.char_idx], int(p.x) + ox, int(p.y) + oy, 1.0, p.face, p.vy < 0, self.tick)

    def draw_chasers(self):
        c = self.chase
        if not c:
            return
        draw_angel(self.screen, c["ax"], c["ay"], 1.7, self.tick)
        draw_demon(self.screen, c["dx"], c["dy"], 1.7, self.tick)

    # ------------------------------------------------------------ text & widgets
    def text(self, font, msg, pos, color, shadow=True, center=False):
        img = font.render(msg, True, color)
        rect = img.get_rect()
        if center:
            rect.center = pos
        else:
            rect.topleft = pos
        if shadow:
            sh = font.render(msg, True, (0, 0, 0))
            self.screen.blit(sh, rect.move(2, 2))
        self.screen.blit(img, rect)

    def title_surface(self, msg):
        """Game-name art, built once: wide heavy capitals, a thick dark outline + solid 3D block (so it reads on ANY
        sky), a bright gold-to-orange face with a gloss band, and a soft warm glow behind."""
        if msg not in self._title_cache:
            font = self.f_title
            text = msg.upper()
            track = 3                                              # a little air between letters keeps them open
            glyphs = [font.render(ch, True, (255, 255, 255)) for ch in text]
            w = sum(g.get_width() for g in glyphs) + track * (len(glyphs) - 1)
            h = max(g.get_height() for g in glyphs)
            face = pygame.Surface((w, h), pygame.SRCALPHA)         # white letter shapes = the master silhouette
            x = 0
            for g in glyphs:
                face.blit(g, (x, 0))
                x += g.get_width() + track

            def tint(col):
                t = face.copy()
                t.fill((col[0], col[1], col[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
                return t

            pad, depth, ow = 30, 7, 4
            size = (w + pad * 2, h + pad * 2 + depth)
            surf = pygame.Surface(size, pygame.SRCALPHA)

            glow_src = pygame.Surface(size, pygame.SRCALPHA)       # soft warm glow
            warm = tint((255, 190, 70))
            for dx, dy in ((-8, 0), (8, 0), (0, -8), (0, 8), (0, 0)):
                glow_src.blit(warm, (pad + dx, pad + dy))
            small = pygame.transform.smoothscale(glow_src, (max(1, size[0] // 4), max(1, size[1] // 4)))
            glow = pygame.transform.smoothscale(small, size)
            glow.set_alpha(150)
            surf.blit(glow, (0, 0))

            ink, block = tint((24, 10, 64)), tint((96, 34, 120))
            ring = [(math.cos(i * math.tau / 16) * ow, math.sin(i * math.tau / 16) * ow) for i in range(16)]
            for dy in range(0, depth + 1, 2):                      # dark outline round the face AND the 3D block
                for ox, oy in ring:
                    surf.blit(ink, (pad + ox, pad + dy + oy))
            for ox, oy in ring:
                surf.blit(ink, (pad + ox, pad + depth + oy))
            for dy in range(depth, 0, -1):                         # solid block under the letters
                surf.blit(block, (pad, pad + dy))

            grad = pygame.Surface((w, h))                          # gold on top, hot orange at the bottom
            for yy in range(h):
                f = yy / max(1, h - 1)
                col = (lerpc((255, 252, 196), (255, 210, 56), f / 0.55) if f < 0.55
                       else lerpc((255, 210, 56), (255, 116, 30), (f - 0.55) / 0.45))
                pygame.draw.line(grad, col, (0, yy), (w, yy))
            fg = face.copy()
            fg.blit(grad, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            gloss = pygame.Surface((w, h), pygame.SRCALPHA)        # glassy highlight on the upper half of the letters
            pygame.draw.rect(gloss, (255, 255, 255, 85), (0, 0, w, int(h * 0.42)))
            gloss.blit(face, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            fg.blit(gloss, (0, 0))
            surf.blit(fg, (pad, pad))

            mask = pygame.Surface(size, pygame.SRCALPHA)
            mask.blit(face, (pad, pad))
            self._title_cache[msg] = (surf, mask)
        return self._title_cache[msg]

    def draw_title(self, msg, y):
        base, mask = self.title_surface(msg)
        if base.get_width() > W - 30:                              # long names shrink to fit the screen
            f = (W - 30) / base.get_width()
            size = (int(base.get_width() * f), int(base.get_height() * f))
            base, mask = pygame.transform.smoothscale(base, size), pygame.transform.smoothscale(mask, size)
        surf = base.copy()
        w, h = surf.get_size()
        sx = (self.tick * 5) % (w + 260) - 130                     # a shine sweeps across the letters
        shine = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(shine, (255, 255, 255, 190), [(sx, 0), (sx + 40, 0), (sx + 10, h), (sx - 30, h)])
        shine.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(shine, (0, 0))
        cy = y + math.sin(self.tick * 0.05) * 4                    # gentle bob - no rotation, so edges stay crisp
        self.screen.blit(surf, surf.get_rect(center=(W // 2, cy)))
        for i, (fx, dy) in enumerate(((-0.40, -34), (0.42, -28), (-0.18, 46), (0.30, 42))):   # twinkling sparkles
            r = 3 + 9 * abs(math.sin(self.tick * 0.07 + i * 1.7))
            sx_, sy_ = W // 2 + fx * w, cy + dy
            q = r * 0.25
            pygame.draw.polygon(self.screen, (255, 250, 215), [(sx_, sy_ - r), (sx_ + q, sy_ - q), (sx_ + r, sy_), (sx_ + q, sy_ + q),
                                                              (sx_, sy_ + r), (sx_ - q, sy_ + q), (sx_ - r, sy_), (sx_ - q, sy_ - q)])

    def panel(self, rect, alpha=150):
        r = pygame.Rect(rect)
        surf = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(surf, (10, 8, 30, alpha), surf.get_rect(), border_radius=16)
        pygame.draw.rect(surf, (120, 170, 240, 220), surf.get_rect(), 2, border_radius=16)
        self.screen.blit(surf, r.topleft)

    def coin_icon(self, x, y, r=9):
        pygame.draw.circle(self.screen, (255, 214, 50), (x, y), r)
        pygame.draw.circle(self.screen, (150, 105, 10), (x, y), r, 2)
        pygame.draw.line(self.screen, (255, 250, 200), (x - r // 3, y - r // 2), (x - r // 3, y + r // 4), 2)

    def draw_wallet(self):
        label = str(self.coins)
        wd = self.f_btn.size(label)[0] if hasattr(self.f_btn, "size") else 40
        self.panel((W - wd - 64, 8, wd + 54, 36), 170)
        self.coin_icon(W - wd - 46, 26)
        self.text(self.f_btn, label, (W - wd - 30, 14), (255, 232, 130))
        dl = str(self.diamonds)
        dw = self.f_btn.size(dl)[0]
        self.panel((W - dw - 64, 48, dw + 54, 36), 170)
        self.diamond_icon(W - dw - 46, 66)
        self.text(self.f_btn, dl, (W - dw - 30, 54), (150, 235, 255))

    def diamond_icon(self, x, y, r=10):
        pts = [(x, y - r), (x + r * 0.85, y - r * 0.25), (x, y + r), (x - r * 0.85, y - r * 0.25)]
        pygame.draw.polygon(self.screen, (110, 220, 255), pts)
        pygame.draw.polygon(self.screen, (190, 245, 255), [(x, y - r), (x + r * 0.85, y - r * 0.25), (x, y - r * 0.25)])
        pygame.draw.line(self.screen, (60, 150, 200), (x - r * 0.85, y - r * 0.25), (x + r * 0.85, y - r * 0.25), 1)
        pygame.draw.line(self.screen, (60, 150, 200), (x, y - r * 0.25), (x, y + r), 1)
        pygame.draw.polygon(self.screen, OUTLINE, pts, 2)

    def draw_item_icon(self, kind, cx, cy, k=1.0):
        s = self.screen
        if kind == "rocket":
            pygame.draw.polygon(s, (255, 150, 40), [(cx - 5 * k, cy + 8 * k), (cx + 5 * k, cy + 8 * k), (cx, cy + 20 * k)])
            pygame.draw.polygon(s, (230, 60, 60), [(cx - 9 * k, cy + 6 * k), (cx - 4 * k, cy - 4 * k), (cx - 4 * k, cy + 8 * k)])
            pygame.draw.polygon(s, (230, 60, 60), [(cx + 9 * k, cy + 6 * k), (cx + 4 * k, cy - 4 * k), (cx + 4 * k, cy + 8 * k)])
            pygame.draw.ellipse(s, (240, 244, 250), (cx - 6 * k, cy - 18 * k, 12 * k, 28 * k))
            pygame.draw.ellipse(s, OUTLINE, (cx - 6 * k, cy - 18 * k, 12 * k, 28 * k), 2)
            pygame.draw.circle(s, (90, 180, 255), (cx, cy - 6 * k), 3 * k)
        elif kind == "boots":
            pts = [(cx - 10 * k, cy + 14 * k), (cx + 10 * k, cy + 8 * k), (cx - 10 * k, cy + 2 * k), (cx + 10 * k, cy - 4 * k)]
            pygame.draw.lines(s, (200, 200, 210), False, pts, max(2, int(3 * k)))
            pygame.draw.rect(s, (220, 60, 60), (cx - 12 * k, cy - 12 * k, 24 * k, 7 * k), border_radius=3)
            pygame.draw.rect(s, OUTLINE, (cx - 12 * k, cy - 12 * k, 24 * k, 7 * k), 2, border_radius=3)
        elif kind == "magnet":
            pts = [(cx + math.cos(a / 8 * math.pi + math.pi) * 12 * k, cy + 2 * k - math.sin(a / 8 * math.pi + math.pi) * 12 * k)
                   for a in range(9)]
            pygame.draw.lines(s, (220, 40, 50), False, [(cx - 12 * k, cy - 12 * k), (cx - 12 * k, cy + 2 * k)] + pts +
                              [(cx + 12 * k, cy + 2 * k), (cx + 12 * k, cy - 12 * k)], max(3, int(6 * k)))
            pygame.draw.line(s, (240, 240, 245), (cx - 12 * k, cy - 14 * k), (cx - 12 * k, cy - 8 * k), max(3, int(6 * k)))
            pygame.draw.line(s, (240, 240, 245), (cx + 12 * k, cy - 14 * k), (cx + 12 * k, cy - 8 * k), max(3, int(6 * k)))
        elif kind == "revive":
            pygame.draw.circle(s, (255, 90, 130), (cx - 6 * k, cy - 5 * k), 8 * k)
            pygame.draw.circle(s, (255, 90, 130), (cx + 6 * k, cy - 5 * k), 8 * k)
            pygame.draw.polygon(s, (255, 90, 130), [(cx - 13 * k, cy - 1 * k), (cx + 13 * k, cy - 1 * k), (cx, cy + 15 * k)])
            pygame.draw.line(s, (255, 255, 255), (cx, cy - 6 * k), (cx, cy + 6 * k), max(2, int(3 * k)))
            pygame.draw.line(s, (255, 255, 255), (cx - 5 * k, cy), (cx + 5 * k, cy), max(2, int(3 * k)))
        elif kind == "shield":
            pts = [(cx - 13 * k, cy - 15 * k), (cx + 13 * k, cy - 15 * k), (cx + 13 * k, cy + 2 * k),
                   (cx, cy + 18 * k), (cx - 13 * k, cy + 2 * k)]
            pygame.draw.polygon(s, (70, 150, 235), pts)
            pygame.draw.polygon(s, (170, 225, 255), [(cx - 8 * k, cy - 10 * k), (cx + 8 * k, cy - 10 * k),
                                                     (cx + 8 * k, cy + 1 * k), (cx, cy + 11 * k), (cx - 8 * k, cy + 1 * k)])
            pygame.draw.line(s, (255, 255, 255), (cx, cy - 10 * k), (cx, cy + 11 * k), max(1, int(2 * k)))
            pygame.draw.polygon(s, OUTLINE, pts, 2)
        elif kind == "double":
            pygame.draw.circle(s, (255, 214, 50), (int(cx), int(cy)), int(14 * k))
            pygame.draw.circle(s, (150, 105, 10), (int(cx), int(cy)), int(14 * k), 2)
            pygame.draw.line(s, (150, 105, 10), (cx - 7 * k, cy - 6 * k), (cx + 1 * k, cy + 6 * k), max(2, int(3 * k)))
            pygame.draw.line(s, (150, 105, 10), (cx + 1 * k, cy - 6 * k), (cx - 7 * k, cy + 6 * k), max(2, int(3 * k)))
            pygame.draw.line(s, (150, 105, 10), (cx + 3 * k, cy - 2 * k), (cx + 10 * k, cy - 2 * k), max(2, int(3 * k)))
            pygame.draw.line(s, (150, 105, 10), (cx + 10 * k, cy - 2 * k), (cx + 3 * k, cy + 6 * k), max(2, int(3 * k)))
            pygame.draw.line(s, (150, 105, 10), (cx + 3 * k, cy + 6 * k), (cx + 11 * k, cy + 6 * k), max(2, int(3 * k)))
        elif kind == "mega":
            self.draw_item_icon("rocket", cx - 4 * k, cy, k)
            for j in range(3):                                    # three gold chevrons = three biomes
                yy = cy + (8 - j * 9) * k
                pygame.draw.lines(s, (255, 214, 60), False, [(cx + 8 * k, yy + 4 * k), (cx + 14 * k, yy - 2 * k),
                                                             (cx + 20 * k, yy + 4 * k)], max(2, int(3 * k)))
        elif kind == "totem":
            gold = (240, 200, 70)
            for ax in (-17, 11):
                pygame.draw.rect(s, gold, (cx + ax * k, cy - 4 * k, 6 * k, 14 * k))
                pygame.draw.rect(s, OUTLINE, (cx + ax * k, cy - 4 * k, 6 * k, 14 * k), 2)
            pygame.draw.rect(s, gold, (cx - 11 * k, cy - 6 * k, 22 * k, 24 * k))
            pygame.draw.rect(s, OUTLINE, (cx - 11 * k, cy - 6 * k, 22 * k, 24 * k), 2)
            pygame.draw.rect(s, gold, (cx - 13 * k, cy - 20 * k, 26 * k, 15 * k))
            pygame.draw.rect(s, OUTLINE, (cx - 13 * k, cy - 20 * k, 26 * k, 15 * k), 2)
            pygame.draw.rect(s, OUTLINE, (cx - 7 * k, cy - 15 * k, 4 * k, 4 * k))
            pygame.draw.rect(s, OUTLINE, (cx + 3 * k, cy - 15 * k, 4 * k, 4 * k))
            pygame.draw.polygon(s, (60, 200, 90), [(cx, cy - 2 * k), (cx + 5 * k, cy + 4 * k), (cx, cy + 10 * k), (cx - 5 * k, cy + 4 * k)])

    # ---- Abyss Ocean: a Kraken lurking in the deep
    def draw_kraken(self, L):
        t = self.tick
        cx = W * 0.62 + math.sin(t * 0.008) * 46
        cy = 250 + math.sin(t * 0.017) * 14
        skin, dark, glow = (126, 34, 96), (66, 14, 56), (255, 226, 90)
        for i in range(8):                                                   # eight swaying tentacles
            bx = cx + (i - 3.5) * 15
            pts = []
            for j in range(15):
                f = j / 14
                pts.append((bx + (i - 3.5) * f * 34 + math.sin(t * 0.04 + i * 0.9 + f * 5.0) * 26 * f,
                            cy + 54 + f * 215 + math.sin(t * 0.03 + i) * 8 * f))
            for j, (px, py) in enumerate(pts):
                pygame.draw.circle(L, dark + (235,), (int(px), int(py)), int(13 * (1 - j / 15)) + 5)
            for j, (px, py) in enumerate(pts):
                r = int(13 * (1 - j / 15)) + 3
                pygame.draw.circle(L, skin + (235,), (int(px), int(py)), r)
                if j % 2 == 1 and j < 13:
                    pygame.draw.circle(L, (255, 170, 190, 220), (int(px), int(py + r * 0.4)), max(1, r // 4))
        pygame.draw.ellipse(L, dark + (240,), (cx - 58, cy - 92, 116, 150))
        pygame.draw.ellipse(L, skin + (240,), (cx - 54, cy - 88, 108, 142))
        pygame.draw.ellipse(L, (176, 66, 130, 200), (cx - 36, cy - 80, 40, 60))
        for dx, dy, r in ((-28, -40, 6), (20, -58, 5), (32, -22, 7), (-8, -66, 4), (-34, -8, 5)):
            pygame.draw.circle(L, dark + (200,), (int(cx + dx), int(cy + dy)), r)
        for sg in (-1, 1):
            ex = cx + sg * 26
            pygame.draw.circle(L, glow + (60,), (int(ex), int(cy + 6)), 28)
            pygame.draw.ellipse(L, (255, 244, 170), (ex - 12, cy - 5, 24, 22))
            pygame.draw.ellipse(L, (20, 8, 24), (ex - 3, cy - 4, 6, 20))
            pygame.draw.line(L, dark, (cx + sg * 42, cy - 14), (cx + sg * 12, cy - 3), 5)
        pygame.draw.polygon(L, (60, 16, 50), [(cx - 9, cy + 28), (cx + 9, cy + 28), (cx, cy + 46)])

    # ---- Cherry Blossom: sakura flowers that open and close on the branches
    def draw_sakura_flower(self, L, x, y, r, bloom, rot=0.0):
        r = r * (0.3 + 0.7 * bloom)
        for j in range(5):
            a = rot + j * 1.2566
            px, py = x + math.cos(a) * r * 0.62, y + math.sin(a) * r * 0.62
            pygame.draw.circle(L, (255, 184, 210, 245), (int(px), int(py)), max(2, int(r * 0.52)))
            pygame.draw.circle(L, (255, 232, 240, 255), (int(px), int(py)), max(1, int(r * 0.26)))
        pygame.draw.circle(L, (222, 84, 130, 255), (int(x), int(y)), max(2, int(r * 0.2)))
        if bloom > 0.4:
            for j in range(5):
                a = rot + 0.6 + j * 1.2566
                ex, ey = x + math.cos(a) * r * 0.5, y + math.sin(a) * r * 0.5
                pygame.draw.line(L, (255, 214, 110), (x, y), (ex, ey), 1)
                pygame.draw.circle(L, (255, 214, 110), (int(ex), int(ey)), 1)

    def draw_sakura(self, L):
        t, sy = self.tick, self.scroll
        tx = W - 47
        for b in range(3):
            by = (sy * 0.25 + b * 300) % (H + 300) - 150
            ex, ey = tx - 215 + b * 26, by - 34 - b * 6
            pygame.draw.line(L, (96, 62, 50), (tx, by + 34), (ex, ey), 9)
            mx, my = (tx + ex) / 2, (by + 34 + ey) / 2
            pygame.draw.line(L, (96, 62, 50), (mx, my), (mx + 12, my + 52), 5)
            spots = [(tx + (ex - tx) * (i + 1) / 8 + math.sin(i * 2.3 + b) * 8,
                      by + 34 + (ey - by - 34) * (i + 1) / 8 + (-14 if i % 2 else 12)) for i in range(8)]
            spots += [(mx + 12, my + 52), (mx + 2, my + 40)]
            for i, (fx, fy) in enumerate(spots):
                bloom = 0.5 + 0.5 * math.sin(t * 0.025 + b * 2.1 + i * 0.8)
                self.draw_sakura_flower(L, fx, fy, 12 + (i % 3) * 3, bloom, i * 0.7 + t * 0.002)

    # ---- Stormlands: forked lightning bolts
    def draw_lightning(self, L, n, ph):
        if ph > 5 and (ph // 3) % 2 == 0:                                    # strobe flicker
            return
        rng = random.Random(n * 7919 + 13)
        fade = 1 - ph / 16
        x, y = rng.randint(70, W - 70), -10
        pts = [(x, y)]
        for _ in range(rng.randint(10, 13)):
            x += rng.randint(-34, 34)
            y += rng.randint(34, 58)
            pts.append((x, y))
        for w, col in ((12, (170, 180, 255, int(90 * fade))), (6, (215, 225, 255, int(170 * fade))),
                       (3, (255, 255, 255, int(255 * fade)))):
            pygame.draw.lines(L, col, False, pts, w)
        for k in rng.sample(range(2, len(pts) - 1), 2):                      # forks
            fx, fy = pts[k]
            d = rng.choice((-1, 1))
            sub = [(fx, fy)]
            for _ in range(3):
                fx += d * rng.randint(14, 30)
                fy += rng.randint(20, 36)
                sub.append((fx, fy))
            pygame.draw.lines(L, (230, 235, 255, int(200 * fade)), False, sub, 2)
        pygame.draw.circle(L, (220, 230, 255, int(120 * fade)), (int(pts[-1][0]), int(pts[-1][1])), 22)

    # ---- pets: one per biome, they follow you up
    def draw_pet(self, kind, x, y, face, t):
        s = self.screen
        f = 1 if face >= 0 else -1
        bob = math.sin(t * 0.15) * 2
        x, y = int(x), int(y + bob)

        def ell(cx, cy, w, h, col, edge=True):
            r = pygame.Rect(0, 0, int(w), int(h))
            r.center = (x + int(f * cx), y + int(cy))
            pygame.draw.ellipse(s, col, r)
            if edge:
                pygame.draw.ellipse(s, OUTLINE, r, 2)

        def tri(pts, col):
            q = [(x + f * a, y + b) for a, b in pts]
            pygame.draw.polygon(s, col, q)
            pygame.draw.polygon(s, OUTLINE, q, 2)

        def dot(cx, cy, r, col=OUTLINE):
            pygame.draw.circle(s, col, (x + int(f * cx), y + int(cy)), r)

        if kind in ("fox", "fennec"):
            col, cream = ((240, 130, 40), (255, 240, 220)) if kind == "fox" else ((236, 202, 146), (255, 248, 232))
            eh = 12 if kind == "fox" else 22
            ell(-18, 2, 22, 10, col)
            ell(-26, 2, 8, 7, cream if kind == "fox" else col)
            ell(-4, 12, 8, 6, col)
            ell(8, 12, 8, 6, col)
            ell(0, 4, 28, 17, col)
            ell(2, 8, 14, 8, cream, False)
            tri([(6, -10), (9, -12 - eh), (15, -11)], col)
            tri([(14, -10), (19, -10 - eh), (21, -8)], col)
            ell(11, -5, 19, 15, col)
            tri([(17, -6), (27, -2), (17, 1)], cream)
            dot(27, -2, 2)
            dot(13, -8, 2)
        elif kind == "duck":
            yel, org = (255, 224, 70), (255, 140, 40)
            tri([(-12, 2), (-22, -4), (-12, 8)], yel)
            ell(-3, 16, 8, 4, org, False)
            ell(5, 16, 8, 4, org, False)
            ell(0, 5, 30, 20, yel)
            ell(-3, 6, 14, 9, (240, 190, 40))
            ell(10, -9, 17, 16, yel)
            tri([(17, -9), (27, -6), (17, -3)], org)
            dot(12, -11, 2)
        elif kind == "parrot":
            tri([(-2, 12), (-9, 30), (3, 30)], (240, 200, 50))
            ell(0, 3, 18, 26, (220, 50, 50))
            ell(-3, 5, 10, 18, (60, 120, 230))
            dot(6, -12, 9, (220, 50, 50))
            pygame.draw.circle(s, OUTLINE, (x + f * 6, y - 12), 9, 2)
            tri([(11, -14), (19, -10), (11, -6)], (250, 220, 120))
            dot(7, -14, 3, (255, 255, 255))
            dot(8, -14, 1)
        elif kind == "penguin":
            ell(-4, 16, 9, 4, (255, 150, 40), False)
            ell(5, 16, 9, 4, (255, 150, 40), False)
            ell(0, 3, 24, 30, (40, 44, 70))
            ell(2, 6, 13, 20, (250, 250, 255), False)
            ell(-9, 4, 6, 15, (30, 34, 58))
            tri([(8, -8), (17, -5), (8, -2)], (255, 160, 40))
            dot(6, -10, 3, (255, 255, 255))
            dot(7, -10, 1)
        elif kind == "flame":
            tri([(-13, 10), (-7, -8), (0, -26 + bob * 2), (7, -8), (13, 10)], (255, 110, 30))
            tri([(-7, 10), (-3, -2), (1, -14), (5, -2), (7, 10)], (255, 220, 90))
            dot(-2, 2, 2)
            dot(5, 2, 2)
            if t % 10 < 5:
                dot(-12, -14, 2, (255, 200, 80))
                dot(12, -8, 2, (255, 200, 80))
        elif kind == "jelly":
            for i in range(-2, 3):
                pygame.draw.line(s, (255, 130, 220), (x + i * 5, y + 4),
                                 (x + i * 5 + int(math.sin(t * 0.2 + i) * 4), y + 20), 2)
            ell(0, -2, 28, 22, (255, 150, 230))
            ell(-5, -6, 10, 8, (255, 210, 245), False)
            dot(-4, 0, 2)
            dot(5, 0, 2)
        elif kind == "dino":
            g = (110, 200, 110)
            tri([(-12, 4), (-26, 8), (-12, 12)], g)
            ell(-4, 14, 8, 6, g)
            ell(7, 14, 8, 6, g)
            ell(0, 4, 28, 18, g)
            for sx in (-8, -1, 6):
                tri([(sx - 3, -3), (sx, -10), (sx + 3, -3)], (255, 150, 60))
            ell(11, -9, 18, 15, g)
            tri([(4, -15), (8, -22), (13, -16), (17, -22), (20, -14)], (255, 255, 245))
            dot(15, -10, 2)
        elif kind == "thunder":
            c = (214, 220, 240)
            ell(-7, 0, 20, 14, c)
            ell(7, -3, 22, 16, c)
            ell(0, 3, 30, 12, c)
            dot(-3, 0, 2)
            dot(6, 0, 2)
            pygame.draw.polygon(s, (255, 235, 70), [(x + f * 0, y + 9), (x + f * 7, y + 9), (x + f * 3, y + 17),
                                                    (x + f * 9, y + 17), (x - f * 2, y + 30), (x + f * 0, y + 21),
                                                    (x - f * 5, y + 21)])
        elif kind == "star":
            for i in (3, 2, 1):
                pygame.draw.circle(s, (255, 236, 150), (x - f * (8 * i + 8), y + 2 * i), 4 - i + 1)
            pts = []
            for j in range(10):
                a = t * 0.05 + j * math.pi / 5 - math.pi / 2
                r = 15 if j % 2 == 0 else 7
                pts.append((x + math.cos(a) * r, y + math.sin(a) * r))
            pygame.draw.polygon(s, (255, 224, 80), pts)
            pygame.draw.polygon(s, OUTLINE, pts, 2)
            dot(-3, -1, 2)
            dot(4, -1, 2)
        elif kind == "bunny":
            ell(5, -22, 6, 18, (255, 226, 236))
            ell(11, -22, 6, 18, (255, 226, 236))
            ell(5, -22, 2, 12, (255, 160, 190), False)
            ell(11, -22, 2, 12, (255, 160, 190), False)
            ell(0, 5, 26, 20, (255, 226, 236))
            dot(-13, 6, 5, (255, 255, 255))
            ell(9, -6, 17, 15, (255, 226, 236))
            dot(15, -5, 2, (255, 120, 160))
            dot(11, -8, 2)
            dot(-3, -22, 3, (255, 150, 190))
        elif kind == "gorilla":
            dk = (66, 60, 78)
            ell(0, 6, 28, 24, dk)
            ell(1, 9, 15, 13, (96, 90, 108), False)
            ell(9, 14, 8, 14, dk)
            ell(-8, 14, 8, 14, dk)
            ell(8, -8, 19, 17, dk)
            ell(11, -6, 11, 10, (156, 134, 124), False)
            dot(11, -9, 2)
            dot(16, -9, 2)
            tri([(2, -16), (4, -24), (8, -17), (10, -25), (14, -17)], (244, 200, 74))
        elif kind == "imp":
            tri([(-8, 0), (-26, -12), (-22, 10)], (255, 255, 255))
            tri([(8, 0), (26, -12), (22, 10)], (60, 20, 40))
            ell(0, 3, 22, 22, (236, 205, 240))
            tri([(-5, -7), (-9, -18), (-1, -9)], (200, 40, 50))
            tri([(5, -7), (9, -18), (1, -9)], (200, 40, 50))
            pygame.draw.ellipse(s, (255, 230, 90), (x - 9, y - 22, 18, 6), 2)
            dot(-4, 1, 2)
            dot(4, 1, 2)
            pygame.draw.line(s, (200, 40, 50), (x - f * 10, y + 12), (x - f * 20, y + 18), 2)
        elif kind == "fairy":
            wf = abs(math.sin(t * 0.4)) * 4
            ell(-8, -2, 10 + wf, 22, (190, 240, 255))
            ell(8, -2, 10 + wf, 22, (190, 240, 255))
            ell(0, 5, 9, 17, (255, 190, 240))
            dot(0, -7, 6, (255, 228, 205))
            pygame.draw.circle(s, OUTLINE, (x, y - 7), 6, 2)
            dot(0, -13, 3, (255, 240, 120))
            if t % 14 < 7:
                dot(-14, 12, 2, (255, 240, 130))
                dot(12, 16, 1, (255, 240, 130))
        elif kind == "blob":
            for sg in (-1, 1):
                pygame.draw.line(s, (30, 90, 30), (x + sg * 6, y - 8), (x + sg * 11, y - 20), 2)
                pygame.draw.circle(s, (255, 90, 160), (x + sg * 11, y - 20), 3)
            ell(0, 4, 28, 24, (110, 226, 110))
            ell(-5, -2, 10, 8, (180, 255, 180), False)
            dot(3, 1, 7, (255, 255, 255))
            dot(4, 1, 3)
            pygame.draw.line(s, OUTLINE, (x + f * 0, y + 11), (x + f * 8, y + 11), 2)
        elif kind == "mammoth":
            ice, shade = (230, 240, 252), (190, 206, 236)
            ell(-4, 15, 8, 8, shade)
            ell(7, 15, 8, 8, shade)
            ell(0, 4, 30, 22, ice)
            ell(9, -4, 20, 18, ice)
            ell(3, -5, 10, 13, shade)
            pygame.draw.lines(s, OUTLINE, False, [(x + f * 17, y - 1), (x + f * 24, y + 8), (x + f * 20, y + 15)], 7)
            pygame.draw.lines(s, shade, False, [(x + f * 17, y - 1), (x + f * 24, y + 8), (x + f * 20, y + 15)], 4)
            tri([(14, 3), (22, 6), (15, 8)], (252, 246, 222))
            dot(12, -6, 2)

    def draw_hud(self, bg, name):
        strip = pygame.Surface((W, 56), pygame.SRCALPHA)
        strip.fill((8, 8, 28, 175))
        self.screen.blit(strip, (0, 0))
        pygame.draw.line(self.screen, (120, 200, 255), (0, 56), (W, 56), 2)
        for bx_ in (W // 2 - 8, W // 2 + 3):                 # pause button
            pygame.draw.rect(self.screen, (255, 255, 255), (bx_, 14, 5, 20), border_radius=2)
        self.text(self.f_mid, str(int(self.score)), (12, 2), (255, 255, 255))
        self.text(self.f_small, f"{int(self.altitude())} m  -  {name}", (14, 34), (200, 225, 255), shadow=False)
        self.text(self.f_small, f"best {self.best}", (W - 96, 6), (200, 225, 255), shadow=False)
        self.coin_icon(W - 90, 40, 8)
        self.text(self.f_small, f"+{self.run_coins}  ({self.coins})", (W - 76, 31), (255, 232, 130), shadow=False)

    def draw_hotbar(self):
        slots = [("rocket", "1", self.rocket > 0), ("boots", "2", self.boots > 0),
                 ("magnet", "3", self.magnet > 0), ("shield", "4", self.shield > 0),
                 ("double", "5", self.double > 0), ("mega", "6", False), ("totem", "", False)]
        for i, (key, hint, active) in enumerate(slots):
            r = pygame.Rect(10 + i * 56, H - 58, 48, 48)
            pygame.draw.rect(self.screen, (12, 10, 36), r, border_radius=8)
            pygame.draw.rect(self.screen, (120, 255, 150) if active else (120, 170, 240), r, 2, border_radius=8)
            self.draw_item_icon(key, r.centerx, r.centery - 2, 0.8)
            n = self.inv[key]
            self.text(self.f_tiny, f"x{n}", (r.right - 20, r.bottom - 16), (255, 232, 130) if n else (150, 150, 170), shadow=False)
            if hint:
                self.text(self.f_tiny, hint, (r.x + 5, r.y + 2), (255, 255, 255), shadow=False)
        status = []
        if self.boots > 0:
            status.append((f"boots x{self.boots}", (120, 255, 150)))
        if self.magnet > 0:
            status.append((f"magnet {self.magnet // FPS + 1}s", (255, 150, 160)))
        if self.shield > 0:
            status.append((f"shield {self.shield // FPS + 1}s", (150, 220, 255)))
        if self.double > 0:
            status.append((f"x2 coins {self.double // FPS + 1}s", (255, 232, 130)))
        for i, (msg, col) in enumerate(status):                 # active boosts, stacked above the hotbar
            self.text(self.f_small, msg, (12, H - 80 - i * 20), col)

    # ------------------------------------------------------------ new monsters, bosses & helpers
    @staticmethod
    def seg_dist(px, py, ax, ay, bx, by):
        dx, dy = bx - ax, by - ay
        ln = dx * dx + dy * dy
        if ln == 0:
            return math.hypot(px - ax, py - ay)
        t = clamp(((px - ax) * dx + (py - ay) * dy) / ln, 0, 1)
        return math.hypot(px - (ax + dx * t), py - (ay + dy * t))

    def text_fit(self, font, msg, center, color, max_w=W - 16, shadow=True):
        """Draw centered text, shrinking it if needed so it always fits the window."""
        img = font.render(msg, True, color)
        sh = font.render(msg, True, (0, 0, 0))
        if img.get_width() > max_w:
            f = max_w / img.get_width()
            size = (max(1, int(img.get_width() * f)), max(1, int(img.get_height() * f)))
            img = pygame.transform.smoothscale(img, size)
            sh = pygame.transform.smoothscale(sh, size)
        r = img.get_rect(center=center)
        if shadow:
            self.screen.blit(sh, r.move(2, 2))
        self.screen.blit(img, r)

    # ---- Volcano: a lava dragon patrols the sky
    def draw_lava_dragon(self, L):
        t = self.tick
        cyc = W + 440
        u = (t * 1.6) % (2 * cyc)
        if u < cyc:
            x0, f = -220 + u, 1
        else:
            x0, f = W + 220 - (u - cyc), -1
        y0 = 200 + math.sin(t * 0.021) * 55 + math.sin(t * 0.05) * 6
        flap = math.sin(t * 0.14)
        body, belly, edge, fire = (150, 32, 24), (250, 150, 60), (52, 10, 10), (255, 150, 40)
        segs = [(x0 - f * i * 17, y0 + math.sin(t * 0.09 - i * 0.55) * (5 + i * 1.4) + i * i * 0.35) for i in range(15)]
        pygame.draw.circle(L, (255, 110, 40, 46), (int(segs[0][0]), int(segs[0][1])), 70)

        def wing(bx, by, sc, col):
            up = (50 + flap * 26) * sc
            pts = [(bx, by), (bx + f * 4, by - up * 0.8), (bx - f * 30 * sc, by - up), (bx - f * 36 * sc, by - up * 0.6),
                   (bx - f * 62 * sc, by - up * 0.6), (bx - f * 54 * sc, by - up * 0.22), (bx - f * 76 * sc, by - up * 0.1),
                   (bx - f * 40 * sc, by + 8)]
            pygame.draw.polygon(L, col, pts)
            pygame.draw.polygon(L, fire, pts, 2)
            for q in pts[2:-1:2]:
                pygame.draw.line(L, fire, (bx, by), q, 1)

        bx, by = segs[3][0], segs[3][1] - 8
        wing(bx + f * 8, by, 0.8, (84, 16, 18))                      # far wing
        for i in range(len(segs) - 1, 0, -1):                        # tail -> neck
            sx, sy_ = segs[i]
            r = max(4, int(17 - i * 1.0))
            pygame.draw.circle(L, edge, (int(sx), int(sy_)), r + 2)
            pygame.draw.circle(L, body, (int(sx), int(sy_)), r)
            pygame.draw.circle(L, belly, (int(sx), int(sy_ + r * 0.4)), max(2, int(r * 0.5)))
            if i % 2 == 1:
                pygame.draw.polygon(L, fire, [(sx - 4, sy_ - r + 2), (sx + 4, sy_ - r + 2), (sx, sy_ - r - 9)])
            if i in (4, 9):                                          # little legs
                pygame.draw.line(L, edge, (sx, sy_ + r - 2), (sx + f * 4, sy_ + r + 12), 4)
        tx, ty = segs[-1]                                            # flaming tail tip
        fl = 6 + (t // 4) % 3 * 3
        pygame.draw.polygon(L, fire, [(tx - f * 2, ty - 6), (tx - f * (14 + fl), ty), (tx - f * 2, ty + 6)])
        pygame.draw.polygon(L, (255, 230, 120), [(tx - f * 2, ty - 3), (tx - f * (8 + fl // 2), ty), (tx - f * 2, ty + 3)])
        wing(bx, by, 1.0, (130, 26, 24))                             # near wing
        hx, hy = segs[0]
        roar = (t % 420) < 100
        jaw = 11 if roar else 4 + int(abs(math.sin(t * 0.06)) * 3)
        for hs in (-1, 1):                                           # horns
            pygame.draw.polygon(L, (230, 210, 170), [(hx - f * 6, hy - 14 + hs * 2), (hx - f * 28, hy - 26 + hs * 5), (hx - f * 8, hy - 8)])
        pygame.draw.ellipse(L, edge, (hx - 22, hy - 19, 48, 32))
        pygame.draw.ellipse(L, body, (hx - 20, hy - 17, 44, 28))
        snout = [(hx + f * 14, hy - 12), (hx + f * 40, hy - 5), (hx + f * 40, hy + 2), (hx + f * 14, hy + 4)]
        pygame.draw.polygon(L, body, snout)
        pygame.draw.polygon(L, edge, snout, 2)
        lower = [(hx + f * 8, hy + 2), (hx + f * 38, hy + 4 + jaw), (hx + f * 8, hy + 10 + jaw)]
        pygame.draw.polygon(L, (110, 22, 22), lower)
        pygame.draw.polygon(L, edge, lower, 2)
        for q in range(3):
            pygame.draw.polygon(L, (255, 252, 235), [(hx + f * (20 + q * 7), hy + 3), (hx + f * (23 + q * 7), hy + 3), (hx + f * (21 + q * 7), hy + 9)])
        pygame.draw.circle(L, (255, 200, 60, 120), (int(hx + f * 8), int(hy - 8)), 9)
        pygame.draw.circle(L, (255, 240, 90), (int(hx + f * 8), int(hy - 8)), 4)
        pygame.draw.line(L, (20, 6, 6), (hx + f * 8, hy - 12), (hx + f * 8, hy - 4), 2)
        pygame.draw.circle(L, edge, (int(hx + f * 36), int(hy - 3)), 2)
        if roar:                                                     # fire breath
            for j in range(9):
                fxp = hx + f * (42 + j * 16 + (t % 5) * 2)
                fyp = hy + 2 + jaw * 0.6 + math.sin(t * 0.4 + j) * 4 + j * 1.2
                pygame.draw.circle(L, (255, max(60, 210 - j * 18), 30, max(40, 235 - j * 24)), (int(fxp), int(fyp)), 5 + j * 2)

    # ---- Jungle: tree trunks, giant leaves, butterflies, a swinging monkey and mist
    def draw_jungle(self, L):
        t, sy = self.tick, self.scroll
        for j, tx in enumerate((46, 176, 318, 436)):                 # background trunks with moss rings
            tw = 22 + (j % 2) * 8
            pygame.draw.rect(L, (28, 66, 44), (tx - tw // 2, 0, tw, H))
            pygame.draw.rect(L, (42, 92, 58), (tx - tw // 2, 0, 5, H))
            for r in range(5):
                ry = (sy * 0.2 + r * 170 + j * 53) % (H + 80) - 40
                pygame.draw.ellipse(L, (62, 132, 68), (tx - tw // 2 - 3, ry, tw + 6, 10))
                if (r + j) % 3 == 0:                                 # a shelf mushroom
                    pygame.draw.ellipse(L, (255, 150, 60), (tx + tw // 2 - 4, ry + 16, 18, 8))
                    pygame.draw.ellipse(L, (170, 80, 30), (tx + tw // 2 - 4, ry + 16, 18, 8), 1)
        for j in range(5):                                           # big monstera leaves from both edges
            inw = 1 if j % 2 == 0 else -1
            lx = 0 if inw > 0 else W
            ly = (sy * 0.35 + j * 190) % (H + 200) - 100
            tilt = -inw * 0.35 + math.sin(t * 0.025 + j) * 0.06
            ct, st_ = math.cos(tilt), math.sin(tilt)
            pts = []
            for q in range(20):
                a = q / 20 * 2 * math.pi
                x, y = math.cos(a) * 54, math.sin(a) * 20
                pts.append((lx + inw * (46 + x * ct) - y * st_, ly + inw * x * st_ + y * ct))
            pygame.draw.polygon(L, (30, 118, 58), pts)
            pygame.draw.polygon(L, (16, 70, 36), pts, 2)
            tipx, tipy = lx + inw * (46 + 54 * ct), ly + inw * 54 * st_
            pygame.draw.line(L, (90, 190, 100), (lx, ly), (tipx, tipy), 2)
            for q in (0.35, 0.6, 0.85):
                bx, by = lx + (tipx - lx) * q, ly + (tipy - ly) * q
                pygame.draw.line(L, (60, 150, 78), (bx, by), (bx + inw * 10, by - 12), 1)
                pygame.draw.line(L, (60, 150, 78), (bx, by), (bx + inw * 10, by + 12), 1)
        ax, vl = int(W * 0.55), 190                                  # swinging monkey
        a = 0.55 * math.sin(t * 0.025)
        mx, my = ax + vl * math.sin(a), vl * math.cos(a)
        face = 1 if math.cos(t * 0.025) > 0 else -1
        pygame.draw.line(L, (40, 110, 50), (ax, 0), (mx, my), 4)
        fur, face_c = (126, 82, 46), (230, 192, 150)
        tail = [(mx - face * 8, my + 28), (mx - face * 20, my + 38), (mx - face * 26, my + 26), (mx - face * 18, my + 18)]
        pygame.draw.lines(L, fur, False, tail, 4)
        pygame.draw.line(L, fur, (mx - 7, my + 12), (mx, my + 2), 4)
        pygame.draw.line(L, fur, (mx + 7, my + 12), (mx, my + 2), 4)
        pygame.draw.ellipse(L, fur, (mx - 10, my + 8, 20, 26))
        pygame.draw.ellipse(L, face_c, (mx - 6, my + 14, 12, 16))
        pygame.draw.line(L, fur, (mx - 8, my + 32), (mx - 12, my + 44), 4)
        pygame.draw.line(L, fur, (mx + 8, my + 32), (mx + 12, my + 44), 4)
        pygame.draw.circle(L, fur, (int(mx), int(my + 4)), 10)
        for ex in (-10, 10):
            pygame.draw.circle(L, face_c, (int(mx + ex), int(my + 3)), 4)
        pygame.draw.ellipse(L, face_c, (mx - 7, my + 2, 14, 11))
        pygame.draw.circle(L, (20, 16, 16), (int(mx - 3 + face), int(my + 4)), 1)
        pygame.draw.circle(L, (20, 16, 16), (int(mx + 3 + face), int(my + 4)), 1)
        for j, col in enumerate(((255, 170, 40), (120, 200, 255), (255, 120, 200), (255, 240, 90))):   # butterflies
            bx = (j * 130 + t * (0.5 + j * 0.2)) % (W + 60) - 30
            by = (150 + j * 150 + math.sin(t * 0.05 + j) * 30 + sy * 0.15) % (H + 60) - 30
            wv = 2 + abs(math.sin(t * 0.3 + j)) * 6
            pygame.draw.ellipse(L, col, (bx - wv, by - 5, wv, 8))
            pygame.draw.ellipse(L, col, (bx, by - 5, wv, 8))
            pygame.draw.line(L, (40, 30, 30), (bx, by - 4), (bx, by + 4), 2)
        for j in range(3):                                           # drifting mist
            mxp = (j * 190 + t * (0.15 + j * 0.05)) % (W + 300) - 150
            pygame.draw.ellipse(L, (200, 255, 220, 26), (mxp, H - 230 + j * 44, 300, 40))

    # ---- Cosmic: a huge black hole with a glowing, swirling accretion disk
    def draw_black_hole(self, L):
        t, sy = self.tick, self.scroll
        S = 1.55
        cx = 310 + math.sin(t * 0.006) * 22
        cy = 290 + (sy - 9 * SEG * 10) * 0.08
        ca, sa = math.cos(-0.32), math.sin(-0.32)

        def ep(rx, ry, a0=0.0, a1=2 * math.pi, n=48):
            out = []
            for i in range(n + 1):
                a = a0 + (a1 - a0) * i / n
                x, y = math.cos(a) * rx * S, math.sin(a) * ry * S
                out.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
            return out

        icx, icy = int(cx), int(cy)
        pygame.draw.circle(L, (120, 70, 220, 26), (icx, icy), int(170 * S))
        pygame.draw.circle(L, (255, 140, 60, 32), (icx, icy), int(112 * S))
        bands = ((130, 32, (140, 60, 210, 90)), (108, 26, (226, 90, 130, 130)),
                 (88, 21, (255, 150, 60, 175)), (68, 16, (255, 214, 130, 220)))
        for rx, ry, col in bands:                                    # glowing disk
            pygame.draw.polygon(L, col, ep(rx, ry))
        pygame.draw.circle(L, (0, 0, 0, 255), (icx, icy), int(31 * S))   # the hole itself
        pygame.draw.circle(L, (255, 170, 90, 150), (icx, icy), int(37 * S), 4)   # lensing ring
        pygame.draw.circle(L, (255, 234, 180, 240), (icx, icy), int(32 * S), 2)
        for rx, ry, col in bands[1:]:                                # front half of the disk passes over the hole
            pygame.draw.lines(L, col[:3] + (255,), False, ep(rx, ry, 0.0, math.pi), 6)
        for i in range(34):                                          # swirling matter
            a = t * (0.02 + (i % 4) * 0.008) + i * 0.97
            rx = (62 + (i % 6) * 13) * S
            ry = rx * 0.24
            x, y = math.cos(a) * rx, math.sin(a) * ry
            pygame.draw.circle(L, (255, 240, 200, 235), (int(cx + x * ca - y * sa), int(cy + x * sa + y * ca)),
                               2 + (i % 3 == 0))

    # ---- Cosmic: a few tumbling asteroids drift past
    def draw_asteroids(self, L):
        t, sy = self.tick, self.scroll
        if not hasattr(self, "_asts"):
            rng = random.Random(7)
            self._asts = []
            for i in range(6):
                n = 9
                self._asts.append(dict(
                    x=rng.uniform(0, W + 160), y=rng.uniform(0, H + 160),
                    vx=-rng.uniform(0.3, 0.9), vy=rng.uniform(0.15, 0.5),
                    r=rng.uniform(16, 34), rs=rng.choice((-1, 1)) * rng.uniform(0.006, 0.02), ph=rng.uniform(0, 6.28),
                    shape=[(2 * math.pi * j / n, rng.uniform(0.72, 1.12)) for j in range(n)],
                    cr=[(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0.12, 0.2)) for _ in range(3)]))
        for a in self._asts:
            x = (a["x"] + t * a["vx"]) % (W + 160) - 80
            y = (a["y"] + t * a["vy"] + sy * 0.12) % (H + 160) - 80
            ang = a["ph"] + t * a["rs"]
            r = a["r"]
            pts = [(x + math.cos(ang + th) * r * m, y + math.sin(ang + th) * r * m) for th, m in a["shape"]]
            pygame.draw.polygon(L, (96, 84, 90), pts)
            lit = [(x + (px - x) * 0.62 - r * 0.12, y + (py - y) * 0.62 - r * 0.12) for px, py in pts]
            pygame.draw.polygon(L, (146, 130, 126), lit)
            pygame.draw.polygon(L, (52, 44, 52), pts, 2)
            ca, sa = math.cos(ang), math.sin(ang)
            for ox, oy, cr in a["cr"]:
                qx, qy = (ox * ca - oy * sa) * r, (ox * sa + oy * ca) * r
                pygame.draw.circle(L, (74, 64, 70), (int(x + qx), int(y + qy)), max(2, int(cr * r)))
                pygame.draw.circle(L, (176, 160, 150), (int(x + qx - 1), int(y + qy - 1)), max(2, int(cr * r)), 1)

    # ---- Titan Temple: the Gorilla King lurking in the haze (swaying arms, glowing eyes, like the Kraken)
    def draw_gorilla(self, L):
        t = self.tick
        cx = W / 2 + math.sin(t * 0.007) * 34
        hy = 300 + math.sin(t * 0.016) * 12
        fur, hi, dk = (92, 64, 132), (146, 112, 190), (46, 30, 72)
        rim, gold, gold_dk = (214, 180, 255), (248, 204, 80), (150, 106, 30)
        pulse = 0.5 + 0.5 * math.sin(t * 0.08)
        icx = int(cx)
        for r, a in ((310, 20), (230, 28), (165, 38)):                    # golden aura
            pygame.draw.circle(L, (255, 196, 90, a), (icx, int(hy + 70)), r)

        fists = []
        for side in (-1, 1):                                              # long swaying arms
            sx, sy0 = cx + side * 150, hy + 76
            pts = []
            for j in range(12):
                f = j / 11
                pts.append((sx + side * (8 + f * 38) + math.sin(t * 0.02 + j * 0.45 + side) * 12 * f,
                            sy0 + f * 268 + math.sin(t * 0.017 + side) * 6 * f))
            for j, (px, py) in enumerate(pts):
                pygame.draw.circle(L, dk, (int(px), int(py)), int(46 - j * 1.5) + 3)
            for j, (px, py) in enumerate(pts):
                r = int(46 - j * 1.5)
                pygame.draw.circle(L, fur, (int(px), int(py)), r)
                pygame.draw.circle(L, hi, (int(px - side * r * 0.3), int(py - r * 0.1)), max(3, int(r * 0.45)))
            bx, by = pts[8]
            br = int(46 - 8 * 1.5) + 2
            pygame.draw.circle(L, gold, (int(bx), int(by)), br, 7)        # gold bracer
            pygame.draw.circle(L, gold_dk, (int(bx), int(by)), br, 2)
            fists.append((pts[-1][0], pts[-1][1], side))
        for fx, fy, side in fists:                                        # big knuckled fists
            pygame.draw.circle(L, dk, (int(fx), int(fy + 10)), 46)
            pygame.draw.circle(L, fur, (int(fx), int(fy + 10)), 42)
            pygame.draw.circle(L, hi, (int(fx - side * 10), int(fy + 2)), 18)
            for q in range(4):
                kx, ky = int(fx - 27 + q * 18), int(fy + 44)
                pygame.draw.circle(L, hi, (kx, ky), 9)
                pygame.draw.circle(L, dk, (kx, ky), 9, 2)

        pygame.draw.ellipse(L, dk, (cx - 172, hy + 6, 344, 330))          # torso
        pygame.draw.ellipse(L, fur, (cx - 166, hy + 12, 332, 320))
        pygame.draw.ellipse(L, hi, (cx - 150, hy + 24, 130, 120))
        for side in (-1, 1):                                              # shoulders + spiked gold pauldrons
            sxp = cx + side * 142
            pygame.draw.circle(L, dk, (int(sxp), int(hy + 76)), 64)
            pygame.draw.circle(L, fur, (int(sxp), int(hy + 76)), 59)
            pygame.draw.circle(L, hi, (int(sxp - side * 14), int(hy + 62)), 24)
            pad = [(sxp - 52, hy + 66), (sxp - 40, hy + 22), (sxp - 14, hy + 44), (sxp, hy + 6),
                   (sxp + 14, hy + 44), (sxp + 40, hy + 22), (sxp + 52, hy + 66)]
            pygame.draw.polygon(L, gold, pad)
            pygame.draw.polygon(L, gold_dk, pad, 3)
            pygame.draw.circle(L, lerpc((60, 200, 255), (170, 240, 255), pulse), (int(sxp), int(hy + 54)), 8)
        pygame.draw.ellipse(L, (118, 88, 156), (cx - 86, hy + 84, 172, 142))   # chest
        pygame.draw.ellipse(L, hi, (cx - 86, hy + 84, 172, 142), 2)
        pygame.draw.line(L, dk, (cx, hy + 98), (cx, hy + 206), 3)
        pygame.draw.circle(L, (255, 90, 120, int(40 + 70 * pulse)), (icx, int(hy + 134)), 38)
        pygame.draw.circle(L, gold, (icx, int(hy + 134)), 25)             # chest medallion
        pygame.draw.circle(L, gold_dk, (icx, int(hy + 134)), 25, 3)
        pygame.draw.circle(L, lerpc((200, 40, 80), (255, 150, 170), pulse), (icx, int(hy + 134)), 12)

        for j in range(11):                                               # spiky fur around the head
            a = math.pi * (1.06 + j * 0.088)
            ca, sa = math.cos(a), math.sin(a)
            bx, by = cx + ca * 60, hy - 6 + sa * 54
            ln = 30 + (j % 3) * 10 + math.sin(t * 0.05 + j) * 4
            tip = (bx + ca * ln + math.sin(t * 0.04 + j) * 5, by + sa * ln)
            pw = (-sa * 9, ca * 9)
            poly = [(bx + pw[0], by + pw[1]), tip, (bx - pw[0], by - pw[1])]
            pygame.draw.polygon(L, dk, poly)
            pygame.draw.polygon(L, rim, poly, 1)
        for side in (-1, 1):                                              # ears
            pygame.draw.circle(L, dk, (int(cx + side * 66), int(hy + 4)), 20)
            pygame.draw.circle(L, fur, (int(cx + side * 66), int(hy + 4)), 17)
            pygame.draw.circle(L, (170, 120, 160), (int(cx + side * 66), int(hy + 4)), 9)
        pygame.draw.ellipse(L, dk, (cx - 69, hy - 61, 138, 130))          # head
        pygame.draw.ellipse(L, fur, (cx - 65, hy - 57, 130, 122))
        pygame.draw.ellipse(L, hi, (cx - 52, hy - 50, 52, 34))
        pygame.draw.polygon(L, dk, [(cx - 60, hy - 24), (cx, hy - 6), (cx + 60, hy - 24),
                                    (cx + 54, hy - 38), (cx, hy - 26), (cx - 54, hy - 38)])   # heavy brow
        for sg in (-1, 1):                                                # glowing eyes
            ex, ey = cx + sg * 27, hy + 2
            pygame.draw.circle(L, (255, 170, 40, 70), (int(ex), int(ey)), 27)
            pygame.draw.ellipse(L, (255, 214 + int(30 * pulse), 90), (ex - 13, ey - 8, 26, 16))
            pygame.draw.ellipse(L, (30, 10, 20), (ex - 3, ey - 8, 6, 16))
            pygame.draw.circle(L, (255, 255, 235), (int(ex - sg * 5), int(ey - 3)), 2)
            pygame.draw.polygon(L, dk, [(ex + sg * 16, ey - 10), (ex - sg * 16, ey - 10), (ex - sg * 16, ey + 2)])
        pygame.draw.ellipse(L, (150, 118, 168), (cx - 42, hy + 10, 84, 56))   # muzzle
        for sg in (-1, 1):
            pygame.draw.ellipse(L, dk, (cx + sg * 9 - 4, hy + 20, 8, 6))
        roar = (t % 360) < 90
        jaw = 16 if roar else 5
        pygame.draw.ellipse(L, (120, 20, 40), (cx - 32, hy + 42, 64, 8 + jaw))        # mouth
        pygame.draw.ellipse(L, dk, (cx - 32, hy + 42, 64, 8 + jaw), 2)
        pygame.draw.ellipse(L, fur, (cx - 34, hy + 48 + jaw * 0.6, 68, 24))           # chin
        pygame.draw.ellipse(L, dk, (cx - 34, hy + 48 + jaw * 0.6, 68, 24), 2)
        for sg in (-1, 1):
            pygame.draw.polygon(L, (255, 252, 235), [(cx + sg * 22 - 5, hy + 44), (cx + sg * 22 + 5, hy + 44),
                                                     (cx + sg * 22, hy + 58)])        # upper fangs
            pygame.draw.polygon(L, (255, 252, 235), [(cx + sg * 30 - 4, hy + 50 + jaw * 0.7), (cx + sg * 30 + 4, hy + 50 + jaw * 0.7),
                                                     (cx + sg * 32, hy + 36 + jaw * 0.2)])   # lower tusks
        crown = [(cx - 44, hy - 44), (cx - 50, hy - 80), (cx - 26, hy - 62), (cx - 12, hy - 92), (cx, hy - 66),
                 (cx + 12, hy - 92), (cx + 26, hy - 62), (cx + 50, hy - 80), (cx + 44, hy - 44)]
        pygame.draw.polygon(L, gold, crown)
        pygame.draw.polygon(L, gold_dk, crown, 3)
        pygame.draw.rect(L, gold, (cx - 44, hy - 52, 88, 10))
        pygame.draw.rect(L, gold_dk, (cx - 44, hy - 52, 88, 10), 2)
        pygame.draw.circle(L, lerpc((60, 200, 255), (170, 240, 255), pulse), (icx, int(hy - 47)), 5)
        for sg in (-1, 1):
            pygame.draw.circle(L, (230, 50, 80), (int(cx + sg * 26), int(hy - 47)), 4)
        for j in range(6):                                                # golden runes orbiting the king
            a = t * 0.02 + j * 1.047
            rx, ry = cx + math.cos(a) * 235, hy + 100 + math.sin(a) * 70
            pygame.draw.circle(L, (255, 214, 100, 60), (int(rx), int(ry)), 13)
            pygame.draw.polygon(L, (255, 226, 130), [(rx, ry - 8), (rx + 5, ry), (rx, ry + 8), (rx - 5, ry)])

    # ---- Prehistoric: T-rex stomping along a distant ridge
    def draw_trex(self, L, x, y, k, t, face):
        def P(dx, dy):
            return (x + face * dx * k, y + dy * k)

        col, dark, belly, edge = (78, 156, 108), (40, 96, 74), (230, 212, 140), (20, 44, 36)
        fire = (255, 140, 52)
        sw = math.sin(t * 0.07) * 7                                         # tail sway
        jaw = 4 + 10 * (0.5 + 0.5 * math.sin(t * 0.06))                     # roaring jaw
        for ph, shade in ((math.pi, dark), (0.0, col)):                     # far leg, then near leg
            s_ = math.sin(t * 0.1 + ph) * 14
            hip, knee, ankle = P(6, -66), P(28 + s_ * 0.4, -38), P(8 + s_, -12)
            pygame.draw.lines(L, shade, False, [hip, knee, ankle], max(4, int(24 * k)))
            pygame.draw.circle(L, shade, (int(hip[0]), int(hip[1])), max(3, int(22 * k)))
            fx = 8 + s_
            foot = [P(fx - 12, -14), P(fx + 26, -12), P(fx + 40, 0), P(fx - 14, 0)]
            pygame.draw.polygon(L, shade, foot)
            pygame.draw.polygon(L, edge, foot, 2)
            pygame.draw.polygon(L, (250, 244, 220), [P(fx + 34, -6), P(fx + 46, 2), P(fx + 32, 2)])
        body = [P(-152, -30 + sw), P(-112, -58 + sw * 0.6), P(-62, -88), P(-10, -108), P(34, -118), P(54, -136),
                P(62, -166), P(100, -178), P(140, -164), P(148, -148), P(104, -144), P(78, -136), P(70, -104),
                P(56, -62), P(14, -46), P(-40, -50), P(-90, -44), P(-132, -24 + sw * 0.4)]
        pygame.draw.polygon(L, col, body)
        pygame.draw.polygon(L, belly, [P(70, -104), P(56, -62), P(14, -46), P(-40, -50), P(-10, -64), P(30, -74), P(58, -98)])
        backs = [(-110, -58), (-80, -76), (-50, -92), (-20, -104), (10, -112), (36, -120)]
        for bx, by in backs:                                                # tiger stripes + glowing spines
            pygame.draw.line(L, dark, P(bx, by + 2), P(bx + 8, by + 30), max(2, int(6 * k)))
            sp = [P(bx - 7, by + 5), P(bx + 7, by + 5), P(bx + 1, by - 16)]
            pygame.draw.polygon(L, fire, sp)
            pygame.draw.polygon(L, edge, sp, 2)
        pygame.draw.polygon(L, edge, body, 3)
        crest = [P(60, -166), P(70, -190), P(82, -172)]
        pygame.draw.polygon(L, fire, crest)
        pygame.draw.polygon(L, edge, crest, 2)
        pygame.draw.lines(L, col, False, [P(56, -98), P(74, -80), P(88, -88)], max(3, int(10 * k)))   # tiny arm
        pygame.draw.polygon(L, (250, 244, 220), [P(88, -92), P(98, -84), P(86, -82)])
        mouth = [P(78, -137), P(147, -148), P(143, -144 + jaw), P(86, -122 + jaw * 0.5)]
        pygame.draw.polygon(L, (170, 30, 44), mouth)
        for i in range(5):                                                   # upper teeth
            tx = 90 + i * 11
            ty = -137 - (tx - 78) * 0.16
            pygame.draw.polygon(L, (255, 252, 235), [P(tx, ty), P(tx + 6, ty - 1), P(tx + 3, ty + 9)])
        lower = [P(74, -130), P(143, -144 + jaw), P(136, -128 + jaw), P(90, -110 + jaw * 0.4), P(72, -106)]
        pygame.draw.polygon(L, col, lower)
        pygame.draw.polygon(L, edge, lower, 2)
        for i in range(4):                                                   # lower teeth
            tx = 94 + i * 12
            ly = -124 + jaw * 0.75 - (tx - 90) * 0.1
            pygame.draw.polygon(L, (255, 252, 235), [P(tx, ly), P(tx + 5, ly), P(tx + 2.5, ly - 8)])
        pygame.draw.circle(L, (255, 190, 60, 90), P(106, -160), max(4, int(14 * k)))      # glowing eye
        pygame.draw.circle(L, (255, 214, 60), P(106, -160), max(3, int(7 * k)))
        pygame.draw.line(L, (20, 10, 10), P(106, -167), P(106, -153), 2)
        pygame.draw.line(L, edge, P(92, -171), P(120, -159), max(2, int(5 * k)))
        pygame.draw.circle(L, edge, P(139, -158), max(1, int(2.5 * k)))
        if t % 360 < 70:                                                     # now and then he breathes fire
            for j in range(7):
                fxp = 150 + j * 15 + (t % 7)
                fyp = -138 + jaw * 0.5 + math.sin(t * 0.3 + j) * 4
                pygame.draw.circle(L, (255, 150 + j * 12, 40, max(30, 230 - j * 30)), P(fxp, fyp), max(3, int((6 + j * 2.5) * k)))

    def draw_trex_scene(self, L):
        t = self.tick
        pts = [(0, H + 10)] + [(x, H - 88 + math.sin(x * 0.02) * 10) for x in range(0, W + 16, 16)] + [(W, H + 10)]
        pygame.draw.polygon(L, (104, 78, 54), pts)
        pygame.draw.lines(L, (70, 52, 38), False, pts[1:-1], 3)
        x = W / 2 + math.sin(t * 0.005) * 130
        face = 1 if math.cos(t * 0.005) > 0 else -1
        fy = H - 88 + math.sin(x * 0.02) * 10 + 4
        self.draw_trex(L, x, fy, 0.8, t, face)

    # ---- Alien Planet: UFO with an alien pilot
    def draw_alien_ufo(self, s, x, y, k, t):
        y += math.sin(t * 0.1) * 3
        pygame.draw.circle(s, (150, 240, 215), (int(x), int(y - 8 * k)), int(24 * k))             # dome
        pygame.draw.circle(s, (60, 120, 110), (int(x), int(y - 8 * k)), int(24 * k), 2)
        pygame.draw.ellipse(s, (96, 220, 96), (x - 11 * k, y - 28 * k, 22 * k, 26 * k))           # alien head
        pygame.draw.ellipse(s, (30, 90, 30), (x - 11 * k, y - 28 * k, 22 * k, 26 * k), 2)
        for sg in (-1, 1):
            pygame.draw.ellipse(s, (10, 10, 20), (x + sg * 6 * k - 4 * k, y - 18 * k, 8 * k, 11 * k))
            pygame.draw.line(s, (30, 90, 30), (x + sg * 5 * k, y - 28 * k), (x + sg * 12 * k, y - 38 * k), 2)
            pygame.draw.circle(s, (255, 90, 140), (int(x + sg * 12 * k), int(y - 38 * k)), max(2, int(3 * k)))
        saucer = (x - 50 * k, y - 6 * k, 100 * k, 28 * k)
        pygame.draw.ellipse(s, (150, 160, 186), saucer)
        pygame.draw.ellipse(s, (60, 66, 92), saucer, 3)
        for i, dx in enumerate((-32, -16, 0, 16, 32)):
            on = (t // 8 + i) % 2 == 0
            pygame.draw.circle(s, (255, 240, 110) if on else (200, 120, 60), (int(x + dx * k), int(y + 9 * k)), max(2, int(3 * k)))

    def update_alien(self, idx, p):
        D = self.diff()
        if idx != ALIEN_IDX:
            if self.ufo:
                self.ufo = None
                self.say("You escaped the alien!", 120)
            return
        if self.ufo is None and self.ufo_timer > 0:
            self.ufo_timer -= 1
            if self.ufo_timer in (600, 300, 180, 120, 60):
                self.play_sfx("warn")
            if self.ufo_timer == 0:
                self.ufo = {"x": W / 2, "y": -70.0, "cd": 70, "ph": 0, "w": 0, "tx": W / 2, "ty": H / 2}
                self.play_sfx("warn")
        u = self.ufo
        if not u:
            return
        pcx, pcy = p.x + p.W / 2, p.y + p.H / 2
        u["x"] += clamp(pcx - u["x"], -2.4, 2.4)
        u["y"] += (UFO_Y - u["y"]) * 0.06
        if u["ph"] == 0:
            if u["y"] > UFO_Y - 20:
                u["cd"] -= 1
            if u["cd"] <= 0:
                u["ph"], u["w"] = 1, 0
        elif u["ph"] == 1:                                    # charging - aim follows you, then locks
            u["w"] += 1
            if u["w"] < 36:
                u["tx"], u["ty"] = pcx, pcy
            if u["w"] >= 50:
                u["ph"], u["w"] = 2, 0
                self.play_sfx("boost")
        else:                                                  # firing
            u["w"] += 1
            ex, ey = u["x"], u["y"] + 16 * UFO_K
            bx, by = self.beam_end((ex, ey), (u["tx"], u["ty"]))
            if self.i_frames <= 0 and self.seg_dist(pcx, pcy, ex, ey, bx, by) < 17:
                self.die("alien")
                return
            if u["w"] >= 14:
                u["ph"] = 0
                u["cd"] = int(random.randint(70, 110) * D["boss"])

    # ---- Tundra: Ice King Behemoth Mammoth
    def boss_len(self):
        """Meters of climbing needed to beat the Ice King - this is his health, set by difficulty."""
        return self.diff()["blen"]

    def boss_end(self):
        return self.boss_alt0 + self.boss_len()

    def boss_hp(self):
        return clamp(1 - (self.altitude() - self.boss_alt0) / self.boss_len(), 0.0, 1.0)

    def boss_eyes(self, b):
        return [(b["x"] - 24 * BOSS_K, b["y"] - 14 * BOSS_K), (b["x"] + 24 * BOSS_K, b["y"] - 14 * BOSS_K)]

    def spawn_boss(self, sfx=True):
        self.boss = {"x": W / 2, "y": -140.0, "t": 0, "ph": 0, "cd": 110, "kind": None, "w": 0, "wmax": 0,
                     "tgt": (W / 2, H / 2), "dying": 0, "rage": False, "cracks": self.make_cracks()}
        self.say(f"The Ice King awakens! Climb {self.boss_len()} m to defeat him!", 260)
        if sfx:
            self.play_sfx("warn")

    # ---- the 10 s calm: black fade, boss theme builds up, then the beat DROPS and the Ice King slams in
    def boss_theme_ok(self):
        return os.path.exists(BOSS_MUSIC)

    def begin_boss_intro(self, black=True):
        """black=True: Alien Planet -> Tundra. The screen fades to black, boss_fight.mp3 starts 1.0 s later (its drop is
        at ~8.98 s), so the Ice King arrives exactly 10 s after the biome change, ON the drop.
        black=False: restart of the build-up after a revive (no fade, the theme starts at once -> ~9 s)."""
        now = pygame.time.get_ticks()
        lead = (BOSS_COOLDOWN_MS - BOSS_DROP_MS) if black else 0
        it = {"t0": now, "started": False, "drop_at": now + lead + BOSS_DROP_MS + BOSS_SYNC_MS}
        self.intro = it
        song = self.boss_theme_ok()
        if black:
            self.enter_fly()
            self.start_dip(0, 700, 350, 900)
            if song:
                self.music_cross(BOSS_MUSIC, BOSS_VOL, lead - 100, 600, now + lead, intro=it)
        elif song:
            self.current_music = None
            self.play_music(BOSS_MUSIC, BOSS_VOL)
            t = pygame.time.get_ticks()
            it["started"], it["drop_at"] = True, t + BOSS_DROP_MS + BOSS_SYNC_MS

    def update_intro(self):
        it = self.intro
        if it and pygame.time.get_ticks() >= it["drop_at"]:
            self.drop_boss()

    def drop_boss(self):
        self.intro = None
        self.boss_alt0 = self.altitude()          # the cooldown climb is free - his health starts from here
        self.spawn_boss(sfx=False)                # the music IS the sound effect
        self.flash, self.shake = 16, 30
        self.ring(W / 2, 140, 20, 24, 42, (200, 240, 255), 7)       # the Ice King slams in
        self.ring(W / 2, 260, 10, 18, 36, (150, 215, 255), 5)
        for _ in range(55):                                          # ice shards rain from the sky
            x_ = random.uniform(0, W)
            self.bfx.append([x_, random.uniform(-60, 40), random.uniform(-0.6, 0.6), random.uniform(2.5, 6.5),
                             random.randint(45, 80), 80, random.uniform(4, 8), random.choice(ICE_COLS), 0.08])

    def on_boss_defeated(self):
        """Boss theme fades out, screen dips to black, the normal background music fades back in."""
        now = pygame.time.get_ticks()
        self.start_dip(1100, 900, 450, 1100)
        self.fly_exit_at = now + 2100            # screen is fully black here: slabs return
        if self.current_music == BOSS_MUSIC:
            self.music_cross(GAME_MUSIC, 0.5, 2000, 1800, now + 2000)

    def resume_music(self):
        """Music after a revive: back into whatever part of the Ice King sequence we were in."""
        if self.intro:
            self.begin_boss_intro(black=False)
        elif self.boss and not self.boss["dying"] and self.boss_theme_ok():
            self.play_music(BOSS_MUSIC, BOSS_VOL, start=BOSS_DROP_MS / 1000.0)
        else:
            self.play_music(GAME_MUSIC)

    def start_dip(self, delay_ms, in_ms, hold_ms, out_ms):
        """Screen fades to black (in_ms), stays black (hold_ms), fades back out (out_ms). You can't be hurt meanwhile."""
        self.dip = {"t0": pygame.time.get_ticks() + delay_ms, "in": in_ms, "hold": hold_ms, "out": out_ms}
        self.i_frames = max(self.i_frames, int((delay_ms + in_ms + hold_ms + out_ms) * FPS / 1000) + 1)

    def dip_alpha(self):
        d = self.dip
        if not d:
            return 0.0
        t = pygame.time.get_ticks() - d["t0"]
        if t < 0:
            return 0.0
        if t < d["in"]:
            a = t / d["in"]
        elif t < d["in"] + d["hold"]:
            a = 1.0
        elif t < d["in"] + d["hold"] + d["out"]:
            a = 1.0 - (t - d["in"] - d["hold"]) / d["out"]
        else:
            self.dip = None
            return 0.0
        return a * a * (3 - 2 * a)                 # smoothstep

    def draw_fx(self):
        """Last thing drawn each frame: build-up pulse, drop flash, black dips and the drop shake."""
        st = self.state
        it = self.intro
        if it and st == "play":                      # the closer the drop, the faster the pulsing frame
            left = max(0.0, (it["drop_at"] - pygame.time.get_ticks()) / 1000.0)
            k = clamp(1 - left / 5.0, 0.0, 1.0)
            if k > 0:
                a = int(120 * k * (0.55 + 0.45 * math.sin(self.tick * (0.12 + 0.25 * k))))
                self.veil.fill((0, 0, 0, 0))
                pygame.draw.rect(self.veil, (150, 215, 255, max(0, a)), (0, 0, W, H), 12 + int(18 * k))
                self.screen.blit(self.veil, (0, 0))
        if self.flash > 0:
            self.veil.fill((235, 248, 255, int(220 * (self.flash / 16) ** 2)))
            self.screen.blit(self.veil, (0, 0))
            self.flash -= 1
        if st != "play":
            self.dip = None
        a = self.dip_alpha()
        if a > 0:
            self.black.set_alpha(int(255 * a))
            self.screen.blit(self.black, (0, 0))
        if self.shake > 0:
            mag = int(1 + self.shake * 0.35)
            snap = self.screen.copy()
            self.screen.blit(snap, (random.randint(-mag, mag), random.randint(-mag, mag)))
            self.shake -= 1

    def update_boss(self, p):
        b = self.boss
        if not b:
            return
        D = self.diff()
        b["t"] += 1
        if b["dying"]:
            b["dying"] += 1
            b["y"] += 0.6 + b["dying"] * 0.04
            if b["dying"] > 120:
                self.boss = None
            return
        if self.altitude() >= self.boss_end():                       # you climbed far enough - he is beaten
            b["dying"] = 1
            self.boss_dead = True
            self.shots = []
            bonus = max(1, round(150 * D["reward"]))
            self.coins += bonus
            self.run_coins += bonus
            self.diamonds += 1
            self.run_diamonds += 1
            self.save()
            self.say(f"ICE KING DEFEATED!  +1 diamond (= {DIAMOND_VALUE} coins)  +{bonus} coins", 300)
            self.play_sfx("totem")
            self.on_boss_defeated()
            return
        hp = self.boss_hp()
        if b["kind"] != "eyes":                       # he holds still while his eye lasers charge and fire
            b["ph"] += 1
            b["x"] = W / 2 + math.sin(b["ph"] * 0.013) * 110
            b["y"] += (BOSS_Y + math.sin(b["ph"] * 0.03) * 8 - b["y"]) * (0.16 if b["t"] < 40 else 0.05)
        pcx, pcy = p.x + p.W / 2, p.y + p.H / 2
        if b["kind"] is None:
            if b["y"] > BOSS_Y - 30:
                b["cd"] -= 1
            if b["cd"] <= 0:
                b["kind"] = random.choice(("horns", "eyes", "snow"))
                b["w"] = 0
                b["wmax"] = {"horns": 28, "eyes": 50, "snow": 30}[b["kind"]]
                b["tgt"] = (pcx, pcy)
            return
        b["w"] += 1
        kind, w, wm = b["kind"], b["w"], b["wmax"]
        mx, my = b["x"], b["y"] + 36 * BOSS_K
        if kind == "eyes":
            if wm <= w < wm + 24 and self.i_frames <= 0:
                for ex, ey in self.boss_eyes(b):
                    bx, by = self.beam_end((ex, ey), b["tgt"])
                    if self.seg_dist(pcx, pcy, ex, ey, bx, by) < 17:
                        self.die("boss")
                        return
            done = w >= wm + 24
        else:
            if w == wm:
                if kind == "horns":
                    base = math.atan2(pcy - my, pcx - mx)
                    for off, ox in ((-0.32, -60), (0.0, 0), (0.32, 60)):
                        a = base + off
                        self.shots.append({"kind": "horn", "x": mx + ox * BOSS_K, "y": my, "vx": math.cos(a) * 5.2,
                                           "vy": math.sin(a) * 5.2, "g": 0.0, "r": 10, "life": 300})
                else:
                    for _ in range(5):
                        self.shots.append({"kind": "snow", "x": mx, "y": my, "vx": random.uniform(-3.6, 3.6),
                                           "vy": random.uniform(-1.5, 1.5), "g": 0.12, "r": 13, "life": 300})
                self.play_sfx("boost")
            done = w >= wm + 10
        if done:
            b["kind"] = None
            b["cd"] = int(random.randint(70, 110) * D["boss"] * (0.65 + 0.35 * hp))

    # ------------------------------------------------------------ Ice King effects
    def make_cracks(self):
        out = []
        for _ in range(9):
            px, py = random.uniform(-52, 52), random.uniform(-52, 36)
            pts = [(px, py)]
            for _ in range(3):
                px += random.uniform(-14, 14)
                py += random.uniform(6, 16)
                pts.append((px, py))
            out.append(pts)
        return out

    def fx_burst(self, x, y, n, speed, cols, life=(25, 55), size=(2, 5), grav=0.0):
        for _ in range(n):
            a = random.uniform(0, 6.2832)
            sp = random.uniform(0.35, 1.0) * speed
            lf = random.randint(*life)
            self.bfx.append([x, y, math.cos(a) * sp, math.sin(a) * sp, lf, lf, random.uniform(*size),
                             random.choice(cols), grav])

    def ring(self, x, y, r0, dr, life, col, width=4):
        self.rings.append([x, y, r0, dr, life, life, col, width])

    def update_bfx(self):
        b = self.boss
        k = BOSS_K
        if b:
            cx, cy = b["x"], b["y"]
            if b["dying"]:
                d = b["dying"]
                if d == 1:                                           # the big finale
                    self.fx_burst(cx, cy + 50 * k, 70, 9, ICE_COLS + ((255, 232, 130),), (40, 80), (3, 8), 0.05)
                    for i in range(3):
                        self.ring(cx, cy + 50 * k, 10 + i * 8, 14 + i * 5, 50, (200, 240, 255) if i != 1 else (255, 232, 130), 6)
                    self.shake = max(self.shake, 40)
                    self.flash = max(self.flash, 14)
                elif d % 4 == 0 and d < 100:
                    px, py = cx + random.uniform(-90, 90) * k, cy + random.uniform(0, 100) * k
                    self.fx_burst(px, py, 16, 5, ICE_COLS + ((255, 232, 130),), (25, 50), (2, 6), 0.1)
                    self.ring(px, py, 6, 5, 22, (190, 235, 255), 3)
                    self.shake = max(self.shake, 8)
            else:
                if random.random() < 0.6:                            # drifting frost
                    self.bfx.append([cx + random.uniform(-100, 100) * k, cy + random.uniform(-10, 110) * k,
                                     random.uniform(-0.3, 0.3), random.uniform(0.3, 1.1), 55, 55,
                                     random.uniform(2, 4.5), random.choice(ICE_COLS), 0.0])
                if b["rage"] and random.random() < 0.5:              # rage embers rising off him
                    self.bfx.append([cx + random.uniform(-90, 90) * k, cy + random.uniform(20, 110) * k,
                                     random.uniform(-0.4, 0.4), random.uniform(-1.6, -0.6), 40, 40,
                                     random.uniform(2, 4), random.choice(((255, 90, 110), (255, 150, 90), (255, 60, 90))), 0.0])
                if not b["rage"] and self.boss_hp() < 0.4 and b["y"] > BOSS_Y - 30:
                    b["rage"] = True                                 # below 40% health he goes berserk (visual only)
                    self.say("THE ICE KING IS ENRAGED!", 150)
                    for i in range(3):
                        self.ring(cx, cy + 40 * k, 10 + i * 6, 16 + i * 4, 40, (255, 90, 120), 5)
                    self.fx_burst(cx, cy + 40 * k, 45, 7, ((255, 90, 120), (255, 160, 190), (255, 255, 255)), (30, 60), (2, 6))
                    self.shake = max(self.shake, 24)
                    self.flash = max(self.flash, 8)
                kind, w, wm = b["kind"], b["w"], max(1, b["wmax"])
                mx, my = cx, cy + 36 * k
                if kind in ("horns", "snow"):
                    if w < wm:                                       # energy gathers at his mouth
                        for _ in range(3):
                            a = random.uniform(0, 6.2832)
                            dd = random.uniform(70, 130)
                            x0, y0 = mx + math.cos(a) * dd, my + math.sin(a) * dd
                            self.bfx.append([x0, y0, (mx - x0) / 14, (my - y0) / 14, 14, 14, 3,
                                             (225, 248, 255), 0.0])
                    elif w == wm:                                    # release!
                        self.ring(mx, my, 10, 7, 22, (225, 248, 255), 4)
                        self.fx_burst(mx, my, 24, 6, ICE_COLS, (20, 40), (2, 5))
                        self.shake = max(self.shake, 5)
                elif kind == "eyes":
                    eyes = self.boss_eyes(b)
                    if w < wm:                                       # eyes charge up
                        for ex, ey in eyes:
                            for _ in range(2):
                                a = random.uniform(0, 6.2832)
                                dd = random.uniform(30, 70)
                                x0, y0 = ex + math.cos(a) * dd, ey + math.sin(a) * dd
                                self.bfx.append([x0, y0, (ex - x0) / 12, (ey - y0) / 12, 12, 12, 2.5,
                                                 (255, 150, 150), 0.0])
                    elif w == wm:
                        for ex, ey in eyes:
                            self.ring(ex, ey, 6, 5, 20, (255, 90, 90), 4)
                            self.fx_burst(ex, ey, 16, 5, ((255, 120, 120), (255, 255, 255)), (15, 30), (2, 4))
                        self.shake = max(self.shake, 10)
                    if wm <= w < wm + 24:                            # sparks crackle along the lasers
                        self.shake = max(self.shake, 3)
                        for ex, ey in eyes:
                            bx, by = self.beam_end((ex, ey), b["tgt"])
                            n_ = math.hypot(bx - ex, by - ey) or 1.0
                            dd = random.uniform(40, 800)
                            self.bfx.append([ex + (bx - ex) / n_ * dd, ey + (by - ey) / n_ * dd,
                                             random.uniform(-1.5, 1.5), random.uniform(-1.5, 1.5), 14, 14,
                                             random.uniform(2, 3.5), random.choice(((255, 160, 160), (255, 255, 255))), 0.0])
        for q in self.bfx:
            q[0] += q[2]
            q[1] += q[3]
            q[3] += q[8]
            q[4] -= 1
        self.bfx = [q for q in self.bfx if q[4] > 0 and q[1] < H + 40][-450:]
        for r_ in self.rings:
            r_[2] += r_[3]
            r_[3] *= 0.94
            r_[4] -= 1
        self.rings = [r_ for r_ in self.rings if r_[4] > 0]

    def orbit_shards(self, b, front):
        """Ice crystals circling the Ice King: the far half is drawn behind him, the near half in front."""
        k, t = BOSS_K, self.tick
        v = self.veil
        cx, cy = b["x"], b["y"] + 45 * k
        rage = b["rage"]
        fill = (255, 150, 170, 235) if rage else (170, 235, 255, 235)
        edge = (170, 40, 90, 255) if rage else (60, 130, 200, 255)
        for i in range(8):
            ang = t * (0.035 if rage else 0.025) + i * 0.7854
            dep = math.sin(ang)
            if (dep >= 0) != front:
                continue
            sx, sy = cx + math.cos(ang) * 215, cy + dep * 58 - 20 * math.sin(t * 0.03 + i)
            sz = (10 + (i % 3) * 3) * (0.85 + 0.15 * dep)
            pts = [(sx, sy - sz * 1.6), (sx + sz * 0.7, sy), (sx, sy + sz * 1.6), (sx - sz * 0.7, sy)]
            pygame.draw.polygon(v, fill, pts)
            pygame.draw.polygon(v, edge, pts, 2)

    def draw_boss_aura(self, b):
        k, t = BOSS_K, self.tick
        rage = b["rage"]
        col = (255, 70, 110) if rage else (120, 215, 255)
        kind, w, wm = b["kind"], b["w"], max(1, b["wmax"])
        charge = clamp(w / wm, 0.0, 1.0) if kind else 0.0
        pulse = 0.75 + 0.25 * math.sin(t * (0.14 if rage else 0.08))
        cx, cy = int(b["x"]), int(b["y"] + 45 * k)
        v = self.veil
        v.fill((0, 0, 0, 0))
        for i in range(7, 0, -1):
            r = int((70 + i * 16) * k + 6 * math.sin(t * 0.05 + i))
            a = int((6 + (7 - i) * 3.5) * pulse * (1 + 0.8 * charge))
            pygame.draw.ellipse(v, (*col, min(120, a)), (cx - r, cy - int(r * 0.85), 2 * r, int(1.7 * r)))
        self.orbit_shards(b, False)
        self.screen.blit(v, (0, 0))

    def draw_boss_fx(self):
        """Front layer: eye/crown glow, near ice crystals, laser glow, frost frame, particles, rings, shot trails."""
        b = self.boss
        v = self.veil
        k, t = BOSS_K, self.tick
        v.fill((0, 0, 0, 0))
        if b and not b["dying"]:
            rage = b["rage"]
            kind, w, wm = b["kind"], b["w"], max(1, b["wmax"])
            heat = (1.0 if w >= wm else w / wm) if kind == "eyes" else 0.0
            hcol = lerpc((120, 222, 255), (255, 50, 50), max(heat, 0.8 if rage else 0.0))
            fl = 0.6 + 0.4 * math.sin(t * 0.2)
            for ex, ey in self.boss_eyes(b):
                for rr, aa in ((26, 24), (18, 44), (11, 70)):
                    pygame.draw.circle(v, (*hcol, min(200, int(aa * fl * (0.7 + heat)))), (int(ex), int(ey)),
                                       int(rr * k * (1 + 0.5 * heat)))
            gx, gy = int(b["x"]), int(b["y"] - 58 * k)
            gcol = (255, 90, 120)
            for rr, aa in ((22, 30), (14, 55), (8, 90)):
                pygame.draw.circle(v, (*gcol, int(aa * (0.6 + 0.4 * math.sin(t * 0.12)))), (gx, gy), int(rr * k))
            self.orbit_shards(b, True)
            if kind == "eyes" and w >= wm:                           # glow around the eye lasers
                for ex, ey in self.boss_eyes(b):
                    e_ = self.beam_end((ex, ey), b["tgt"])
                    pygame.draw.line(v, (255, 60, 60, 60), (ex, ey), e_, 38)
                    pygame.draw.line(v, (255, 140, 140, 110), (ex, ey), e_, 24)
            by_ = BOSS_CEIL                                            # the ice barrier you cannot cross
            bc_ = (255, 90, 120) if rage else (140, 225, 255)
            bp_ = 0.65 + 0.35 * math.sin(t * 0.1)
            pygame.draw.line(v, (*bc_, int(40 * bp_)), (0, by_), (W, by_), 14)
            pygame.draw.line(v, (*bc_, int(150 * bp_)), (0, by_), (W, by_), 3)
            for x0 in range(-int(t * 2) % 36 - 36, W, 36):             # drifting ice dashes
                pygame.draw.line(v, (255, 255, 255, int(200 * bp_)), (x0, by_), (x0 + 16, by_), 3)
            vc = (255, 70, 100) if rage else (150, 215, 255)       # frosty frame, pulses faster when enraged
            p_ = 0.6 + 0.4 * math.sin(t * (0.16 if rage else 0.06))
            for wd, aa in ((26, 10), (14, 20), (6, 34)):
                pygame.draw.rect(v, (*vc, int(aa * p_)), (0, 0, W, H), wd)
        for sh in self.shots:                                        # glowing trails behind every projectile
            col = (190, 225, 255) if sh["kind"] == "snow" else (150, 235, 255)
            tr = sh.get("tr", [])
            n = len(tr)
            for i, (tx, ty) in enumerate(tr):
                f = (i + 1) / n
                pygame.draw.circle(v, (*col, int(110 * f)), (int(tx), int(ty)), max(1, int(sh["r"] * f * 0.75)))
            pygame.draw.circle(v, (*col, 55), (int(sh["x"]), int(sh["y"])), int(sh["r"] * 2))
        for r_ in self.rings:
            f = r_[4] / r_[5]
            pygame.draw.circle(v, (*r_[6], int(220 * f)), (int(r_[0]), int(r_[1])), max(1, int(r_[2])),
                               max(1, int(r_[7] * (0.4 + 0.6 * f))))
        for x, y, vx, vy, life, ml, size, col, g in self.bfx:
            f = life / ml
            a = int(255 * min(1.0, f * 1.6))
            sz = max(1.0, size * (0.4 + 0.6 * f))
            if size >= 5.5:                                          # falling ice shards
                pts = [(x, y - sz * 1.5), (x + sz * 0.6, y), (x, y + sz * 1.5), (x - sz * 0.6, y)]
                pygame.draw.polygon(v, (*col, a), pts)
            else:
                if size >= 3:
                    pygame.draw.circle(v, (*col, a // 4), (int(x), int(y)), int(sz * 2.2))
                pygame.draw.circle(v, (*col, a), (int(x), int(y)), int(sz))
        self.screen.blit(v, (0, 0))

    def update_shots(self, p):
        pcx, pcy = p.x + p.W / 2, p.y + p.H / 2
        for sh in self.shots:
            sh["x"] += sh["vx"]
            sh["y"] += sh["vy"]
            sh["vy"] += sh["g"]
            sh["life"] -= 1
            tr = sh.setdefault("tr", [])
            tr.append((sh["x"], sh["y"]))
            if len(tr) > 12:
                tr.pop(0)
            if random.random() < 0.35:
                self.bfx.append([sh["x"], sh["y"], random.uniform(-0.5, 0.5), random.uniform(-0.2, 0.7), 22, 22,
                                 random.uniform(1.5, 3), random.choice(ICE_COLS), 0.0])
            if self.i_frames <= 0 and math.hypot(sh["x"] - pcx, sh["y"] - pcy) < sh["r"] + 16:
                self.die("boss")
                return
        self.shots = [sh for sh in self.shots if sh["life"] > 0 and -60 < sh["x"] < W + 60 and sh["y"] < H + 60]

    def beam_end(self, a, tgt):
        dx, dy = tgt[0] - a[0], tgt[1] - a[1]
        d = math.hypot(dx, dy) or 1.0
        return (a[0] + dx / d * 1500, a[1] + dy / d * 1500)

    def draw_beam(self, a, tgt, fire, col):
        e = self.beam_end(a, tgt)
        if fire:
            pygame.draw.line(self.screen, col, a, e, 14)
            pygame.draw.line(self.screen, (255, 255, 255), a, e, 5)
            pygame.draw.circle(self.screen, col, (int(a[0]), int(a[1])), 11)
        elif (self.tick // 3) % 2 == 0:
            pygame.draw.line(self.screen, col, a, e, 2)

    def draw_mammoth(self, b):
        s, k, t = self.screen, BOSS_K, self.tick
        x, y = b["x"], b["y"]
        if b["dying"]:
            x += random.randint(-4, 4)
            y += random.randint(-3, 3)
            if (b["dying"] // 4) % 2:
                return
        fur, fur2, edge = (206, 224, 242), (234, 244, 253), (92, 122, 168)
        pygame.draw.ellipse(s, fur, (x - 100 * k, y - 10 * k, 200 * k, 124 * k))
        pygame.draw.ellipse(s, edge, (x - 100 * k, y - 10 * k, 200 * k, 124 * k), 3)
        for ex in (-100, 54):                                                    # ears
            pygame.draw.ellipse(s, fur2, (x + ex * k, y - 48 * k, 46 * k, 66 * k))
            pygame.draw.ellipse(s, edge, (x + ex * k, y - 48 * k, 46 * k, 66 * k), 3)
            pygame.draw.ellipse(s, (170, 190, 228), (x + (ex + 10) * k, y - 36 * k, 26 * k, 40 * k))
        head = (x - 60 * k, y - 62 * k, 120 * k, 106 * k)
        pygame.draw.ellipse(s, fur2, head)
        pygame.draw.ellipse(s, edge, head, 3)
        crown = [(x - 46 * k, y - 50 * k), (x - 44 * k, y - 84 * k), (x - 26 * k, y - 62 * k), (x - 12 * k, y - 96 * k),
                 (x, y - 64 * k), (x + 12 * k, y - 96 * k), (x + 26 * k, y - 62 * k), (x + 44 * k, y - 84 * k),
                 (x + 46 * k, y - 50 * k)]
        pygame.draw.polygon(s, (150, 232, 255), crown)
        pygame.draw.polygon(s, (50, 120, 190), crown, 3)
        pygame.draw.circle(s, (255, 90, 120), (int(x), int(y - 58 * k)), int(5 * k))
        cr = b.get("cracks", [])                                       # he cracks as his health drops
        for pts in cr[:int((1 - self.boss_hp()) * len(cr) * 1.15)]:
            P = [(x + px * k, y + py * k) for px, py in pts]
            pygame.draw.lines(s, (40, 70, 120), False, P, 3)
            pygame.draw.lines(s, (150, 230, 255), False, P, 1)
        kind, w, wm = b["kind"], b["w"], max(1, b["wmax"])
        heat = 0.0
        if kind == "eyes":
            heat = 1.0 if w >= wm else w / wm
        ecol = lerpc((120, 222, 255), (255, 50, 50), max(heat, 0.75 if b.get("rage") else 0.0))
        for sg in (-1, 1):
            ex, ey = x + sg * 24 * k, y - 14 * k
            pygame.draw.ellipse(s, (30, 40, 70), (ex - 11 * k, ey - 9 * k, 22 * k, 18 * k))
            pygame.draw.circle(s, ecol, (int(ex), int(ey)), int(6.5 * k))
            pygame.draw.circle(s, (255, 255, 255), (int(ex - 2 * k), int(ey - 2 * k)), max(1, int(2 * k)))
            pygame.draw.line(s, (40, 60, 100), (ex + sg * 14 * k, ey - 14 * k), (ex - sg * 8 * k, ey - 6 * k), int(4 * k))
        pygame.draw.lines(s, edge, False, [(x, y + 2 * k), (x + 4 * k, y + 32 * k), (x - 6 * k, y + 58 * k), (x + 8 * k, y + 76 * k)],
                          int(22 * k))
        pygame.draw.lines(s, fur2, False, [(x, y + 2 * k), (x + 4 * k, y + 32 * k), (x - 6 * k, y + 58 * k), (x + 8 * k, y + 76 * k)],
                          int(16 * k))
        for sg in (-1, 1):                                                         # tusks
            tusk = [(x + sg * 24 * k, y + 14 * k), (x + sg * 46 * k, y + 52 * k), (x + sg * 80 * k, y + 48 * k),
                    (x + sg * 90 * k, y + 16 * k)]
            pygame.draw.lines(s, (120, 110, 90), False, tusk, int(11 * k))
            pygame.draw.lines(s, (252, 246, 222), False, tusk, int(7 * k))
        if kind == "horns":
            r = int((6 + 12 * w / wm) * k) if w < wm else 6
            for sg in (-1, 0, 1):
                pygame.draw.circle(s, (255, 255, 230), (int(x + sg * 60 * k), int(y + 36 * k)), r)
        elif kind == "snow" and w < wm:
            pygame.draw.circle(s, (255, 255, 255), (int(x), int(y + 36 * k)), int((6 + 14 * w / wm) * k))

    def draw_boss_back(self):
        b = self.boss
        if b and self.state in ("play", "paused", "over", "totem"):
            if not b["dying"]:
                self.draw_boss_aura(b)
            self.draw_mammoth(b)

    def draw_threats(self):
        s = self.screen
        u = self.ufo
        if u:
            ex, ey = u["x"], u["y"] + 16 * UFO_K
            if u["ph"] == 1:
                pygame.draw.circle(s, (255, 120, 160), (int(ex), int(ey)), int(4 + 12 * u["w"] / 50))
                self.draw_beam((ex, ey), (u["tx"], u["ty"]), False, (255, 90, 130))
            elif u["ph"] == 2:
                self.draw_beam((ex, ey), (u["tx"], u["ty"]), True, (255, 70, 120))
            self.draw_alien_ufo(s, u["x"], u["y"], UFO_K, self.tick)
        b = self.boss
        if b and not b["dying"] and b["kind"] == "eyes":
            fire = b["w"] >= b["wmax"]
            for ex, ey in self.boss_eyes(b):
                self.draw_beam((ex, ey), b["tgt"], fire, (255, 60, 60) if fire else (255, 120, 120))
        for sh in self.shots:
            x, y = sh["x"], sh["y"]
            if sh["kind"] == "snow":
                pygame.draw.circle(s, (170, 205, 245), (int(x), int(y)), sh["r"])
                pygame.draw.circle(s, (255, 255, 255), (int(x - 2), int(y - 2)), sh["r"] - 3)
            else:
                a = math.atan2(sh["vy"], sh["vx"])
                c, sn = math.cos(a), math.sin(a)
                tip = (x + c * 22, y + sn * 22)
                l1 = (x - c * 14 - sn * 8, y - sn * 14 + c * 8)
                l2 = (x - c * 14 + sn * 8, y - sn * 14 - c * 8)
                pygame.draw.polygon(s, (252, 246, 222), [tip, l1, l2])
                pygame.draw.polygon(s, (120, 110, 90), [tip, l1, l2], 2)
        if self.boss or self.bfx or self.rings:
            self.draw_boss_fx()

    def draw_warning(self, big, small, danger):
        r = pygame.Rect(10, 62, W - 20, 50)
        self.panel(r, 200 if danger else 160)
        self.text_fit(self.f_mid, big, (W // 2, r.y + 16), (255, 90, 90) if danger else (255, 235, 150), W - 40)
        self.text_fit(self.f_small, small, (W // 2, r.y + 37), (255, 255, 255), W - 40)
        if danger and (self.tick // 12) % 2 == 0:
            self.veil.fill((0, 0, 0, 0))
            pygame.draw.rect(self.veil, (255, 40, 40, int(70 + 60 * math.sin(self.tick * 0.2))), (0, 0, W, H), 18)
            self.screen.blit(self.veil, (0, 0))

    def draw_boss_bar(self):
        hp = self.boss_hp()
        r = pygame.Rect(24, 62, W - 48, 46)
        self.panel(r, 190)
        self.text_fit(self.f_small, "ICE KING BEHEMOTH", (W // 2, r.y + 12), (190, 235, 255), W - 70)
        bar = pygame.Rect(r.x + 14, r.y + 24, r.w - 28, 14)
        pygame.draw.rect(self.screen, (40, 14, 20), bar, border_radius=6)
        if hp > 0:
            fill = pygame.Rect(bar.x, bar.y, int(bar.w * hp), bar.h)
            pygame.draw.rect(self.screen, lerpc((255, 60, 60), (120, 230, 255), hp), fill, border_radius=6)
        pygame.draw.rect(self.screen, (230, 245, 255), bar, 2, border_radius=6)
        left = max(0, int(self.boss_end() - self.altitude()))
        self.text_fit(self.f_tiny, f"{int(hp * 100)}%  -  climb {left} m to defeat him", (bar.centerx, bar.centery), (255, 255, 255), bar.w - 10)

    def draw_ad_warning(self, idx):
        if self.state not in ("play", "paused"):
            return
        if idx == AD_IDX:
            nxt = BIOMES[AD_IDX + 1][0]
            if self.chase:
                self.draw_warning("THEY FOUND YOU!", f"Reach {nxt} to escape!", True)
            elif self.ad_timer > 0:
                secs = math.ceil(self.ad_timer / FPS)
                self.draw_warning(f"ANGELS & DEMONS  -  {secs}s", f"Reach {nxt} before they catch you!", secs <= 10)
        elif idx == ALIEN_IDX:
            nxt = BIOMES[ALIEN_IDX + 1][0]
            if self.ufo:
                self.draw_warning("UFO ATTACK!", f"Dodge the lasers - reach {nxt}!", True)
            elif self.ufo_timer > 0:
                secs = math.ceil(self.ufo_timer / FPS)
                self.draw_warning(f"ALIEN INVASION  -  {secs}s", f"Reach {nxt} before the UFO attacks!", secs <= 10)
        elif idx == TUNDRA_IDX:
            if self.intro:
                secs = max(0, math.ceil((self.intro["drop_at"] - pygame.time.get_ticks()) / 1000))
                self.draw_warning(f"ICE KING AWAKENS  -  {secs}s", "Catch your breath... hold on for the drop!", secs <= 3)
            elif self.boss and not self.boss["dying"]:
                self.draw_boss_bar()

    def draw_button(self, b):
        hover = b.rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, (14, 8, 40), b.rect.move(0, 5), border_radius=12)
        r = b.rect.move(0, 2 if hover else 0)
        pygame.draw.rect(self.screen, (98, 70, 196) if hover else (68, 48, 140), r, border_radius=12)
        pygame.draw.rect(self.screen, (120, 92, 220) if hover else (90, 66, 170),
                         (r.x + 3, r.y + 3, r.w - 6, r.h // 2 - 3), border_radius=10)
        pygame.draw.rect(self.screen, (170, 235, 255) if hover else (120, 190, 250), r, 3, border_radius=12)
        self.text(b.font or self.f_mid, b.label, r.center, (255, 255, 255), center=True)

    # ------------------------------------------------------------ buttons per screen
    def shop_rows(self):
        return [(it, pygame.Rect(16, 130 + i * 62, W - 32, 58)) for i, it in enumerate(ITEMS)]

    def buttons(self):
        bx = W // 2 - 120
        if self.state == "menu":
            return [Button("Play", (bx, 306, 240, 48), self.start),
                    Button("Characters", (bx, 361, 240, 48), lambda: self.goto("characters")),
                    Button("Pets", (bx, 416, 240, 48), lambda: self.goto("pets")),
                    Button("Shop", (bx, 471, 240, 48), lambda: self.goto("shop")),
                    Button("Settings", (bx, 526, 240, 48), lambda: self.goto("settings")),
                    Button("Quit", (bx, 581, 240, 48), self.quit),
                    Button(" ", (W - 112, 92, 100, 46), self.open_login, self.f_small),
                    Button("Code", (8, 8, 100, 40), self.open_redeem, self.f_small)]      # menu only, very top-left
        if self.state == "settings":
            sx = W // 2 - 150
            on = lambda v: "ON" if v else "OFF"
            return [Button("Level: " + self.settings["difficulty"], (sx, 176, 300, 44), self.cycle_difficulty),
                    Button("Speed: " + self.settings["speed"], (sx, 226, 300, 44), self.cycle_speed),
                    Button("Music: " + on(self.settings["music"]), (sx, 276, 300, 44), self.toggle_music),
                    Button("Sound FX: " + on(self.settings["sfx"]), (sx, 326, 300, 44), self.toggle_sfx),
                    Button("Pets: " + on(self.settings["pets"]), (sx, 376, 300, 44), self.toggle_pets),
                    Button("Reset best score", (sx, 426, 300, 44), self.reset_best),
                    Button("How to Play", (sx, 480, 146, 44), lambda: self.open_guide("settings"), self.f_btn),
                    Button("Credits", (sx + 154, 480, 146, 44), lambda: self.goto("credits"), self.f_btn),
                    Button("Back", (bx, 614, 240, 50), lambda: self.goto("menu"))]
        if self.state == "guide":
            return [Button("Back", (bx, 650, 240, 50), self.leave_guide)]
        if self.state == "paused":
            on = lambda v: "ON" if v else "OFF"
            return [Button("Resume", (bx, 215, 240, 48), self.resume_game),
                    Button("Restart", (bx, 273, 240, 48), self.pause_restart),
                    Button("Music: " + on(self.settings["music"]), (bx, 331, 240, 48), self.toggle_music),
                    Button("Sound FX: " + on(self.settings["sfx"]), (bx, 389, 240, 48), self.toggle_sfx),
                    Button("How to Play", (bx, 447, 240, 48), lambda: self.open_guide("paused")),
                    Button("Main Menu", (bx, 505, 240, 48), self.pause_to_menu),
                    Button("Quit Game", (bx, 563, 240, 48), self.pause_quit)]
        if self.state == "credits":
            return [Button("Back", (bx, 560, 240, 50), lambda: self.goto("settings"))]
        if self.state == "characters":
            return [Button("Back", (bx, 630, 240, 54), lambda: self.goto("menu"))]
        if self.state == "pets":
            return [Button("Back", (bx, 612, 240, 50), lambda: self.goto("menu"))]
        if self.state == "shop":
            out = [Button("Items", (16, 88, 150, 34), lambda: self.set_tab("items"), self.f_btn),
                   Button("Trails", (172, 88, 150, 34), lambda: self.set_tab("trails"), self.f_btn),
                   Button("Hero", (328, 88, 150, 34), lambda: self.set_tab("hero"), self.f_btn)]
            if self.shop_tab == "hero":
                have = EXCLUSIVE_IDX in self.chars_owned
                lab = ("Equipped" if self.char_idx == EXCLUSIVE_IDX else "Equip") if have else f"Buy - {EXCLUSIVE_PRICE} diamonds"
                out.append(Button(lab, (W // 2 - 140, 560, 280, 54), self.buy_hero, self.f_btn))
            if self.shop_tab == "items":
                out += [Button(f"Buy {it[2]}", (r.right - 124, r.y + 9, 112, 40), lambda k=it[0]: self.buy(k), self.f_btn)
                        for it, r in self.shop_rows()]
            out.append(Button("Back", (bx, 654, 240, 50), lambda: self.goto("menu")))
            return out
        if self.state == "redeem":
            return [Button("Redeem", (bx, 340, 240, 50), self.submit_code),
                    Button("Back", (bx, 398, 240, 46), lambda: self.goto("menu"))]
        if self.state == "login":
            ready, done = self.can_claim_login(), self.login["claimed"]
            label = f"Claim Day {done + 1}" if ready else "Claimed today"
            return [Button(label, (bx, 582, 240, 46), self.claim_login),
                    Button("Back", (bx, 636, 240, 46), lambda: self.goto("menu"))]
        if self.state == "over":
            out, y = [], 370
            if self.inv["revive"] > 0:
                out.append(Button(f"Revive  (x{self.inv['revive']})", (bx, y, 240, 54), self.revive))
                y += 65
            out += [Button("Retry", (bx, y, 240, 54), self.start),
                    Button("Shop", (bx, y + 65, 240, 54), lambda: self.goto("shop")),
                    Button("Menu", (bx, y + 130, 240, 54), lambda: self.goto("menu"))]
            return out
        return []

    def pet_rects(self):
        return [pygame.Rect(12 + (i % 4) * 114, 118 + (i // 4) * 120, 108, 112) for i in range(len(PETS))]

    def char_rects(self):
        return [pygame.Rect(18 + (i % 3) * 152, 130 + (i // 3) * 210, 140, 196) for i in range(len(CHARACTERS))]

    def pick_char(self, i):
        if CHARACTERS[i].get("exclusive") and i not in self.chars_owned:
            self.say("Locked! Day 30 of Daily Login, or buy in Shop > Hero: " + CHARACTERS[i]["name"], 200)
            self.play_sfx("deny")
            return
        self.char_idx = i
        self.settings["character"] = i
        save_settings(self.settings)
        self.play_sfx("buy")
        self.say(f"{CHARACTERS[i]['name']} is ready to climb!", 120)

    # ------------------------------------------------------------ trails
    def buy_hero(self):
        """Shop > Hero: the exclusive hero costs EXCLUSIVE_PRICE diamonds (real diamonds, not coins)."""
        name = CHARACTERS[EXCLUSIVE_IDX]["name"]
        if EXCLUSIVE_IDX in self.chars_owned:
            self.char_idx = self.settings["character"] = EXCLUSIVE_IDX
            save_settings(self.settings)
            self.say(f"{name} equipped!", 100)
            self.play_sfx("click")
        elif self.diamonds < EXCLUSIVE_PRICE:
            self.say(f"Need {EXCLUSIVE_PRICE} diamonds  (you have {self.diamonds})", 150)
            self.play_sfx("deny")
        else:
            self.diamonds -= EXCLUSIVE_PRICE
            self.chars_owned.add(EXCLUSIVE_IDX)
            self.char_idx = self.settings["character"] = EXCLUSIVE_IDX
            save_settings(self.settings)
            self.save()
            self.say(f"NEW HERO UNLOCKED: {name}!", 200)
            self.play_sfx("buy")

    def draw_hero_shop(self):
        ch = CHARACTERS[EXCLUSIVE_IDX]
        owned = EXCLUSIVE_IDX in self.chars_owned
        card = pygame.Rect(40, 135, W - 80, 410)
        pygame.draw.rect(self.screen, (40, 30, 104) if owned else (24, 18, 62), card, border_radius=16)
        pygame.draw.rect(self.screen, (255, 214, 90), card, 3, border_radius=16)
        self.text(self.f_big, ch["name"], (card.centerx, card.y + 34), (255, 232, 130), center=True)
        self.text_fit(self.f_small, "EXCLUSIVE HERO  -  " + ch["blurb"], (card.centerx, card.y + 72), (200, 225, 255), card.w - 20, shadow=False)
        pygame.draw.ellipse(self.screen, (12, 8, 36), (card.centerx - 50, card.y + 330, 100, 18))
        hop = abs(math.sin(self.tick * 0.07)) * 18
        ck = ch.get("card_k", 1.5) * 1.35
        draw_char(self.screen, ch, card.centerx - 17 * ck, card.y + 335 - 56 * ck - hop, ck, 1, hop > 9, self.tick)
        if owned:
            self.text(self.f_btn, "OWNED", (card.centerx, card.y + 372), (120, 255, 150), center=True)
        else:
            self.diamond_icon(card.centerx - 70, card.y + 374, 11)
            self.text(self.f_btn, f"{EXCLUSIVE_PRICE} diamonds", (card.centerx - 52, card.y + 362),
                      (150, 235, 255) if self.diamonds >= EXCLUSIVE_PRICE else (255, 120, 120))

    def set_tab(self, tab):
        self.shop_tab = tab

    def trail_rects(self):
        return [pygame.Rect(16 + (i % 3) * 152, 130 + (i // 3) * 122, 146, 116) for i in range(len(TRAILS))]

    def push_trail(self, x, y):
        """Record the hero's position every frame; the tail is short (see TRAIL_AGE / TRAIL_MAX_LEN)."""
        pts = self.trail_pts
        if self.trail_eq < 0:
            pts.clear()
            return
        if pts and abs(x - pts[-1][0]) > W * 0.5:             # wrapped around the screen edge
            pts.clear()
        for q in pts:
            q[3] += 1
        pts.append([x, y, random.random(), 0])
        while pts and pts[0][3] >= TRAIL_AGE:
            pts.pop(0)
        total = 0.0
        for i in range(len(pts) - 1, 0, -1):
            total += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
            if total > TRAIL_MAX_LEN:
                del pts[:i]
                break

    def draw_player_trail(self):
        pts = self.trail_pts
        if self.trail_eq < 0 or len(pts) < 2:
            return
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        box = pygame.Rect(int(min(xs)) - 36, int(min(ys)) - 36, int(max(xs) - min(xs)) + 72, int(max(ys) - min(ys)) + 72)
        box = box.clip(self.screen.get_rect())
        if box.w <= 0 or box.h <= 0:
            return
        sub = self.trail_surf.subsurface(box)
        sub.fill((0, 0, 0, 0))
        draw_trail(sub, pts, TRAILS[self.trail_eq], self.tick, -box.x, -box.y)
        self.screen.blit(sub, box.topleft)

    def preview_points(self, w, h):
        pts = []
        for a in range(TRAIL_AGE - 1, -1, -1):
            tt = self.tick - a
            pts.append([w / 2 + math.sin(tt * 0.09) * 36, h / 2 + math.sin(tt * 0.18) * 12, (tt * 0.618) % 1.0, a])
        return pts

    def draw_trail_cards(self):
        mouse = pygame.mouse.get_pos()
        if not hasattr(self, "_tprev"):
            self._tprev = pygame.Surface((138, 64), pygame.SRCALPHA)
        for i, r in enumerate(self.trail_rects()):
            spec = TRAILS[i]
            owned, eq, hover = i in self.trails_owned, i == self.trail_eq, r.collidepoint(mouse)
            pygame.draw.rect(self.screen, (40, 30, 104) if owned else (24, 18, 62), r, border_radius=12)
            pygame.draw.rect(self.screen, (14, 10, 40), (r.x + 4, r.y + 4, r.w - 8, 68), border_radius=9)
            pr = self._tprev
            pr.fill((0, 0, 0, 0))
            pts = self.preview_points(138, 64)
            draw_trail(pr, pts, spec, self.tick)
            hx, hy = int(pts[-1][0]), int(pts[-1][1])
            pygame.draw.circle(pr, (245, 246, 255, 255), (hx, hy), 5)
            pygame.draw.circle(pr, (34, 34, 34, 255), (hx, hy), 5, 1)
            self.screen.blit(pr, (r.x + 4, r.y + 6))
            pygame.draw.rect(self.screen, (255, 214, 90) if eq else ((170, 235, 255) if hover else (110, 150, 220)),
                             r, 3 if eq else 2, border_radius=12)
            self.text_fit(self.f_small, spec["name"], (r.centerx, r.y + 84), (255, 255, 255), r.w - 8)
            if eq:
                self.text_fit(self.f_tiny, "EQUIPPED", (r.centerx, r.y + 103), (255, 214, 90), r.w - 8, shadow=False)
            elif owned:
                self.text_fit(self.f_tiny, "OWNED", (r.centerx, r.y + 103), (150, 235, 255), r.w - 8, shadow=False)
            elif spec["price"] == 0:
                glow = lerpc((90, 230, 140), (220, 255, 200), 0.5 + 0.5 * math.sin(self.tick * 0.15))
                self.text_fit(self.f_tiny, "FREE - CLAIM!", (r.centerx, r.y + 103), glow, r.w - 8, shadow=False)
            else:
                self.coin_icon(r.centerx - 24, r.y + 104, 7)
                self.text(self.f_tiny, str(spec["price"]), (r.centerx - 12, r.y + 97),
                          (255, 232, 130) if self.can_afford(spec["price"]) else (255, 120, 120), shadow=False)

    def trail_click(self, i):
        spec = TRAILS[i]
        if i in self.trails_owned:
            if self.trail_eq == i:
                self.trail_eq = -1
                self.say("Trail turned off", 90)
            else:
                self.trail_eq = i
                self.say(f"{spec['name']} equipped!", 100)
            self.save()
            self.play_sfx("click")
        elif spec["price"] == 0:
            self.trails_owned.add(i)
            self.trail_eq = i
            self.save()
            self.say(f"Free trail claimed: {spec['name']}!", 150)
            self.play_sfx("buy")
        elif not self.can_afford(spec["price"]):
            self.say("Not enough coins for this trail", 120)
            self.play_sfx("deny")
        else:
            used = self.pay(spec["price"])
            self.trails_owned.add(i)
            self.trail_eq = i
            self.save()
            self.say(f"{spec['name']} unlocked!" + (f"  (used {used} diamond{'s' if used > 1 else ''})" if used else ""), 150)
            self.play_sfx("buy")

    # ------------------------------------------------------------ daily login
    @staticmethod
    def today():
        return datetime.date.today().isoformat()

    def login_refresh(self):
        if self.login["claimed"] >= LOGIN_DAYS and self.login["last"] != self.today():
            self.login["claimed"] = 0                 # a brand-new 30-day cycle begins

    def can_claim_login(self):
        self.login_refresh()
        return self.login["last"] != self.today()

    def login_cells(self):
        cells = [pygame.Rect(15 + (i % 6) * 76, 118 + (i // 6) * 68, 70, 62) for i in range(LOGIN_DAYS - 1)]
        cells.append(pygame.Rect(15, 462, W - 30, 108))
        return cells

    def open_redeem(self):
        self.code_text = ""
        self.code_msg = ("", (255, 255, 255))
        self.goto("redeem")
        try:
            pygame.key.start_text_input()          # shows the on-screen keyboard on Android
        except Exception:
            pass

    def submit_code(self):
        code = self.code_text.strip().upper()
        if not code:
            self.code_msg = ("Type a code first", (255, 190, 120))
            self.play_sfx("deny")
            return
        if code == RESET_CODE:
            self.reset_progress()
            return
        reward = REDEEM_CODES.get(code)
        if not reward:
            self.code_msg = ("Invalid code", (255, 110, 110))
            self.play_sfx("deny")
            return
        coins, dia = reward
        self.coins += coins
        self.diamonds += dia
        self.save()
        self.code_text = ""
        self.code_msg = (f"Redeemed!  +{coins} coins  +{dia} diamonds", (140, 255, 160))
        self.play_sfx("buy")

    def reset_progress(self):
        """Everything back to zero: coins, diamonds, items, pets, trails, heroes, daily login, best score."""
        self.coins = self.diamonds = 0
        self.inv = {it[0]: 0 for it in ITEMS}
        self.pets_owned, self.trails_owned, self.chars_owned = set(), set(), set()
        self.trail_eq = -1
        self.login = {"claimed": 0, "last": ""}
        self.best = 0
        save_best(0)
        self.char_idx = self.settings["character"] = 0
        save_settings(self.settings)
        self.save()
        self.code_text = ""
        self.code_msg = ("Progress reset - everything is back to zero", (255, 190, 120))
        self.play_sfx("click")

    def redeem_key(self, e):
        if e.key == pygame.K_RETURN or e.key == pygame.K_KP_ENTER:
            self.submit_code()
        elif e.key == pygame.K_BACKSPACE:
            self.code_text = self.code_text[:-1]
        elif not ANDROID and e.unicode and e.unicode.isprintable() and not e.unicode.isspace() and len(self.code_text) < 20:
            self.code_text += e.unicode
            self.code_msg = ("", (255, 255, 255))

    def open_login(self):
        self.login_refresh()
        self.goto("login")

    def claim_login(self):
        if not self.can_claim_login():
            self.say("Already claimed today - come back tomorrow!", 150)
            self.play_sfx("deny")
            return
        day = self.login["claimed"] + 1
        coins, dia = LOGIN_REWARDS[day - 1]
        msg = f"Day {day}: " + " + ".join(x for x in (f"{coins} coins" if coins else "", f"{dia} diamond{'s' if dia > 1 else ''}" if dia else "") if x)
        if day == LOGIN_DAYS:
            if EXCLUSIVE_IDX not in self.chars_owned:
                self.chars_owned.add(EXCLUSIVE_IDX)
                self.char_idx = self.settings["character"] = EXCLUSIVE_IDX
                save_settings(self.settings)
                msg = f"NEW HERO UNLOCKED: {CHARACTERS[EXCLUSIVE_IDX]['name']}!"
            else:
                dia = 10                                     # already owned: bonus diamonds instead
                msg = "Day 30: 10 diamonds (hero already owned)"
        self.coins += coins
        self.diamonds += dia
        self.login["claimed"] = day
        self.login["last"] = self.today()
        self.save()
        self.say(msg, 220)
        self.play_sfx("totem" if day == LOGIN_DAYS else "revive")
        cell = self.login_cells()[day - 1]
        for _ in range(48 if day == LOGIN_DAYS else 28):
            a, sp = random.uniform(0, 6.28), random.uniform(1.5, 6)
            self.burst.append([cell.centerx, cell.centery, math.cos(a) * sp, math.sin(a) * sp - 2, random.randint(30, 60),
                               random.choice(((255, 214, 90), (150, 235, 255), (255, 255, 255), (255, 140, 200)))])

    def draw_gift(self, cx, cy, k=1.0):
        s = self.screen
        body = pygame.Rect(0, 0, int(22 * k), int(16 * k))
        body.center = (cx, cy + int(5 * k))
        pygame.draw.rect(s, (230, 70, 110), body, border_radius=3)
        pygame.draw.rect(s, OUTLINE, body, 2, border_radius=3)
        lid = pygame.Rect(0, 0, int(26 * k), int(8 * k))
        lid.midbottom = (cx, body.y + 2)
        pygame.draw.rect(s, (255, 110, 150), lid, border_radius=3)
        pygame.draw.rect(s, OUTLINE, lid, 2, border_radius=3)
        pygame.draw.rect(s, (255, 214, 90), (cx - int(2 * k), lid.y, max(2, int(4 * k)), body.bottom - lid.y))
        pygame.draw.ellipse(s, (255, 214, 90), (cx - int(9 * k), lid.y - int(7 * k), int(9 * k), int(8 * k)), 2)
        pygame.draw.ellipse(s, (255, 214, 90), (cx, lid.y - int(7 * k), int(9 * k), int(8 * k)), 2)

    def draw_login_badge(self):
        r = pygame.Rect(W - 112, 92, 100, 46)
        rr = r.move(0, 2 if r.collidepoint(pygame.mouse.get_pos()) else 0)
        ready = self.can_claim_login()
        self.draw_gift(rr.x + 26, rr.centery - 1, 1.0 + (0.1 * math.sin(self.tick * 0.2) if ready else 0.0))
        self.text(self.f_small, "Daily", (rr.x + 48, rr.centery - 10), (255, 255, 255))
        if ready:
            pr = 8 + int(1.5 * abs(math.sin(self.tick * 0.15)))
            pygame.draw.circle(self.screen, (255, 70, 80), (rr.right - 6, rr.y + 4), pr)
            pygame.draw.circle(self.screen, (255, 255, 255), (rr.right - 6, rr.y + 4), pr, 2)
            self.text(self.f_tiny, "!", (rr.right - 6, rr.y + 4), (255, 255, 255), shadow=False, center=True)

    def draw_reward(self, r, rw):
        coins, dia = rw
        cc, dc = (255, 232, 130), (150, 235, 255)
        if coins and dia:
            self.coin_icon(r.x + 16, r.y + 28, 6)
            self.text(self.f_tiny, str(coins), (r.x + 26, r.y + 21), cc, shadow=False)
            self.diamond_icon(r.x + 16, r.y + 47, 7)
            self.text(self.f_tiny, str(dia), (r.x + 26, r.y + 40), dc, shadow=False)
        elif coins:
            self.coin_icon(r.centerx, r.y + 29, 10)
            self.text(self.f_tiny, str(coins), (r.centerx, r.y + 51), cc, shadow=False, center=True)
        else:
            self.diamond_icon(r.centerx, r.y + 29, 11)
            self.text(self.f_tiny, str(dia), (r.centerx, r.y + 51), dc, shadow=False, center=True)

    # ------------------------------------------------------------ pause
    def in_pause_flow(self):
        """True while the game is paused (including the How to Play screen opened from the pause menu)."""
        return self.state == "paused" or (self.state == "guide" and self.guide_back == "paused")

    def pause_game(self):
        if self.state != "play":
            return
        self.state = "paused"
        self.pause_t0 = pygame.time.get_ticks()
        self.guide_back = "settings"
        try:
            pygame.mixer.music.pause()
        except Exception:
            pass
        self.play_sfx("click")

    def resume_game(self):
        if self.state != "paused":
            return
        dt = pygame.time.get_ticks() - self.pause_t0       # shift every real-time timer so nothing runs while paused
        for d, keys in ((self.mx, ("t_out", "play_at", "t_play")), (self.intro, ("t0", "drop_at")), (self.dip, ("t0",))):
            if d:
                for k_ in keys:
                    if k_ in d:
                        d[k_] += dt
        if self.fly_exit_at:
            self.fly_exit_at += dt
        self.state = "play"
        self.fingers = {}
        self.unpause_music()

    def unpause_music(self):
        try:
            pygame.mixer.music.unpause()
        except Exception:
            pass

    def record_best(self):
        if int(self.score) > self.best:
            self.best = int(self.score)
            save_best(self.best)

    def pause_restart(self):
        self.record_best()
        self.unpause_music()
        self.start()

    def pause_to_menu(self):
        self.record_best()
        self.unpause_music()
        self.goto("menu")

    def pause_quit(self):
        self.record_best()
        self.quit()

    def open_guide(self, back="settings"):
        self.guide_back = back
        if back == "paused":
            self.state = "guide"                 # music stays paused, nothing else changes
        else:
            self.goto("guide")

    def leave_guide(self):
        if self.guide_back == "paused":
            self.state = "paused"
        else:
            self.goto("settings")

    def goto(self, state):
        self.save()
        if ANDROID and state != "redeem":
            try:
                pygame.key.stop_text_input()
            except Exception:
                pass
        if state == "menu":
            self.reset()
        self.state = state
        if state in ("menu", "settings", "shop", "characters", "pets", "login", "redeem", "guide", "credits"):
            self.play_music(LOBBY_MUSIC)

    def quit(self):
        self.save()
        pygame.quit()
        sys.exit()

    def cycle_difficulty(self):
        names = list(DIFFICULTY)
        self.settings["difficulty"] = names[(names.index(self.settings["difficulty"]) + 1) % len(names)]
        save_settings(self.settings)

    def cycle_speed(self):
        names = list(SPEEDS)
        self.settings["speed"] = names[(names.index(self.settings["speed"]) + 1) % len(names)]
        save_settings(self.settings)

    def reset_best(self):
        self.best = 0
        save_best(0)
        self.say("best score cleared", 120)

    # ------------------------------------------------------------ scene
    def draw(self):
        idx, name, bg, plat = theme(self.altitude())
        self.draw_background(bg)
        self.draw_ground()
        paused = self.state == "paused"
        st = "play" if paused else self.state            # while paused the frozen game is drawn as usual

        if st in ("play", "over", "totem"):
            self.draw_boss_back()
            for pl in self.plats:
                self.draw_platform(pl, plat)
            for c in self.pickups:
                self.draw_coin(c)
            p = self.player
            if self.rocket > 0:                                  # rocket flame
                fx, fy = int(p.x) + p.W // 2, int(p.y) + p.H
                for w, hh, col in ((13, 46, (255, 120, 30)), (8, 30, (255, 220, 90))):
                    pygame.draw.polygon(self.screen, col, [(fx - w, fy), (fx + w, fy), (fx, fy + hh + random.randint(0, 14))])
            if self.settings["pets"] and idx in self.pets_owned:
                self.draw_pet(PETS[idx][1], self.pet[0], self.pet[1], p.face, self.tick)
            if st == "play":
                self.draw_player_trail()
            if self.dash_ghosts and st == "play":                # dash after-images
                self.veil.fill((0, 0, 0, 0))
                for gx, gy, life in self.dash_ghosts:
                    pygame.draw.ellipse(self.veil, (150, 225, 255, int(14 * life)), (int(gx), int(gy), p.W, p.H))
                self.screen.blit(self.veil, (0, 0))
            if not (self.i_frames > 0 and self.shield <= 0 and not self.intro and self.dash_t <= 0
                    and (self.tick // 4) % 2 == 0 and st == "play"):
                self.draw_player(p)
            if self.shield > 0 and st == "play" and (self.shield > 120 or (self.tick // 5) % 2 == 0):
                self.veil.fill((0, 0, 0, 0))
                bc = (int(p.x + p.W / 2), int(p.y + p.H / 2))
                pr = 46 + int(math.sin(self.tick * 0.15) * 2)
                pygame.draw.circle(self.veil, (110, 200, 255, 70), bc, pr)
                pygame.draw.circle(self.veil, (190, 240, 255, 230), bc, pr, 3)
                pygame.draw.arc(self.veil, (255, 255, 255, 230), (bc[0] - pr + 8, bc[1] - pr + 8, pr * 2 - 16, pr * 2 - 16),
                                2.3, 3.2, 3)
                self.screen.blit(self.veil, (0, 0))
            self.draw_chasers()
            self.draw_threats()
            self.draw_hud(bg, name)
            if st == "play":
                self.draw_hotbar()
                if self.fly:
                    self.draw_dash_hud()
                self.draw_ad_warning(idx)
        elif st in ("menu", "settings"):
            # the character hops on the ground
            hop = abs(math.sin(self.tick * 0.06)) * 70
            self.player.vy = -1 if hop > 1 else 0
            pl = self.player
            self.push_trail(pl.x + pl.W / 2, pl.y + pl.H * 0.6 - hop)
            self.draw_player_trail()
            self.draw_player(self.player, 0, -int(hop))

        if self.banner and st == "play":
            a = clamp(min(self.banner, 150 - self.banner) / 25, 0, 1)
            img = self.f_mid.render(self.banner_text, True, (255, 255, 255))
            sh = self.f_mid.render(self.banner_text, True, (0, 0, 0))
            img.set_alpha(int(255 * a))
            sh.set_alpha(int(255 * a))
            r = img.get_rect(center=(W // 2, 134))
            self.screen.blit(sh, r.move(2, 2))
            self.screen.blit(img, r)

        if st == "menu":
            self.draw_title(GAME_NAME, 170)
            for ln, (line, y_) in enumerate(zip(TAGLINE, (236, 262))):
                self.text_fit(self.f_btn, line, (W // 2, y_), (255, 244, 200) if ln == 0 else (170, 235, 255), W - 60)
            self.panel((W // 2 - 150, 280, 300, 360), 120)
            self.text(self.f_small, f"best {self.best}", (W // 2, 292), (200, 225, 255), shadow=False, center=True)
            self.draw_wallet()
        elif st == "settings":
            self.text(self.f_big, "Settings", (W // 2, 130), (255, 255, 255), center=True)
            self.panel((30, 165, W - 60, 440), 150)
            d = self.diff()["desc"]
            self.text(self.f_small, d[0], (W // 2, 548), (255, 232, 130), shadow=False, center=True)
            self.text(self.f_small, d[1], (W // 2, 570), (200, 225, 255), shadow=False, center=True)
        elif st == "guide":
            self.veil.fill((8, 6, 28, 215))
            self.screen.blit(self.veil, (0, 0))
            self.text(self.f_big, "How to Play", (W // 2, 48), (255, 232, 130), center=True)
            sections = [
                ("BASICS", ((255, 232, 130), None),
                 ["Climb as high as you can - hop on slabs to bounce up.",
                  "Move: arrows / A D, or hold the left / right side of the screen.",
                  "Spring slabs launch you high. Cracking slabs fall after 1 s.",
                  "Grab coins for the Shop. Press ESC (or the pause button) to pause."]),
                ("ITEMS", ((150, 235, 255), None),
                 ["1 Rocket   2 Boots   3 Magnet   4 Shield   5 x2 Coins",
                  "6 Mega Rocket (not usable in the boss fight).",
                  "A Death Totem saves you automatically; R revives you."]),
                ("DANGERS", ((255, 150, 150), None),
                 ["Angels & Demons: reach the next biome before time is up.",
                  "Alien Planet: dodge the UFO lasers.",
                  "Tundra: the Ice King awakens - survive his attacks!"]),
                ("BOSS FIGHT - FLIGHT MODE", ((170, 255, 190), None),
                 ["The slabs vanish and you fly freely: arrows / WASD.",
                  "You can't be hurt until the Ice King arrives.",
                  "An ice barrier stops you flying above him.",
                  "DASH with SPACE or SHIFT: a fast burst in the direction",
                  "you steer, and you are untouchable while dashing.",
                  "Dodge his horns, snowballs and eye lasers - his health",
                  "drains as you fly on. Survive to defeat him!"]),
            ]
            y = 92
            for head, (col, _), lines in sections:
                self.text_fit(self.f_btn, head, (W // 2, y), col, W - 50)
                y += 26
                for ln_ in lines:
                    self.text_fit(self.f_small, ln_, (W // 2, y), (255, 255, 255), W - 44, shadow=False)
                    y += 22
                y += 12
        elif st == "credits":
            self.veil.fill((8, 6, 28, 210))
            self.screen.blit(self.veil, (0, 0))
            self.draw_title(GAME_NAME, 190)
            self.panel((W // 2 - 190, 270, 380, 150), 170)
            self.text_fit(self.f_small, "CREDITS", (W // 2, 298), (200, 225, 255), W - 80, shadow=False)
            self.text_fit(self.f_mid, CREDITS_TEXT, (W // 2, 350), (255, 232, 130), W - 90)
            self.text_fit(self.f_small, "Thanks for playing!", (W // 2, 392), (170, 235, 255), W - 80, shadow=False)
        elif st == "characters":
            self.veil.fill((8, 6, 28, 190))
            self.screen.blit(self.veil, (0, 0))
            self.text(self.f_big, "Characters", (W // 2, 62), (255, 232, 130), center=True)
            self.text(self.f_small, "Tap a climber to pick them", (W // 2, 102), (200, 225, 255), shadow=False, center=True)
            mouse = pygame.mouse.get_pos()
            for i, r in enumerate(self.char_rects()):
                ch, sel = CHARACTERS[i], i == self.char_idx
                hover = r.collidepoint(mouse)
                pygame.draw.rect(self.screen, (40, 30, 104) if sel else (24, 18, 62), r, border_radius=14)
                pygame.draw.rect(self.screen, (255, 214, 90) if sel else ((170, 235, 255) if hover else (110, 150, 220)),
                                 r, 3 if sel else 2, border_radius=14)
                pygame.draw.ellipse(self.screen, (12, 8, 36), (r.centerx - 36, r.y + 110, 72, 14))
                hop = abs(math.sin(self.tick * 0.09 + i)) * 14 if (sel or hover) else 0
                ck = ch.get("card_k", 1.5)
                locked = ch.get("exclusive") and i not in self.chars_owned
                draw_char(self.screen, ch, r.centerx - 17 * ck, r.y + 106 - 56 * ck - hop, ck, 1, hop > 7, self.tick)
                self.text_fit(self.f_btn, ch["name"], (r.centerx, r.y + 140), (255, 255, 255), r.w - 12)
                if locked:
                    if not hasattr(self, "_cdim"):
                        self._cdim = pygame.Surface((140, 196), pygame.SRCALPHA)
                        pygame.draw.rect(self._cdim, (8, 6, 28, 105), self._cdim.get_rect(), border_radius=14)
                    self.screen.blit(self._cdim, r.topleft)
                    lx, ly = r.right - 26, r.y + 12                       # padlock
                    pygame.draw.arc(self.screen, (230, 230, 240), (lx + 2, ly - 7, 10, 14), 0, math.pi, 2)
                    pygame.draw.rect(self.screen, (255, 214, 90), (lx, ly + 3, 14, 11), border_radius=2)
                    pygame.draw.rect(self.screen, OUTLINE, (lx, ly + 3, 14, 11), 1, border_radius=2)
                    self.text_fit(self.f_tiny, "Day 30 / Shop: 1000 diamonds", (r.centerx, r.y + 162), (255, 214, 90), r.w - 12, shadow=False)
                    self.text_fit(self.f_tiny, "LOCKED", (r.centerx, r.y + 180), (255, 130, 130), r.w - 12, shadow=False)
                else:
                    self.text_fit(self.f_tiny, ch["blurb"], (r.centerx, r.y + 162), (200, 225, 255), r.w - 12, shadow=False)
                    if sel:
                        self.text_fit(self.f_tiny, "SELECTED", (r.centerx, r.y + 180), (255, 214, 90), r.w - 12, shadow=False)
        elif st == "pets":
            self.veil.fill((8, 6, 28, 190))
            self.screen.blit(self.veil, (0, 0))
            self.text(self.f_big, "Pets", (20, 40), (255, 232, 130))
            self.draw_wallet()
            self.text(self.f_small, "Each pet tags along in its own biome  (1 diamond = 200 coins)", (W // 2, 100),
                      (200, 225, 255), shadow=False, center=True)
            mouse = pygame.mouse.get_pos()
            if not hasattr(self, "_dim"):
                self._dim = pygame.Surface((108, 112), pygame.SRCALPHA)
                self._dim.fill((10, 8, 30, 120))
            for i, r in enumerate(self.pet_rects()):
                owned, hover = i in self.pets_owned, r.collidepoint(mouse)
                pygame.draw.rect(self.screen, (40, 30, 104) if owned else (24, 18, 62), r, border_radius=12)
                self.draw_pet(PETS[i][1], r.centerx, r.y + 46, 1, self.tick if (owned or hover) else 0)
                if not owned:
                    self.screen.blit(self._dim, r.topleft)
                pygame.draw.rect(self.screen, (255, 214, 90) if owned else ((170, 235, 255) if hover else (110, 150, 220)),
                                 r, 3 if owned else 2, border_radius=12)
                self.text_fit(self.f_small, PETS[i][0], (r.centerx, r.y + 78), (255, 255, 255), r.w - 8)
                if owned:
                    self.text_fit(self.f_tiny, "OWNED", (r.centerx, r.y + 98), (255, 214, 90), r.w - 8, shadow=False)
                else:
                    pr = str(PET_PRICES[i])
                    self.coin_icon(r.centerx - 22, r.y + 98, 7)
                    self.text(self.f_tiny, pr, (r.centerx - 10, r.y + 91),
                              (255, 232, 130) if self.can_afford(PET_PRICES[i]) else (255, 120, 120), shadow=False)
        elif st == "shop":
            self.veil.fill((8, 6, 28, 190))
            self.screen.blit(self.veil, (0, 0))
            self.text(self.f_big, "Shop", (20, 40), (255, 232, 130))
            self.draw_wallet()
            if self.shop_tab == "items":
                self.text_fit(self.f_tiny, "Boosts - collect coins while climbing", (399, 105), (200, 225, 255), 140, shadow=False)
                for it, r in self.shop_rows():
                    pygame.draw.rect(self.screen, (24, 18, 62), r, border_radius=12)
                    pygame.draw.rect(self.screen, (120, 170, 240), r, 2, border_radius=12)
                    self.draw_item_icon(it[0], r.x + 32, r.centery, 0.85)
                    self.text(self.f_btn, it[1], (r.x + 66, r.y + 3), (255, 255, 255))
                    self.text(self.f_small, it[3], (r.x + 66, r.y + 26), (200, 225, 255), shadow=False)
                    self.text(self.f_tiny, f"Owned: {self.inv[it[0]]}", (r.x + 66, r.y + 43), (255, 232, 130), shadow=False)
                self.text_fit(self.f_tiny, "Rocket, Boots & Mega Rocket can't be used in the boss fight",
                              (W // 2, 638), (255, 190, 150), W - 30, shadow=False)
            elif self.shop_tab == "trails":
                self.text_fit(self.f_tiny, "Tap to equip / unequip", (399, 105), (200, 225, 255), 140, shadow=False)
                self.draw_trail_cards()
            else:
                self.draw_hero_shop()
        elif st == "redeem":
            self.veil.fill((8, 6, 28, 200))
            self.screen.blit(self.veil, (0, 0))
            self.text(self.f_big, "Redeem Code", (W // 2, 150), (255, 232, 130), center=True)
            self.draw_wallet()
            self.text(self.f_small, "Type your code and press Enter", (W // 2, 205), (200, 225, 255), shadow=False, center=True)
            box = pygame.Rect(40, 235, W - 80, 56)
            pygame.draw.rect(self.screen, (14, 10, 44), box, border_radius=12)
            pygame.draw.rect(self.screen, (170, 235, 255), box, 3, border_radius=12)
            shown = self.code_text + ("|" if (self.tick // 30) % 2 == 0 else "")
            self.text_fit(self.f_mid, shown, box.center, (255, 255, 255), box.w - 24)
            if self.code_msg[0]:
                self.text_fit(self.f_small, self.code_msg[0], (W // 2, 312), self.code_msg[1], W - 40)
        elif st == "login":
            self.veil.fill((8, 6, 28, 190))
            self.screen.blit(self.veil, (0, 0))
            self.text(self.f_big, "Daily Login", (20, 40), (255, 232, 130))
            self.draw_wallet()
            ready, done = self.can_claim_login(), self.login["claimed"]
            if ready:
                sub = f"Day {done + 1} reward is ready!   (30 logins = 1 month)"
            elif done >= LOGIN_DAYS:
                sub = "Month complete! A new cycle starts tomorrow"
            else:
                sub = f"Claimed today - come back tomorrow for Day {done + 1}"
            self.text_fit(self.f_small, sub, (W // 2, 102), (200, 225, 255), W - 150, shadow=False)
            if not hasattr(self, "_ldim"):
                self._ldim = pygame.Surface((70, 62), pygame.SRCALPHA)
                pygame.draw.rect(self._ldim, (8, 6, 28, 120), self._ldim.get_rect(), border_radius=10)
            pulse = 0.5 + 0.5 * math.sin(self.tick * 0.12)
            cells = self.login_cells()
            for i, r in enumerate(cells[:LOGIN_DAYS - 1]):
                claimed, today = i < done, (i == done and ready)
                pygame.draw.rect(self.screen, (28, 52, 64) if claimed else ((74, 52, 156) if today else (24, 18, 62)),
                                 r, border_radius=10)
                bcol = lerpc((255, 190, 60), (255, 244, 170), pulse) if today else ((90, 200, 150) if claimed else (110, 150, 220))
                pygame.draw.rect(self.screen, bcol, r, 3 if today else 2, border_radius=10)
                self.text(self.f_tiny, f"Day {i + 1}", (r.x + 6, r.y + 3), (200, 225, 255), shadow=False)
                self.draw_reward(r, LOGIN_REWARDS[i])
                if claimed:
                    self.screen.blit(self._ldim, r.topleft)
                    pygame.draw.lines(self.screen, (110, 240, 170), False,
                                      [(r.right - 24, r.y + 11), (r.right - 18, r.y + 17), (r.right - 8, r.y + 5)], 3)
            r = cells[-1]                                                 # day 30: the exclusive hero
            owned30 = EXCLUSIVE_IDX in self.chars_owned
            today30 = done == LOGIN_DAYS - 1 and ready
            pygame.draw.rect(self.screen, (28, 52, 64) if owned30 else (52, 30, 120), r, border_radius=14)
            pygame.draw.rect(self.screen, lerpc((255, 190, 60), (255, 244, 170), pulse) if today30 else (255, 214, 90),
                             r, 4 if today30 else 2, border_radius=14)
            draw_char(self.screen, CHARACTERS[EXCLUSIVE_IDX], r.x + 56, r.y + 40 + math.sin(self.tick * 0.06) * 3,
                      1.0, 1, False, self.tick)
            self.text(self.f_small, "DAY 30  -  EXCLUSIVE HERO", (r.x + 150, r.y + 10), (255, 214, 90), shadow=False)
            self.text(self.f_mid, CHARACTERS[EXCLUSIVE_IDX]["name"], (r.x + 150, r.y + 30), (255, 255, 255))
            self.text(self.f_tiny, "Wings, halo & fractured armor - not sold in shop", (r.x + 150, r.y + 64),
                      (200, 225, 255), shadow=False)
            if owned30:
                self.text(self.f_small, "OWNED", (r.x + 150, r.y + 82), (110, 240, 170), shadow=False)
            elif today30:
                self.text(self.f_small, "CLAIM IT NOW!", (r.x + 150, r.y + 82), lerpc((255, 190, 60), (255, 255, 200), pulse), shadow=False)
            else:
                left = LOGIN_DAYS - done
                self.text(self.f_small, f"{left} more login{'s' if left != 1 else ''} to unlock", (r.x + 150, r.y + 82),
                          (255, 232, 130), shadow=False)
            for q in self.burst:
                q[0] += q[2]
                q[1] += q[3]
                q[3] += 0.15
                q[4] -= 1
                pygame.draw.circle(self.screen, q[5], (int(q[0]), int(q[1])), 2 + max(0, q[4]) // 15)
            self.burst = [q for q in self.burst if q[4] > 0]
        elif st == "over":
            self.veil.fill((0, 0, 0, 150))
            self.screen.blit(self.veil, (0, 0))
            title, tcol = {"fell": ("You fell!", (255, 255, 255)), "caught": ("Caught!", (255, 120, 120)),
                           "alien": ("Zapped by the alien!", (150, 255, 170)),
                           "boss": ("Smashed by the Ice King!", (170, 225, 255))}.get(self.death_reason, ("You fell!", (255, 255, 255)))
            self.text_fit(self.f_big, title, (W // 2, 160), tcol, W - 30)
            self.text(self.f_mid, f"score {int(self.score)}", (W // 2, 225), (255, 255, 255), center=True)
            self.text(self.f_small, f"reached {int(self.altitude())} m  -  {name}", (W // 2, 265),
                      (230, 230, 230), center=True)
            self.text(self.f_small, f"best {self.best}", (W // 2, 290), (230, 230, 230), center=True)
            self.coin_icon(W // 2 - 70, 324)
            self.text(self.f_btn, f"+{self.run_coins} coins  ({self.coins})", (W // 2 + 10, 324), (255, 232, 130), center=True)
            if self.run_diamonds:
                self.diamond_icon(W // 2 - 70, 352)
                self.text(self.f_btn, f"+{self.run_diamonds} diamond  ({self.diamonds})", (W // 2 + 10, 352),
                          (150, 235, 255), center=True)
        elif st == "totem":
            t = self.totem_t
            self.veil.fill((250, 230, 90, int(130 * max(0.0, 1 - t / 45))))
            self.screen.blit(self.veil, (0, 0))
            for q in self.totem_parts:
                pygame.draw.circle(self.screen, q[5], (int(q[0]), int(q[1])), 2 + q[4] // 14)
            k = 2.0 + min(t, 24) * 0.12
            sx, sy2 = random.randint(-3, 3), random.randint(-3, 3)
            self.draw_item_icon("totem", W // 2 + sx, H // 2 + sy2, k)
            self.text(self.f_big, "DEATH TOTEM!", (W // 2, H // 2 + 130), (255, 232, 110), center=True)
            self.text(self.f_btn, "You cheated death", (W // 2, H // 2 + 170), (190, 255, 190), center=True)

        if paused:
            self.veil.fill((6, 8, 26, 170))
            self.screen.blit(self.veil, (0, 0))
            self.text(self.f_big, "Paused", (W // 2, 100), (255, 255, 255), center=True)
            self.text_fit(self.f_small, f"Score {int(self.score)}  -  {int(self.altitude())} m  -  +{self.run_coins} coins",
                          (W // 2, 158), (200, 225, 255), W - 40, shadow=False)
            self.panel((W // 2 - 140, 195, 280, 430), 150)
        for b in self.buttons():
            self.draw_button(b)
        if st == "menu":
            self.draw_login_badge()
        elif st == "shop":
            tab = pygame.Rect({"items": 16, "trails": 172, "hero": 328}[self.shop_tab], 88, 150, 34)
            pygame.draw.rect(self.screen, (255, 214, 90), tab, 3, border_radius=12)

        if self.notice_t > 0:
            self.notice_t -= 1
            y = 162 if st == "play" else H - 24
            self.text_fit(self.f_small, self.notice, (W // 2, y), (255, 255, 255), W - 20)
        if not self.in_pause_flow():
            self.draw_fx()

    # ------------------------------------------------------------ loop
    def run(self):
        while True:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.quit()
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    if self.state == "play":
                        self.play_tap(e.pos)
                    if self.state == "characters":
                        for i, r in enumerate(self.char_rects()):
                            if r.collidepoint(e.pos):
                                self.pick_char(i)
                    if self.state == "pets":
                        for i, r in enumerate(self.pet_rects()):
                            if r.collidepoint(e.pos):
                                self.buy_pet(i)
                    if self.state == "shop" and self.shop_tab == "trails":
                        for i, r in enumerate(self.trail_rects()):
                            if r.collidepoint(e.pos):
                                self.trail_click(i)
                    if self.state == "login":
                        for i, r in enumerate(self.login_cells()):
                            if r.collidepoint(e.pos) and i == self.login["claimed"]:
                                self.claim_login()
                    for b in self.buttons():
                        if b.rect.collidepoint(e.pos):
                            self.play_sfx("click")
                            b.action()
                            break
                elif (e.type in (getattr(pygame, "WINDOWFOCUSLOST", -1), getattr(pygame, "APP_WILLENTERBACKGROUND", -1))
                      and self.state == "play"):
                    self.pause_game()
                elif e.type in (getattr(pygame, "FINGERDOWN", -1), getattr(pygame, "FINGERMOTION", -1)):
                    self.fingers[e.finger_id] = (e.x * W, e.y * H)
                elif e.type == getattr(pygame, "FINGERUP", -1):
                    self.fingers.pop(e.finger_id, None)
                elif e.type == getattr(pygame, "TEXTINPUT", -1) and ANDROID and self.state == "redeem":
                    for ch_ in e.text:
                        if ch_.isprintable() and not ch_.isspace() and len(self.code_text) < 20:
                            self.code_text += ch_
                    self.code_msg = ("", (255, 255, 255))
                elif e.type == pygame.KEYDOWN:
                    if e.key in (pygame.K_ESCAPE, getattr(pygame, "K_AC_BACK", -999)):
                        if self.state == "menu":
                            self.quit()
                        elif self.state == "guide":
                            self.leave_guide()
                        elif self.state == "credits":
                            self.goto("settings")
                        elif self.state == "play":
                            self.pause_game()
                        elif self.state == "paused":
                            self.resume_game()
                        elif self.state != "totem":
                            self.goto("menu")
                    elif self.state == "redeem":
                        self.redeem_key(e)
                    elif e.key in (pygame.K_SPACE, pygame.K_RETURN) and self.state in ("menu", "over"):
                        self.start()
                    elif e.key in (pygame.K_SPACE, pygame.K_LSHIFT, pygame.K_RSHIFT) and self.state == "play":
                        self.try_dash()
                    elif e.key == pygame.K_r and self.state == "over":
                        self.revive()
                    elif e.key == pygame.K_1:
                        self.use_item("rocket")
                    elif e.key == pygame.K_2:
                        self.use_item("boots")
                    elif e.key == pygame.K_3:
                        self.use_item("magnet")
                    elif e.key == pygame.K_4:
                        self.use_item("shield")
                    elif e.key == pygame.K_5:
                        self.use_item("double")
                    elif e.key == pygame.K_6:
                        self.use_item("mega")
            if self.state == "play":
                self.update()
            elif self.state == "totem":
                self.update_totem()
            elif self.in_pause_flow():
                pass                                   # everything stays frozen while paused
            else:
                self.tick += 1
            if not self.in_pause_flow():
                self.update_music()
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)


if __name__ == "__main__":
    Game().run()