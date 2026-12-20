"""Deterministic, hand-built game genre estimation from window title and screen features."""
import re

GENRES = {
    "obby": "Obby / Parkur",
    "fps": "FPS / Nişancı",
    "horror": "Korku",
    "racing": "Yarış",
    "survival": "Hayatta kalma",
    "simulator": "Simülatör",
    "unknown": "Belirsiz",
}
KEYWORDS = {
    "obby": ("obby", "parkour", "tower", "escape", "jump", "platform"),
    "fps": ("fps", "shooter", "arsenal", "combat", "gun", "battle", "aim"),
    "horror": ("horror", "scary", "survive the killer", "doors", "apeirophobia", "恐怖"),
    "racing": ("racing", "race", "driving", "car", "kart", "speed"),
    "survival": ("survival", "island", "zombie", "disaster", "自然 disaster"),
    "simulator": ("simulator", "tycoon", "clicker", "pet", "farming", "obby simulator"),
}
STRATEGIES = {
    "obby": ("w", "wa", "wd", "a", "d", "space", "wait"),
    "fps": ("w", "a", "s", "d", "wa", "wd", "sa", "sd", "wait"),
    "horror": ("w", "a", "s", "d", "wa", "wd", "sa", "sd", "wait"),
    "racing": ("w", "a", "d", "wa", "wd", "wait"),
    "survival": ("w", "a", "s", "d", "wa", "wd", "sa", "sd", "space", "wait"),
    "simulator": ("w", "a", "s", "d", "wait"),
    "unknown": ("w", "a", "s", "d", "wa", "wd", "sa", "sd", "space", "wait"),
}

def classify_game(title, frame):
    """Return (genre_key, confidence, reason); avoid confident guesses from weak visuals."""
    text = re.sub(r"[^a-z0-9 ]+", " ", str(title or "").lower())
    scores = {key: 0 for key in KEYWORDS}
    for genre, words in KEYWORDS.items():
        for word in words:
            if word in text:
                scores[genre] += 3 if " " in word else 2
    winner = max(scores, key=scores.get)
    if scores[winner] > 0:
        total = sum(scores.values())
        confidence = min(0.96, 0.68 + scores[winner] / max(1, total) * 0.28)
        return winner, round(confidence, 2), "Pencere başlığı eşleşmesi"

    # Visual-only clues are deliberately low confidence: generic screenshots are ambiguous.
    if frame:
        hist = frame.get("histogram", ())
        edge = float(frame.get("edge_level", 0))
        spatial = frame.get("spatial", ())
        if hist and spatial:
            red, green, blue = sum(hist[:4]), sum(hist[4:8]), sum(hist[8:12])
            total = max(1, red + green + blue)
            green_ratio = green / total
            color_spread = len(set(spatial)) / max(1, len(spatial))
            if edge > 7 and color_spread > .62:
                return "obby", 0.38, "Görsel ipucu: yoğun kenar ve renk değişimi"
            if green_ratio > .48:
                return "survival", 0.34, "Görsel ipucu: geniş yeşil alanlar"
            if edge < 2.5 and max(red, green, blue) / total > .55:
                return "racing", 0.30, "Görsel ipucu: düşük detaylı geniş renk alanı"
    return "unknown", 0.0, "Yeterli ipucu bulunamadı"
