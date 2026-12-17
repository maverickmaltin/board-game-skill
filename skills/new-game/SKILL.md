---
name: new-game
description: "Come up with a whole board game from one sentence and make it ready to print: the idea, the name, the goal, the board, every card and piece, and the rules, all in one PDF to print at home. A game about literally anything (my cat stealing socks, our office, a trip to Japan, dinosaurs at a wedding). Use for /new-game, \"make me a board game\", \"turn this into a board game\", \"design a game about\", \"game night idea\", \"a printable game\"."
argument-hint: "[one sentence: what the game is about]"
---

# /new-game

One sentence in, a whole game out. "A game about my cat stealing socks" becomes Sock Bandit: a name,
a goal, a board with its own spaces, a deck of cards, pawns, counters, a die, and rules anyone can
learn in five minutes, all in one PDF they print at home. It's the first step of the pack. The other
skills work on the board (`/board`), the cards and pieces (`/cards`), the rules (`/rules`), and make
a roast deck about their friends (`/roast-deck`).

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/boardgame.py" new "Sock Bandit" --idea "a game about my cat stealing socks"
```

If `${CLAUDE_SKILL_DIR}` isn't filled in, it's `~/.claude/skills/new-game/boardgame.py`. It remembers
the game they're on, so the other skills pick it up. Each game gets its own folder in
`~/Documents/Board Games/` (the `NEW` line). The whole game lives in that folder's `game.json`:
read `game-format.md` (next to the tool) before you write one. It's free: no account, no credits.

## 1. The sentence

If they gave you a sentence, that's enough: don't ask anything, go to step 2. If they didn't, ask for
one ("What's the game about? One sentence, anything at all."). Only if they mention them, take who
it's for (kids, family, friends, a party), how many players, and how long. Otherwise make it 2 to 4
players, about 20 minutes, ages 8 and up. Ask whether they print on Letter or A4 paper only if you
can't tell where they live, and put it in `"paper"`.

## 2. Design the whole game

Think like a game designer for a minute, then write it all down. A good game from one sentence has:

- **A twist on the theme.** Who are the players, what do they want, what's in their way? "Cats
  stealing socks": you're the cat, the socks are the prize, the vacuum and the humans are the danger.
  Use their exact words and in-jokes (the cat's real name, the street, the office). That's what makes
  it theirs.
- **The board that fits.** A race or a journey: a `track`. Collecting or laps: a `loop`. Exploring,
  hunting, hiding: a `grid`. Travel between places: a `map`. Just cards: `none`.
- **Three to five special spaces**, named after the theme (the Sock Drawer, not "Draw a card"): one
  that's good, one that hurts, one that draws a card, maybe one for a choice. Two to four arrows on a
  track: shortcuts up, slides back.
- **A deck that tells the story.** 15 to 30 cards with funny, theme titles, each one doing something
  simple (move, miss a turn, roll again, swap, take a token). About 2 good cards to 1 bad one.
- **One thing to collect or decide**, so it's not only luck: tokens to spend on a re-roll, a choice of
  path, cards to keep for later. Keep it to one.
- **A clear end and a tie-break.** "First to the Cat Bed wins. Tie? Most socks wins."
- **A name and a tagline** that make people want to play. Short and a little silly beats clever.

Then write `game.json` in the game's folder (replace the template: no "(example)" left), every field
from `game-format.md`: name, idea, tagline, players, minutes, ages, style, paper, goal, the board and
its kinds, the decks, the pawns (one per player, named after the theme), tokens, dice and the rules.
Give spaces and cards their `move`, `skip`, `again`, `draw` or `to` so the playtest can play them.
Anything else a card does (take a token, swap places) goes in its words.
Write the rules the way `/rules` says: short steps, plain words, a turn told as a tiny story, and a
60-word "read this out to teach it".

## 3. Check it, playtest it, print it

```bash
python3 "${CLAUDE_SKILL_DIR}/boardgame.py" check
python3 "${CLAUDE_SKILL_DIR}/boardgame.py" playtest
python3 "${CLAUDE_SKILL_DIR}/boardgame.py" print
```

- **check** draws the whole game without saving it and lists what's wrong: text that doesn't fit, a
  space that draws from a deck that isn't there, "(example)" text left from the template, rules that
  take too long to read. Fix every `FIX` line in `game.json` and run it again until it says `READY`;
  fix the `CHECK` lines too unless there's a reason not to.
- **playtest** (tracks and loops) plays it a few thousand times to see how long it really takes and
  which spaces get landed on. If it's well over or under the minutes on the box, change the board
  (fewer spaces, more shortcuts, two dice) or the box, and run it again.
- **print** makes the one PDF: the cover, a page on how to print and make it, the rules, the board,
  the cards with their backs, and the pieces (pawns to fold, tokens, a die to fold). The `PAGES`
  lines say which pages are which, and `PREVIEW` is a picture of every page. If it still lists `FIX`
  lines, fix them and print again.

## 4. Look at it

Look at `preview.png` yourself, then up close: `look board`, `look rules`, `look cards`, `look
backs`, `look pieces`, `look cover` (each makes big pictures, in the game's `look` folder, of the game
as `game.json` has it now). Check what a player would notice:

- The board: every space readable, arrows not hiding numbers, the key (the colour of every space and
  what it does) all there.
- The cards: every title and every line readable, nothing cut off.
- The rules: one page, easy to scan.

Fix anything off in `game.json`, then `check` and `print` again.

## 5. Hand it over

Show them the PDF's path and the preview, then tell them about their game in a few lines: the name
and tagline, how you win, what makes it fun, and how long it plays (from the playtest). Then the
printing in plain words, from the `PAGES` lines: print at 100% ("Actual size"), the board pages
one-sided, the card pages two-sided ("flip on long edge") if their printer can, card stock if they
have it, then cut, fold and tape. It's about 30 minutes with scissors.

Offer what's next:

- `/board`: change the board (bigger, a different shape, new spaces, their own places on it).
- `/cards`: more cards, new pieces, or real pictures on the cards.
- `/rules`: change a rule, or make it simpler for kids.
- `/roast-deck`: a deck about their friends, with every inside joke on a card.

## Pictures (only if they ask)

The game prints with clean icons and needs no pictures. If they want real art, `boardgame.py art`
lists every slot (the box cover, each deck, each card, each pawn) with a prompt to paste into any
image app they like (ChatGPT, Gemini, or anything else). If an image tool is connected here and costs
credits, say the cost and ask before making anything. Put each picture in with
`boardgame.py art SLOT picture.png`, then `print` again and look at it.

## The lines it won't cross

- **Their own game.** It makes an original game. It doesn't copy a real game's name, board, art or
  rules ("a race with shortcuts and slides" is fine, a copy of a famous board isn't), and it doesn't
  put real brands or characters on it. If they ask for a game "like" a famous one, take the idea
  (trading, racing, bluffing) and make it theirs.
- **Kind to real people.** If the game is about real people (the office, the family), it teases, it
  doesn't wound: nothing about bodies, health, money trouble or who someone loves. For a proper roast,
  that's `/roast-deck`, with its own safety net.
- **It stays on their computer.** The game is one folder on their computer. Nothing gets posted,
  sent or bought.

The last line is the question: **want to change anything, or shall I make a roast deck for your
game night too?**
