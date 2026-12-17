# Sample run: one sentence to a game you can print, plus a roast deck

This is one full run of the pack, from "a game about my cat stealing socks" to a 14-page PDF, then a
roast deck for a game night. The tool output is shown as it printed (folders shortened), and every
picture here is a page of the real PDFs. Nothing was generated with AI and no credits were spent: the
game prints with the tool's own icons.

The friends in the roast deck are made up, so every name is marked (sample), and their two faces are
cartoon stand-ins drawn by a script. In a real deck, those are photos of your friends.

## 1. `/new-game a game about my cat stealing socks`

Claude designs the whole game from the one sentence, writes it into `game.json`, then checks it,
plays it and prints it.

| | |
|---|---|
| Name | **Sock Bandit**: "Steal the socks. Blame the dog." |
| Goal | Be the first cat to sneak all the way to the Cat Bed. |
| Players | 2 to 4, ages 6+, about 15 minutes |
| Board | A winding track of 40 spaces, from the Laundry Room to the Cat Bed |
| Spaces | Sock Drawer (take a sock, draw a card), Vacuum! (back 3), Sunbeam (miss a turn), Laundry Basket (roll again), and Curtains & Stairs: 2 climbs up, 2 slides down |
| Cards | 19 Sock Cards, 8 kinds (below) |
| Pieces | 4 cat pawns (Tabby, Midnight, Ginger, Snowball), 21 socks and a die to fold |
| The twist | Socks are a currency: hand back 2 to roll again, once a turn |

```
$ boardgame.py new "Sock Bandit" --idea "a game about my cat stealing socks"
NEW        ~/Documents/Board Games/sock-bandit
GAME       game.json is a template, with (example) wherever your game goes.
NEXT       Write the whole game into game.json, then run: boardgame.py check

$ boardgame.py check
OK         The rules are 395 words: about 2 minutes to read, so the rules page says "Learn it in 3 minutes".
OK         19 cards in 1 deck: 3 pages (6 with their backs).
OK         A track of 40 spaces, 16 of them special, and 4 arrows.
OK         14 pages in all.
READY      It all fits. Next: boardgame.py print (and playtest, to time it)

$ boardgame.py playtest
PLAYED     2000 games with 4 players and 1 die.
LENGTH     A game takes 9 rounds on average (each player once a round): 7 in a quick one, 12 in a long one, 16 at the very most.
TIME       About 14 minutes with 4 players (at about 23 seconds a turn).
OK         That's close to the 15 minutes on the box.
LANDINGS   Times someone lands on each special space in a game: Sock Drawer 6.4, Curtains & Stairs 4.3, Vacuum! 2.6, Laundry Basket 2.2, Sunbeam 2.1.
CARDS      The playtest follows 13 of 19 cards (the ones with move, to, skip or again). The rest count as doing nothing here.

$ boardgame.py print
PDF        ~/Documents/Board Games/sock-bandit/sock-bandit.pdf  (14 pages, 0.3 MB)
PAGES      The cover: page 1. Optional. It's the front of the box.
PAGES      How to print: page 2. Start here.
PAGES      The rules: page 3. Plain paper.
PAGES      The board: pages 4-6. Plain paper (thicker is better). One-sided.
PAGES      The cards: pages 7-12. Fronts on pages 7, 9 and 11. Two-sided printer: print pages 7-12 two-sided (flip on long edge), and each card gets its back. One-sided: print just 7, 9 and 11.
PAGES      The pieces: pages 13-14. Card stock if you have it. One-sided.
PREVIEW    ~/Documents/Board Games/sock-bandit/preview.png (every page, small).
NEXT       Look at the preview, then open the PDF and print it at 100% (Actual size).
```

The whole PDF: the box cover, how to print, the rules, the board (a page that shows how the halves
fit, then the two halves), the cards with their backs, and the pieces.

![Every page of the PDF](sock-bandit-preview.jpg)

## 2. `/board`

The board, as it prints across two pages taped together. Every special space has its theme's name and
icon, the arrows are the curtains (up) and the stairs (down), and the key at the bottom says what
every space does, so nobody needs the rules open. `boardgame.py look board` shows Claude the whole
board up close before you print it.

![The Sock Bandit board](sock-bandit-board.jpg)

## 3. `/cards`

| Card | What it says | How many |
|---|---|---|
| Zoomies! | You tear down the hall. Move ahead 4 spaces. | 3 |
| Odd Sock | One sock, no pair. Move ahead 2 spaces. | 3 |
| Treat Time | Someone shook the treat bag. Roll again. | 3 |
| Hairball | Hack. Hack. HACK. Miss your next turn. | 2 |
| The Dog Did It | Blame the dog! Every other cat goes back 1 space. | 2 |
| Caught! | Busted mid-steal. Go back 3 spaces and give a sock back. | 2 |
| Sock Swap | Swap places with any cat you can see. | 2 |
| Double Socks | A matching pair! Take 2 more socks. | 2 |

Nine cards to a page, each page followed by its backs, lined up for a two-sided printer.

![A page of Sock Cards](sock-bandit-cards.jpg)

## 4. `/rules`

