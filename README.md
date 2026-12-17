# The Board Game skill

**Turn Claude into your own board game company. It makes a game about literally anything, ready to
print.** It's completely free, and it's not just one skill. It's 5 of them, and every one does a
different job:

- **It comes up with the whole game from one sentence.** "A game about my cat stealing socks" becomes
  a name, a goal, a board, a deck of cards, the pieces and the rules.
- **It designs the board.** A winding track, a loop, a grid or a map, with spaces named after your
  theme, shortcuts and slides, and a key that says what every space does.
- **It makes every card and piece.** The cards with their backs, pawns that fold to stand up, tokens,
  and a die to fold.
- **It writes the rules, so anyone can learn it in five minutes.** One page, with a turn told as an
  example and a few lines to read out loud to teach the table. It checks the reading time and plays
  the game thousands of times to make sure it works.
- **The roast deck.** Give it your friends' names, your inside jokes and your most embarrassing
  stories, and it puts every single one on a card. So every time someone draws a card, somebody at
  the table gets exposed.

And it puts the whole thing in one file you can print at home.

Free and MIT, no API key, no credits. Pictures are optional: every game prints with clean icons, and
if you want real art, it gives you a prompt for every picture to make in any image app you like.

## Install in 30 seconds

1. Open the **Claude desktop app** and choose **Code**. Under the message box, keep **Local** picked
   and choose a folder.
2. Paste this in and press Enter:

```
https://github.com/maverickmaltin/board-game-skill
Install this skill, then confirm /new-game works.
```

Just the link and "install this skill" works too. Then start a new Code chat and type `/new-game`,
with one sentence about your game.

You need a paid Claude plan (Pro or higher), because the Code tab isn't on the Free plan. It has to
be **Code**: pasting the link into a normal chat doesn't install anything.

### What "install this skill" does

It puts the 5 skill folders in `~/.claude/skills/`, where Claude Code finds your skills in every
session. On a Mac, Linux, or Windows with Git Bash, that's one command, and it doesn't need Git:

```bash
mkdir -p ~/.claude/skills && cd ~/.claude/skills && curl -fsSL https://github.com/maverickmaltin/board-game-skill/archive/refs/heads/main.tar.gz | tar -xz && cp -R board-game-skill-main/skills/* . && rm -rf board-game-skill-main && ls -d new-game board cards rules roast-deck
```

It downloads this repo, copies the 5 skill folders across, deletes the download and lists what's
installed: `new-game`, `board`, `cards`, `rules` and `roast-deck`. To check the tool works:

```bash
python3 ~/.claude/skills/new-game/boardgame.py doctor
```

It lists the fonts it found and whether it can draw pictures of the pages, and ends with `READY`.
Claude, if you're installing this for someone: first check whether `~/.claude/skills/` already has a
folder with one of those 5 names that isn't from this pack (`board`, `cards` and `rules` are common
names), and ask before replacing it. Then run those two commands, and tell them to type `/new-game`
in a new Code chat, or `/reload-skills` in this one.

After that:

- **New skills show up in a new Code chat.** If typing `/new` shows nothing, start one, or type
  `/reload-skills`.
- **Python 3 runs the tool.** Check with `python3 --version`. On a Mac, if it's missing, a box from
  Apple offers to install it for free. Click Install, wait, and try again. There's nothing else to
  install.
- **To update**, run the same command again. Your games, in `~/Documents/Board Games/`, are left alone.
- **To remove it all**, say "remove the board game skills", or run
  `rm -rf ~/.claude/skills/{new-game,board,cards,rules,roast-deck}`. Your games stay in
  `~/Documents/Board Games/` until you delete them.

## The 5 skills

| Command | What it does |
| --- | --- |
| `/new-game` | Comes up with the whole game from one sentence: the name and tagline, the goal, a board with spaces named after the theme, a deck of cards, pawns for every player, tokens, a die and the rules. Then it checks everything fits, plays it a few thousand times to time it, and makes the PDF. |
| `/board` | Designs the board: a winding track, a loop, a grid or a map of places (your street, your office), with special spaces, shortcuts and slides, the title and a key. On one, two or four pages that tape together. |
| `/cards` | Every card and piece: decks with titles, icons or pictures, what each card does and a back for every card; pawns that fold to stand up; tokens for points or money; a die to fold, normal or with its own faces. |
| `/rules` | Rules anyone can learn in five minutes: one page with the goal, the setup, a turn in a few steps, every space and card, how it ends, a turn told as an example, a quick reference, and a few lines to read out loud. It counts the reading time and plays the game to make sure the rules work. |
| `/roast-deck` | Your friends' names, inside jokes and most embarrassing stories, every single one on a card: story time, who did it, who said it, roasts, defend yourself and most likely. Whoever a card is about keeps it, most cards wins Best Sport, and everyone gets a Not Tonight card. Add photos and their faces go on their cards. |

