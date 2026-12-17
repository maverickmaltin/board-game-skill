---
name: rules
description: "Write the rules for a board game so anyone can learn it in five minutes: one page with the goal, the setup, a turn in a few steps, every space and card explained, how it ends, a turn told as an example, a quick reference, and a short bit to read out loud to teach it. Checks the reading time and plays the game to make sure it works. Use for /rules, \"write the rules\", \"rulebook\", \"explain how to play\", \"make the rules simpler\", \"rules for kids\", \"house rules\"."
argument-hint: "[what to change, or a game to write the rules for]"
---

# /rules

Rules anyone can learn in five minutes. One page: what the game is, how to win, how to set up, what
you do on your turn, what every space and every card does, how it ends, a turn told as a tiny story,
a quick reference box, and 60 words to read out loud so one person can teach the table. The tool
counts the reading time and puts "Learn it in N minutes" at the top, and the playtest plays the game
thousands of times to make sure the rules actually work. It's part of the board game pack:
`/new-game` makes the whole game from one sentence, and this skill makes the rules clear.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" status
```

It's the `/new-game` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/new-game/boardgame.py`. It works on the game they're on (`status` says which;
`--game "Name"` picks another). The rules are the `rules` part of the game's `game.json`, with `goal`
at the top: read `game-format.md` in the new-game folder before you change them.

A game they invented themselves, or house rules, with nothing made yet? Make a game for it with
`boardgame.py new "Name"`, write what they told you into `game.json` (the board, the cards, the
rules), and carry on here. Ask about anything that's missing or unclear, like how it ends or what
happens on a tie, rather than guessing.

## 1. What makes rules learnable in five minutes

- **The goal first, in one line.** "Be the first cat to reach the Cat Bed." Everything else serves it.
- **Plain words, short sentences.** One idea per sentence, under 20 words when you can (`check` flags
  anything over 28). Say "you", not "the active player". Name things the way the board and the cards
  do, exactly.
- **Setup in seven steps or fewer**, in the order you'd do them, ending with who goes first (make it
  fun: "whoever last pet a cat goes first").
- **A turn in three to five steps.** If a turn needs more, the game is too complicated: simplify the
  game, not just the words, and say so.
- **Don't repeat what's printed.** The tool adds "What's in the box", every space (from the board's
  `does` lines) and every deck (from its `how`) on its own. Make those lines right instead.
- **How it ends, exactly**, and the tie-break. Do you need the exact roll to finish?
- **"Good to know"**: up to four answers to the questions people will ask mid-game (can two pawns
  share a space? what if the cards run out?).
- **A turn, for example**: a tiny story with real numbers and names from the game. "Tabby rolls a 3,
  lands on the Sock Drawer, takes a sock and draws Zoomies!..." It teaches faster than any rule.
- **A quick reference** (`quick`): the turn in up to four short lines, for the box at the bottom.
- **"Read this out to teach it"** (`teach`): the whole game in about 60 words, said the way you'd say
  it to friends at the table.
- **For kids**: shorter words, fewer choices, no reading on the cards they can't do, and say what age
  it's for in `ages`.

## 2. Write them, then check them

Edit `rules` and `goal` in `game.json` (and a space's `does` or a deck's `how` if that's where the
fix belongs). Then:

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" check
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" playtest
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" look rules
```

- **check** gives the word count and the reading time, and flags long sentences, decks the rules never
  say when to draw, spaces with no `does`, and rules that run past one page. Fix every `FIX` line,
  and get the reading time to about 3 minutes or less (under 600 words), so with a turn of practice
  anyone has it in five. The rules page says "Learn it in N minutes": the reading time plus a minute
  to try a turn.
- **playtest** (tracks and loops) plays it a few thousand times. If games never end, or run far longer
  than the box says, the rules have a hole (a loop of go-backs, a finish that's too hard to reach):
  fix the game, then the rules.
- **look rules** shows the rules page big. Look at it: it should fit on one page, easy to scan, with
  the headings in order.

Then read the rules once as a new player would, start to finish, and play the first three turns in
your head using only what's written. Anything you had to guess is a missing rule: add it.

## 3. Hand it over

`print` makes the whole game again. Show them the rules page and the reading time, and the "read this
out to teach it" lines. Offer to make them simpler, or a kids' version.

## The lines it won't cross

- **Their game, in their words.** It writes the rules for their game; it doesn't copy a real game's
  rulebook.
- **It stays on their computer.** Nothing gets posted or sent.

The last line is the question: **want anything simpler, or shall we print it?**