One page: the goal, what's in the box, the setup, a turn in three steps, every space and card, how it
ends, a turn told as an example, a quick reference, and a few lines to read out loud to teach the
table. The tool counts the reading time (395 words, about 2 minutes) and the badge says "Learn it in
3 minutes".

![The rules page](sock-bandit-rules.jpg)

## 5. The hand-over

> Your game is ready: **Sock Bandit**, "Steal the socks. Blame the dog." You're a house cat racing to
> the Cat Bed, stealing socks on the way. Sock Drawers give you a sock and a card, the Vacuum sends
> you running back, Sunbeams make you nap, and two socks buy you a re-roll. I played it 2,000 times:
> about 14 minutes with 4 players.
>
> It's one PDF, 14 pages: `~/Documents/Board Games/sock-bandit/sock-bandit.pdf`. Print it at 100%
> ("Actual size"). The board pages one-sided, then tape the two halves together. The card pages
> two-sided ("flip on long edge") so every card gets its back, on card stock if you have it. Then cut,
> fold the pawns and the die, and tape. About 30 minutes with scissors.
>
> **Want to change anything, or shall I make a roast deck for your game night too?**

## 6. `/roast-deck`

The message, word for word:

> It's Tess, Malik, Rosa and Dev. Tess drove 40 minutes to the wrong airport for her own
> birthday trip, and the Great Lasagna Incident of 2019. Malik replied 'love you too' to his boss on
> the work chat, cried at a car insurance ad, sang the wrong song for the whole karaoke night and
> nobody stopped him, and he's been between jobs since March and calls it 'consulting'. Rosa is still
> in the group chat with her ex's mom, says 'I don't need directions, I have vibes', and has 11,000
> unread emails and says it's a system. Dev always says 'trust me, I'm basically a chef' and then
> burns toast, and paid $14 for a 'limited edition' rock. Photos of Tess and Dev attached.

Claude splits it into 11 things, one card for each, and checks that every single one is on a card.
The check also flags the one that might really sting:

```
$ boardgame.py new "Friday Night Roast" --roast
$ boardgame.py check
OK         All 11 things you were given are on a card.
OK         Cards per person: Tess (sample) 3, Malik (sample) 4, Rosa (sample) 3, Dev (sample) 3.
CHECK      These touch things that can really sting: card 13 (money and work: "between jobs"). Ask about each one by name when you hand the deck over, and keep it only if that person laughs about it too. Until they say yes, mark its material "skip": true and leave its card out.
```

So that one waits for a yes, and the other 10 go on cards:

```
$ boardgame.py check
OK         All 10 things you were given are on a card.
OK         Left out on purpose ("skip"): 11 (Malik (sample)). Ask about it by name when you hand the deck over.
OK         Cards per person: Tess (sample) 3, Malik (sample) 3, Rosa (sample) 3, Dev (sample) 3.
OK         12 roast cards, plus 7 game cards (how to play, the card types, Not Tonight and Best Sport): 19 in all.
READY      It all fits. Next: boardgame.py print

$ boardgame.py photo "Tess (sample)" tess.png
ADDED      ~/Documents/Board Games/friday-night-roast/photos/tess-sample.png: on every card about Tess (sample) (not the guessing ones, which would give it away).
$ boardgame.py photo "Dev (sample)" dev.heic
ADDED      ~/Documents/Board Games/friday-night-roast/photos/dev-sample.jpg: on every card about Dev (sample) (not the guessing ones, which would give it away).

$ boardgame.py print
PDF        ~/Documents/Board Games/friday-night-roast/friday-night-roast.pdf  (7 pages, 0.5 MB)
PAGES      How to play and print: page 1. Start here.
PAGES      The cards: pages 2-7. Fronts on pages 2, 4 and 6. Two-sided printer: print pages 2-7 two-sided (flip on long edge), and each card gets its back. One-sided: print just 2, 4 and 6.
```

A page of the deck. The guessing cards have the answer upside down at the bottom, and no face, so
they don't give it away:

![A page of roast cards](roast-deck-cards.jpg)

The first page: how to play in five lines, and how to print it. Everyone also gets a Not Tonight card
with their name on it, to skip one card about them, no questions asked.

![How to play the roast deck](roast-deck-how-to-play.jpg)

The hand-over:

> **Friday Night Roast** is ready: 19 cards, 7 pages,
> `~/Documents/Board Games/friday-night-roast/friday-night-roast.pdf`. Three cards on each of them,
> Tess's and Dev's faces on theirs, plus a Not Tonight card for everyone and the Best Sport card.
>
> How to play: draw a card and read it out loud. Do what it says, and whoever it's about keeps it.
> When the pile runs out, whoever kept the most wins Best Sport.
>
> One thing I left out: Malik "consulting" since March. Work stuff can really sting, so I'd only put
> it in if Malik jokes about it himself. Does he? Say yes and I'll add his card.
>
> Print it at 100% ("Actual size"), the card pages two-sided ("flip on long edge"), on card stock if
> you have it, then cut along the light lines. Keep it face down until game night, so nobody reads
> ahead.
>
> **Want more cards on anyone, or is it ready for game night?**
