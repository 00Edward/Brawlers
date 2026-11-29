"""The two stages. Platforms are (x, y, width) and never move. They can be jumped
through from below, landed on from above and dropped through with Down."""

LEVELS = (
    {"name": "ROOFTOPS", "theme": "rooftops",
     "platforms": ((70, 246, 130), (440, 246, 130), (255, 172, 130)),
     "spawns": (150, 490)},
    {"name": "COURTYARD", "theme": "courtyard",
     "platforms": ((255, 250, 130), (40, 180, 120), (480, 180, 120)),
     "spawns": (190, 450)},
)
