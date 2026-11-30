"""The stages. Platforms are (x, y, width) and never move. They can be jumped
through from below, landed on from above and dropped through with Down.

"ground" is the stretch of floor (left, right). Without it the floor runs wall
to wall; with it, anyone who goes past either end falls into the sea."""

LEVELS = (
    {"name": "ROOFTOPS", "theme": "rooftops",
     "platforms": ((70, 246, 130), (440, 246, 130), (255, 172, 130)),
     "spawns": (150, 490)},
    {"name": "COURTYARD", "theme": "courtyard",
     "platforms": ((255, 250, 130), (40, 180, 120), (480, 180, 120)),
     "spawns": (190, 450)},
    {"name": "ISLAND", "theme": "island", "ground": (120, 520),
     "platforms": ((250, 196, 140), (14, 252, 84), (542, 252, 84)),
     "spawns": (210, 430)},
)
