---
name: cards
description: "Make every card and piece for a board game, ready to print: the decks (each card with a title, a picture or icon, what it does and a matching back), the pawns that fold to stand up, the tokens, and a die to fold. Use for /cards, \"make the cards\", \"more cards\", \"card ideas\", \"game pieces\", \"pawns\", \"tokens\", \"a custom die\", \"pictures on the cards\"."
argument-hint: "[what cards or pieces to make or change]"
---

# /cards

Every card and every piece, ready to cut out. The decks, nine cards to a page, each with its title,
a picture or an icon, what it does and the deck's name, plus backs that line up behind them when you
print two-sided. Pawns that fold so they stand up, one for each player, named after the theme.
Tokens for anything you collect. A die to fold, normal or with its own faces. It's part of the board
game pack: `/new-game` makes the whole game from one sentence, and this skill makes the cards and
pieces better.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" status
```

It's the `/new-game` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/new-game/boardgame.py`. It works on the game they're on (`status` says which;
`--game "Name"` picks another). The cards are the `decks` part of the game's `game.json` and the
pieces are `pieces`: read `game-format.md` in the new-game folder before you change them.

No game yet? Ask what the game is about and follow `/new-game` first. Cards for a game they already
own, or a card game of their own with no board? Make a game with `"layout": "none"` in `board`: then
it's just the cards.

## 1. The cards

Read `game.json`, then do what they asked. When you write cards:

- **Titles that are funny or vivid**, about 18 letters ("Zoomies!", "The Dog Did It").
- **Text that says exactly what happens**, with the number: "Move ahead 4 spaces", not "Move ahead".
  Under 25 words, a bit of story first if it fits ("You tear down the hall. Move ahead 4 spaces.").
- **A mix**: about 2 good cards to 1 bad, a few that make players choose or deal with each other
  (swap places, steal a token, everyone else goes back 1). The best cards make someone groan or laugh
  at the table.
- **Copies, not just variety.** `count` prints copies: 15 to 30 cards in a deck, with the plain ones
  three or four times and the wild ones once or twice. Nine cards fill a page.
- **Every deck gets a `how`**: when you draw one and what you do with it.
- **Give each card what it does** (`move`, `skip`, `again`, `to`) so the playtest can play it.
- **Icons**: pick one that fits each card from `game-format.md` (`boardgame.py icons` lists them).
  Emoji don't print.

## 2. The pieces

- **Pawns**: one for every player, up to the most players, each named after the theme (Tabby,
  Midnight, Ginger) with its own colour and icon. Names up to about 12 letters.
- **Tokens**: only if the game uses them (money, points, lives, socks), with enough for everyone.
  `value` puts a number on them.
- **Dice**: `0` if the game has none. A special die can have its own faces: numbers print as dots, an
  icon name prints that icon, and a short word gets written on.

## 3. Check and print them

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" check
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" look cards
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" look card "Zoomies!"
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" print
```

Fix every `FIX` line. A `CHECK` saying a card's words only fit small, or run over 30 words, means cut
them. `look cards` shows the card pages big, as `game.json` has them now, and `look backs` their
backs; `look card "Title"` shows one card and its back up close; `look pieces` shows the pawns, tokens
and die. Look at them yourself: every title and line
readable, nothing cut off, the icons right for the cards. Then `print` makes the whole game again.

## 4. Pictures on the cards (only if they ask)

The cards print with icons and need no pictures. For real art, `boardgame.py art` lists every slot:
one picture for a whole deck (`card-sock-cards`), or one for a single card
(`card-sock-cards-zoomies`) that wins over the deck's, plus pawns and the box cover. Each comes with
its shape and a prompt to paste into any image app (ChatGPT, Gemini, or anything else). If an image
tool is connected here and costs credits, say the cost and ask before making anything. Add each
picture with `boardgame.py art SLOT picture.png` (JPG, PNG, or an iPhone photo on a Mac), then `print`
and `look card "Title"` to check it.

## 5. Hand it over

Show them a card page and the pieces, and the PDF's path. Tell them how to make them, from the
`PAGES` lines:

- **Cards**: print the card pages two-sided, "flip on long edge", and every card gets its back. With
  a one-sided printer, print just the fronts (the `PAGES` line lists them): plain white backs work.
  Card stock (about 200 g/m², 110 lb) feels real. Cut along the light lines; a paper trimmer does a
  whole row at once. Card sleeves with an old playing card behind each one feel like the real thing.
- **Pawns**: cut out, fold in the middle (pictures outside), glue the halves together and fold the
  pale ends out opposite ways so it stands.
- **The die**: cut round the outside, fold every line and glue the grey tabs inside. Or use any die.

## The lines it won't cross

- **Original cards.** No copies of a real game's cards, names or art, and no real brands or
  characters.
- **It stays on their computer.** Nothing gets posted, sent or bought.

The last line is the question: **want more cards, or different ones?**
