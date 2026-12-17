---
name: board
description: "Design the board for a board game: a winding track, a loop, a grid or a map of places, with special spaces named after the theme, shortcuts and slides, a key, and the title, printed across one, two or four pages that tape together. Use for /board, \"design the board\", \"make the game board\", \"change the board\", \"bigger board\", \"add spaces\", \"a map board\"."
argument-hint: "[what to change, or what the board should be]"
---

# /board

The board, designed and drawn: the path, every space named after the theme, the shortcuts and the
slides, the key that says what each space does, and the title across the top. It prints over one,
two or four pages that line up and tape together. It's part of the board game pack: `/new-game`
comes up with the whole game from one sentence, and this skill is for making the board better.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" status
```

It's the `/new-game` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/new-game/boardgame.py`. It works on the game they're on (`status` says which;
`--game "Name"` picks another, `list` shows them all). The board lives in the `board` part of the
game's `game.json`: read `game-format.md` in the new-game folder before you change it.

No game yet? Ask for the one sentence it's about and follow `/new-game` to make the whole game first
(a board on its own can't be played). Then come back here.

## 1. What they want

Read `game.json` and look at the board as it is (`look board`). Then do what they asked. If they
just said "design the board" or "make it better", look for what would make it more fun to play, and
say what you'd change before you change it:

- **The right shape.** A race or a journey is a `track`. Laps or collecting is a `loop`. Exploring or
  hunting is a `grid`. Travelling between places is a `map`. Changing the shape can mean changing
  the rules too: say so, and offer `/rules`.
- **The right length.** 30 to 50 spaces for a track, 24 to 36 for a loop. Longer is slower.
- **Spaces that matter.** About a third special, spread out, never three bad ones in a row. Name every
  kind after the theme ("Sock Drawer", "Vacuum!") with an icon that fits, and say what it does in
  one short sentence.
- **Shortcuts and slides** (track and loop): two to five arrows, some forward, some back. Put a slide
  near the end, and a shortcut early on for whoever's behind.
- **Their own places.** On a `map` or a `grid`, use real places from their life if the game is about
  them: their street, the office kitchen, Grandma's house.
- **Size**: `small` is one page, `medium` two pages side by side (the default), `big` four pages for a
  table-size board, plus a small page that shows how they fit together. Bigger boards have bigger
  spaces, not more of them.
- **The rules match the board.** A new shape or new places means new rules: where you start and win,
  the laps, the spaces. `check` flags a finish or a lap count the rules don't mention, and a space the
  rules name that isn't on the board any more.
- **On a map or a grid**, there are no arrows: a map has paths, and a card's `to` is a place's name (a
  square like `E4` on a grid). Say in the rules how you move (one place for each pip? along the paths?
  can you pass through?).

## 2. Change it

Edit the `board` part of `game.json` (and `rules` if the board changes how you play). Give every
special kind its effect (`move`, `skip`, `again`, `draw`) so the playtest can play it. Then:

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" check
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" playtest
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" look board
```

Fix every `FIX` line from `check`. On a track or a loop, `playtest` says how long a game takes and how
often each space gets landed on: if a space hardly ever gets landed on, move it; if the game runs
long, shorten the board or add shortcuts. `look board` draws the whole board as `game.json` has it
now, as one big picture.

## 3. Look at it

Look at the picture before you show them:

- Every space readable, its number or its name, and the start and finish easy to find.
- Arrows clear from start to end, not hiding a space's number.
- The key: every kind of space, with its colour and what it does.
- The title and the tagline not crowded.

Then make the whole game again with `print` (the board's pages change, so the page numbers do too).

## 4. Hand it over

Show them the board picture and the PDF's path. Say how it goes together: the `PAGES` line for the
board, printed one-sided at 100% ("Actual size"); the first page shows how the pages fit; trim the
white edge where pages meet, line them up and tape them on the back. Glued onto a flattened cereal
box it's stiff like a real board.

## The lines it won't cross

- **An original board.** No copy of a famous game's board, its look, or its names.
- **It stays on their computer.** Nothing gets posted or sent.

The last line is the question: **want to change anything else on the board, or shall we look at the
cards?**