See it work first: [a sample run, from one sentence to a game you can print, plus a roast
deck](examples/sock-bandit-sample.md).

## Your first 15 minutes

1. **Install it** (above). One minute.
2. **Make a game.** In a new Code chat, type `/new-game` and one sentence: "a game about my cat
   stealing socks". It designs it, plays it a few thousand times, and gives you the PDF.
3. **Make it yours.** `/board` for a bigger board or your own places on it, `/cards` for more cards
   or real pictures, `/rules` to make it simpler for kids.
4. **Make the roast deck.** `/roast-deck`, with your friends' names and the stories they'd rather you
   forgot.
5. **Print it.** Print at 100%, cut, fold and tape. About 30 minutes with scissors.

## Printing it

- **One file.** Print it at 100% ("Actual size", not "Fit to page"). Page 2 says which page is which.
- **The board** prints one-sided over one, two or four pages: trim the white edge where they meet,
  line them up and tape them on the back. Glue it onto a flattened cereal box to make it stiff.
- **The cards** print nine to a page, each page followed by its backs. A two-sided printer ("flip on
  long edge") gives every card its back; on a one-sided printer, print just the fronts.
- **Card stock** (about 200 g/m², 110 lb) makes the cards and pieces sturdy, but plain paper works.
- **Letter or A4.** It asks which if it can't tell where you are.

## The fine print

**It's AI.** It checks that everything fits and plays the game thousands of times, but read the cards
and the rules before game night: you know your friends.

**The roast deck is for friends who are all in on it.** It keeps out the stuff that really hurts
(health, bodies, money trouble, loss, who someone loves) unless you say that person jokes about it
themselves, gives everyone a Not Tonight card, and never makes up a story about a real person.

**Your stories stay on your computer.** Claude reads them in your chat, like anything you type, and
your games are saved in `~/Documents/Board Games/`. Nothing gets posted or sent.

**An original game.** It makes your own game. It doesn't copy a real game's name, board, art or rules,
or put real brands or characters on it. If you want to sell a game, check the name isn't taken where
you live.

**Not made by them.** This isn't affiliated with any game company.

## For power users

- **As a plugin**, inside Claude Code: `/plugin marketplace add maverickmaltin/board-game-skill`, then
  `/plugin install board-game@board-game-skill`. Plugin commands get a prefix:
  `/board-game:roast-deck`.
- **For one project only:** copy the `skills/` folders into that project's `.claude/skills/`.
- **No Claude Code?** Paste any single `SKILL.md` at the top of a chat and it runs as a mode. You lose
  the Python tool, and with it the PDF.
- **More than one game:** every command works on the game you're on; add `--game "Its Name"` to work
  on another (`list` shows them all).
- **Your games somewhere else:** set `BOARDGAME_HOME` to a folder.

The tool runs on plain Python 3.9 or newer with nothing to install (on Windows, type `python` instead
of `python3`). It draws the PDF itself with the fonts already on your computer. On a Mac it also draws
pictures of the pages, so Claude can look at them before you print; on Linux that needs `pdftoppm`
(`sudo apt install poppler-utils`), and without it Claude checks the game with `check` instead. It
reads iPhone photos on a Mac.

```bash
python3 skills/new-game/boardgame.py doctor                    # Python, the fonts, the page pictures
python3 skills/new-game/boardgame.py new "Sock Bandit" --idea "a game about my cat stealing socks"
python3 skills/new-game/boardgame.py new "Friday Night Roast" --roast
python3 skills/new-game/boardgame.py check                     # what doesn't fit, what's missing
python3 skills/new-game/boardgame.py playtest                  # plays it 2,000 times: how long it takes
python3 skills/new-game/boardgame.py print                     # the one PDF, and preview.png
python3 skills/new-game/boardgame.py print --only cards        # just some of it: cover, howto, rules, board, cards, pieces
python3 skills/new-game/boardgame.py look board                # big pictures: cover, rules, board, cards, backs, pieces
python3 skills/new-game/boardgame.py look card "Zoomies!"      # one card and its back
python3 skills/new-game/boardgame.py art                       # every picture slot and its prompt; then: art cover cover.png
python3 skills/new-game/boardgame.py photo "Tess" tess.jpg     # a roast deck: a face on their cards
python3 skills/new-game/boardgame.py styles                    # and: icons --sheet
python3 skills/new-game/boardgame.py status                    # the game you're on; list shows them all
```

## License

MIT. Use it, change it, share it.
