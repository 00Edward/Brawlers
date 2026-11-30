# LAN play

[Back to the README](../README.md)

One PC hosts a **room**, and up to seven others on the same home network join
it. Two to four people fight at once; everyone else in the room watches live as
a spectator and waits their turn.

## What you need

- Windows PCs on the **same network**: the same Wi-Fi or the same router.
  Guest Wi-Fi networks often block PCs from seeing each other, so use the main one.
- The game installed on every PC, at the **same version**. Each copy has a
  build number (shown in the top-right corner of the main menu) worked out from
  its code. A room only lets in players on the host's build: anyone else gets
  "Different game version", and the join list marks such rooms **UPDATE
  NEEDED**. To update, choose **UPDATE** on the main menu, which pulls the latest
  version from GitHub and offers to restart. (A copy downloaded as a ZIP cannot
  update itself: download the ZIP again.)

## Hosting a room

1. Main menu: **LAN > HOST**, then choose the kind of room:
   - **SPAR**: a free fight. No rounds and no clock; anyone knocked out gets
     back up after a moment, and knockouts are counted on screen. You can add
     **dummies** (fighters that stand still) to fill the fight.
   - **MATCH**: rounds, a timer and a winner, using your Match Rules settings.
     **The winner stays on** for the next match.
2. In the room screen, set (Left/Right to change):

   | Setting | Meaning |
   |---|---|
   | Stage | Rooftops, Courtyard or Island |
   | Fighters per match | How many people fight at once: 2, 3 or 4 |
   | Room size | How many people can be in the room in total (fighters plus spectators), up to 8 |
   | Dummies (Spar only) | 0 to 3 dummies added to the fight; at most 4 fighters in all |

3. The right-hand panel lists everyone in the room in line order, with who will
   fight and who will watch. The screen also shows this PC's IP address.
4. Choose **START**. A Match needs at least two people; a Spar can start with
   just you and a dummy.

## Joining a room

1. Main menu: **LAN > JOIN**. After a second or two every room on the network is
   listed with its details, for example:

   `192.168.1.20   SPAR   3/6 players   ISLAND   IN GAME`

   That is the host's address, the kind of room, people in the room / room size,
   the stage, and whether a fight is already going. **FULL** means there is no
   space left.
2. Choose a room and press Enter, or type the host's IP address and press Enter.
3. You wait in the room until the host starts. If a fight is already going, you
   come in as a **spectator** and join the line for the next one.

If Windows Firewall asks whether Python can use the network, click **Allow**
with **Private networks** ticked. Do this on every PC, especially the host.

## Fighters and spectators

- The first people in line fight; everyone else **spectates**. Spectators see
  the fight live, with SPECTATING at the bottom of the screen; their keys do
  nothing.
- Each fighter is a colour: **Black**, **White**, **Gold** and **Blue**. The
  health bars show each person's name, with **(YOU)** on your own.
- **After a Match** the host chooses **Next match**: the winner stays on, the
  people who were waiting come in next, and the others go to the back of the
  line. With exactly two people, it is simply a rematch.
- **In a Spar** the host can choose **Rotate fighters** from the Esc menu to
  bring waiting people in.
- If someone leaves mid-fight, a dummy takes their place until the next fight.
- If the **host** leaves, the room closes for everyone.

## During a fight

- Everyone uses **their own keyboard and their own keys**.
- **Esc** opens the menu, but a LAN fight **keeps running** behind it (the
  corner says FIGHT CONTINUES!). Settings can be changed from there.
- The host picks the backdrop photo and everyone sees the same one. If a PC's
  folder does not have that photo, it shows a drawn stage instead; the fight is
  the same.
- Recorded callout voice lines play from each PC's own recordings.

## Troubleshooting

| Problem | Try |
|---|---|
| The room is not in the join list | Type the host's IP address instead. The list relies on a network broadcast that some routers block. |
| Typing the IP does not connect | Check every PC is on the same network. On the host, open Windows Security > Firewall & network protection > Allow an app through firewall, and allow **Python** on **Private** networks. |
| "The room is full" | The host can raise **Room size** in the room screen before starting. |
| "Port 50707 is busy" on the host | Another copy of the game is already hosting on that PC. Close it. |
| "Different game version" / UPDATE NEEDED | Choose **UPDATE** on the main menu on every PC, then restart. The build numbers in the main menu corner must match. |
| "That is not a local network address" | Only home-network addresses (such as 192.168.x.x or 10.x.x.x) are accepted. Playing over the internet is not supported. |
| The connection drops mid-fight | Wi-Fi interference or a PC going to sleep. A wired connection on the host helps. |

## Technical details

- The host runs the whole fight. Everyone else sends their key presses and draws
  what the host sends back, 60 times a second.
- Ports: **TCP 50707** for the room, **UDP 50708** for finding rooms.
- Connections from outside the local network are refused. There is no password,
  so host only on a network you trust.
