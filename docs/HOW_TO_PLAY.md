# How to play

[Back to the README](../README.md)

Knock your opponent's health to zero, or have more health when time runs out.
Default keys are shown; all of them can be changed in **Settings > Controls**.

## The screen

![The fight screen](images/roundhouse.png)

- **Health bars** (top left and top right). Everyone starts with 100.
- **Round timer** (top middle). `--` means no time limit, as in the Dojo and Spar.
- **Round pips** under each health bar: one fills for each round won.
- **DASH meter:** two blue blocks, one per dash. When both are used it counts
  down the 20 seconds until they return.
- **AIR HIT meter:** says READY, or counts down the 5 seconds until the next
  jumping punch or flying kick.

## Moving

| Move | Keys | Notes |
|---|---|---|
| Walk | A / D | |
| Sprint | Hold Left Shift + A or D | Needed for the leaping attacks |
| Jump | W | Jump up through any platform from below |
| Duck | Hold S | Punches and roundhouses pass over you; normal kicks and sweeps still hit |
| Drop down | Double-tap S on a platform | |
| Dash | Double-tap A or D | A quick burst, on the ground or in the air. Two uses, then a 20 second wait. Dashes refill every round. |

Fighters are solid: you cannot walk through each other. Platforms never move.

## Attacking

| Attack | Keys | Damage | Notes |
|---|---|---|---|
| Punch | G | 6 | Fast. Each press is one punch; holding does not repeat. |
| Kick | V | 11 | Slower, reaches further. |
| Roundhouse | G, G, V | 18 | The combo. See below. |
| Sweep | Hold S, press V | 8 | Knocks the opponent down. |
| Jumping punch | Sprint, then press and hold G | 8 to 22 | Leaping attack. See below. |
| Flying kick | Sprint, then press and hold V | 10 to 26 | Leaping attack. See below. |

### The combo: punch, punch, kick

Press **G, G, V**. The kick becomes a big spinning **roundhouse** for 18 damage
(30 for the whole string). You do not need exact timing: presses made during a
punch are remembered. If the first punch lands at close range, the rest follows
through before the opponent can recover. Blocking stops all of it.

A punch, a pause, and then a kick gives a normal kick. Nothing else chains:
however the buttons are mashed, the opponent always gets a chance to block after
at most three hits.

### Sweep and knockdown

Duck and kick to sweep the opponent's legs. They fall, lie down and get up,
about a second in total. **A fallen fighter cannot be hurt until they are back
on their feet**, and cannot act either. Jump over a sweep or block it.

### Leaping attacks: jumping punch and flying kick

1. Sprint (hold **Left Shift** and **A** or **D**).
2. Press and **hold** **G** for a jumping punch or **V** for a flying kick.
   A quick tap instead gives the normal punch or kick.

You fly toward the opponent, up to three quarters of the stage, sinking slightly
as you go. **The farther away you start, the harder it hits:** 8 up close to 22
from far away for the jumping punch, and 10 to 26 for the flying kick. The two
share one 5 second cooldown. Once you leap you are committed until you land,
with a short recovery on landing.

- **Dive:** press or hold **S** during the leap to plunge down at a steep angle.
  Holding S carries you down through platforms; a tap lands on the next platform
  below.

### Gravity hits

Leap from a **platform** and strike someone **lower down** for bonus damage:
roughly +8 from the low platforms and +15 from the top one. From a platform you
will fly over a grounded opponent unless you **dive**: dive early for someone
close and later for someone farther away.

A gravity hit turns the lightning violet, flashes the victim violet and pops up
**GRAVITY PUNCH!** or **GRAVITY KICK!**. You can record a voice line for each
pop-up in [Studio > Actions](SCENE_STUDIO.md#actions-callout-voices).

![GRAVITY KICK!](images/gravity_kick.png)

### Heavy hits

The roundhouse and both leaping attacks are heavy hits: sparks burst, the screen
flashes like lightning and rumbles, and the victim flashes red.

## Defending

| Defence | How |
|---|---|
| Block | Hold **Left Alt** on the ground. Blocks every attack completely, from either side, including sweeps and leaping attacks. You cannot block in the air. |
| Duck | Hold **S**. Avoids punches and roundhouses. |
| Jump | **W**. Avoids sweeps. |
| Move | Leaping attacks fly to where you *were* when they started, so moving or jumping makes them miss. |

## Stages

Pick a stage before each fight. The stage decides where the platforms are; the
background is a random photo (see [Customizing](CUSTOMIZING.md#backdrop-photos)).

| Stage | Layout |
|---|---|
| **Rooftops** | Wall to wall floor, two low platforms and one high one in the middle |
| **Courtyard** | Wall to wall floor, one low platform in the middle and two high ones at the sides |
| **Island** | An island in the sea with open water on both sides. One high platform over the middle and two small ones out over the water. |

### Falling off the Island

Walk, dash, leap or get knocked past either end of the island and you fall into
the sea: a **RING OUT**.

- You lose **25 health** and drop back onto the island at your starting spot.
- For 1.5 seconds after coming back you blink and **cannot be hurt**.
- If the fall takes your last health, it is a knockout and you lose the round.
- In the Dojo you fall for free; the dummy loses health like normal.
- Below the floor the island's sides are solid rock, so once you drop below the
  edge you cannot climb back. A dash or leap while still above the floor can
  save you. The small platforms over the water are a risky place to stand.

## Rounds and winning

- A match is **first to 2 round wins** (1 to 3 in Settings), with a 99 second
  round timer (60, 99 or no limit in Settings).
- A round ends at a knockout or when time runs out. On time out, more health
  wins; equal health is a draw and nobody scores.
- The victory screen offers **Rematch** or **Main menu**. Over LAN, both players
  must choose Rematch.
- In LAN games the host's round settings apply.

## Dojo

The Dojo puts you against a dummy that stands still. It respawns at full health
about 1.5 seconds after every knockout, and your knockouts are counted next to
your name. There is no timer and no rounds; press **Esc** and choose **Leave
match** to go back.

## Fights with three or four

LAN rooms can have up to four fighters at once: **Black**, **White**, **Gold**
and **Blue**, each with a coloured mark by their name. Everyone can hit
everyone, and fighters turn to face whoever is nearest.

- **Match:** a round ends when only one fighter is left standing (or the clock
  runs out: then the most health wins).
- **Spar:** no rounds. Knocked-out fighters come back after 1.5 seconds and
  cannot be hurt for a moment; each knockout scores **KO +1** for whoever landed
  the last hit (falls into the sea count too).

See [LAN play](LAN.md) for hosting and joining rooms.
