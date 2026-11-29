# LAN play

[Back to the README](../README.md)

Two PCs on the same home network play one match: one hosts, the other joins.

## What you need

- Two Windows PCs on the **same network**: the same Wi-Fi or the same router.
  Guest Wi-Fi networks often block PCs from seeing each other, so use the main one.
- The game installed on both, from the **same version** of this repository
  (see [Quick start](../README.md#quick-start)). If the versions differ, the
  join is refused with "Different game version". Update with `git pull` in the
  game folder, or download the ZIP again.

## Starting a match

1. **Host:** choose **HOST LAN GAME** and pick a stage. The screen says
   "Waiting for an opponent" and shows this PC's IP address (for example
   `192.168.1.20`). The host plays **Black**.
2. **Joiner:** choose **JOIN LAN GAME**. After a second or two the host appears
   as **Join game at 192.168.1.20**; select it and press Enter. If it does not
   appear, type the IP address shown on the host's screen and press Enter. The
   joiner plays **White**.
3. **Windows Firewall:** the first time, Windows may ask whether Python can use
   the network. Click **Allow** and make sure **Private networks** is ticked.
   Do this on both PCs.

The match starts as soon as the joiner connects.

## During the match

- Each player uses **their own keyboard and their own key bindings** (the
  normal single-player keys).
- The host's settings for rounds and round time apply.
- **Esc** opens the menu, but a LAN fight **keeps running** behind it (the
  corner says FIGHT CONTINUES!). Settings can be changed from there.
- The host picks the backdrop photo and both PCs show the same one. If the
  joiner's folder does not have that photo, the joiner sees a drawn stage
  instead; the fight is the same.
- Recorded callout voice lines play from each PC's own recordings.
- After the victory screen, both players must choose **Rematch** to play again.
- If either player leaves or the connection drops, the other sees
  **DISCONNECTED** and returns to the main menu.

## Troubleshooting

| Problem | Try |
|---|---|
| The host is not in the joiner's list | Type the host's IP address instead. The list relies on a network broadcast that some routers block. |
| Typing the IP does not connect | Check both PCs are on the same network. On the host, open Windows Security > Firewall & network protection > Allow an app through firewall, and allow **Python** on **Private** networks. |
| "Port 50707 is busy" on the host | Another copy of the game is already hosting on that PC. Close it. |
| "Different game version" | Update both PCs to the same version of this repository. |
| "That is not a local network address" | Only home-network addresses (such as 192.168.x.x or 10.x.x.x) are accepted. Playing over the internet is not supported. |
| The connection drops mid-fight | Wi-Fi interference or a PC going to sleep. A wired connection on the host helps. |

## Technical details

- The host runs the whole fight; the joiner sends its key presses and draws what
  the host sends back, 60 times a second.
- Ports: **TCP 50707** for the match, **UDP 50708** for finding hosts.
- Connections from outside the local network are refused. There is no password,
  so host only on a network you trust.
