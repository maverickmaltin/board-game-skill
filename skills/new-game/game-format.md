# game.json: the whole game in one file

Every game is one folder in `~/Documents/Board Games/` (or in `BOARDGAME_HOME`, if it's set) with a
`game.json` in it. `boardgame.py new`
writes a template; you replace it with the real game, then `check` and `print` turn it into one PDF.
Everything below is optional unless it says so. Unknown fields are ignored.

## A board game

```json
{
  "kind": "board",
  "name": "Sock Bandit",
  "idea": "a game about my cat stealing socks",
  "tagline": "Steal the socks. Blame the dog.",
  "players": "2-4", "minutes": 20, "ages": "6+",
  "style": "playful", "paper": "letter",
  "goal": "Be the first cat to sneak all the way to the Cat Bed.",
  "board": { ... },
  "decks": [ ... ],
  "pieces": { ... },
  "rules": { ... }
}
```

- **name** (needed): up to about 20 letters reads best on the box. 40 at most.
- **idea**: their one sentence, as they said it. **tagline**: one line that makes people want to play.
- **players**: `"2-4"` or `3`. It sets how many pawns get printed. **minutes** and **ages** go on the box.
- **style**: the look. `playful` (bright, rounded letters: family and party games), `classic` (deep reds
  and golds, a serif), `spooky` (midnight purples, old-script letters), `retro` (70s oranges and teal),
  `sleek` (dark with neon: sci-fi, tech, sport), `nature` (greens and earth tones: animals, gardens,
  travel), `roast` (black, loud, for roast decks). `boardgame.py styles` lists them.
- **colours**: up to 12 `"#RRGGBB"` colours to use instead of the style's six.
- **paper**: `letter` (US) or `a4` (everywhere else). Ask if you don't know where they live.
  `print --paper a4` changes it here too.

### board

```json
"board": {
  "layout": "track", "size": "medium", "spaces": 40,
  "special": {"4": "drawer", "7": "sunbeam", "15": "vacuum"},
  "jumps": [{"from": 10, "to": 17}, {"from": 21, "to": 13}],
  "kinds": {
    "start": {"name": "Laundry Room", "does": "Every cat starts here."},
    "finish": {"name": "Cat Bed", "does": "Get here first to win."},
    "jump": {"name": "Curtains & Stairs", "does": "Land where an arrow starts? Climb up, or slide down."},
    "drawer": {"name": "Sock Drawer", "does": "Take a sock, then draw a Sock card.", "icon": "sock", "draw": "Sock Cards"},
    "vacuum": {"name": "Vacuum!", "does": "Run! Go back 3 spaces.", "icon": "warning", "move": -3},
    "sunbeam": {"name": "Sunbeam", "does": "Too cosy. Miss your next turn.", "icon": "sun", "skip": 1}
  }
}
```

- **layout**: the shape of the board.
  - `track`: a winding path from Start (space 1) to Finish (the last space). Races, journeys, escapes.
  - `loop`: spaces round the edge, the middle holds the title, the card piles and the key. Laps,
    collecting, going round and round (set `"laps": 3`).
  - `grid`: squares named A1, B2... like chess. Exploring, hunting, hiding, battles.
  - `map`: named places joined by paths. Travel, islands, cities, a house's rooms.
  - `none`: no board, just cards (a card game or a party game).
- **size**: `small` (one page), `medium` (two pages side by side, the default), `big` (four pages).
  Medium and big also get a small page that shows how the pages fit together. `look board` shows the
  whole board as one picture, whatever its size.
- **spaces** (track and loop): how many. 30 to 50 suits a track, 24 to 36 a loop. Or a list, one
  entry per space: `{}` for a plain one, `{"kind": "drawer"}` for a special one.
- **special**: space number (counting from 1) and its kind. Spread them out: about a third of the
  spaces special, never three bad ones in a row.
- **jumps** (track and loop only): arrows from one space to another, forward (shortcuts, green) or
  back (slides, red). Two to five is plenty. They can't chain into a circle.
- **laps** (loop): how many times round to win. Say the number in the goal and under Winning (`check`
  looks for it). **exact**: `true` if you need the exact roll to finish.
- **grid**: `{"rows": 8, "cols": 10}`, up to 26 each. **special** uses squares: `{"E4": "gold"}`.
  **blocked**: squares nobody can enter, drawn dark: `["E5", "F4"]`.
- **places** (map): `[{"name": "Harbor", "x": 0.1, "y": 0.8, "kind": "start"}]`, with x and y from 0
  (left, top) to 1 (right, bottom). Leave x and y out and it finds room. **paths**: pairs of place
  names, `[["Harbor", "Palm Bay"]]`. Every place needs at least one path. The rules say how you move
  (usually one place along a path for each pip, and at a fork you choose), and a card's `to` is a
  place's name. On a grid, `to` is a square, like `"E4"`.
- **kinds**: what each special space is called and does. `start`, `finish` and `jump` (the arrows, on
  tracks and loops) are built in: rename them to fit the theme. Each kind can have:
  - **name** (on the space and in the key) and **does** (one short sentence: what happens there).
  - **icon** (see below) and **colour**.
  - What it does, so the playtest can play it: **move** (`2` or `-3` spaces), **skip** (turns to
    miss), **again** (`true`: roll again), **draw** (the name of a deck to draw from).

### decks

```json
"decks": [{
  "name": "Sock Cards", "icon": "sock", "colour": "#4D96FF",
  "how": "Land on a Sock Drawer? Take a sock, then draw a card, do what it says, and put it at the bottom.",
  "cards": [
    {"title": "Zoomies!", "text": "You tear down the hall. Move ahead 4 spaces.", "icon": "lightning", "count": 3, "move": 4},
    {"title": "Hairball", "text": "Hack. Hack. HACK. Miss your next turn.", "icon": "warning", "count": 2, "skip": 1},
    {"title": "Treat Time", "text": "Someone shook the treat bag. Roll again.", "icon": "fish", "count": 3, "again": true}
  ]
}]
```

- **how**: when you draw one and what you do with it. It goes in the rules.
- Each card: **title** (about 18 letters), **text** (what happens, under 25 words, with the number
  in it: "Move ahead 4 spaces"), **icon**, **count** (how many copies; 9 cards fill a page), and
  **value** (a number in the corner, for points). What it does, for the playtest: **move**, **skip**,
  **again**, or **to** (a space number to go to). Anything else (take a token, swap places, steal a
  card) is written in its text: the playtest only follows those four.
- One or two decks, 15 to 36 cards in all, is plenty. Mix good and bad cards, about 2 good to 1 bad.

### pieces

```json
"pieces": {
  "pawns": [{"name": "Tabby", "icon": "cat", "colour": "#FF9F45"}],
  "tokens": [{"name": "Socks", "count": 21, "icon": "sock", "colour": "#B983FF"}],
  "dice": 1
}
```

- **pawns**: one per player, up to the most players. Pawns you don't list are printed as plain
  "Player 3" pawns, so name them all after the theme. Names up to about 12 letters.
- **tokens**: round counters to cut out (money, points, lives, socks). **count** up to 150, and
  **value** puts a number on them (`"value": 5` for a 5-coin).
- **dice**: how many dice it uses. `0` for none. A die to fold is printed unless `"print_die": false`.
  Special dice: `{"count": 1, "faces": ["1", "2", "3", "1", "2", "3"]}`. A number prints as dots, an
  icon name prints the icon, and anything else (up to 8 letters) is written on.

### rules

```json
"rules": {
  "intro": "You're a sneaky house cat with one mission...",
  "setup": ["Tape the board together and put every cat on the Laundry Room.", "..."],
  "turn": ["Roll the die and move your cat that many spaces.", "Do what the space says."],
  "end": "The first cat to reach the Cat Bed wins. You don't need the exact number. Tie? Most socks wins.",
  "more": ["Cats can share a space.", "Sock Cards run out? Shuffle them and start again."],
  "example": "Tabby rolls a 3 and lands on the Sock Drawer...",
  "quick": ["Roll and move.", "Do what the space says."],
  "teach": "We're cats stealing socks. Roll and move..."
}
```

The tool adds "What's in the box", every space and every deck from the board and the cards, so the
rules only say what's not already there. On a track or a loop it also adds "Moved by a space, an
arrow or a card? Do what the space you end up on says too." to Good to know: that's how the playtest
plays it. `check` flags rules that don't match the board: where you win not named, the laps not
said, or a space named that isn't on the board any more. The `/rules` skill explains each part.

## A roast deck

```json
{
  "kind": "roast",
  "name": "Friday Night Roast",
  "tagline": "Everyone here has a story. Now it's on a card.",
  "style": "roast", "paper": "letter", "ages": "18+",
  "people": [{"name": "Tess"}, {"name": "Malik"}],
  "material": [
    {"id": 1, "about": "Tess", "text": "Tess drove 40 minutes to the wrong airport for her own birthday trip"},
    {"id": 2, "about": "Malik", "text": "Malik replied 'love you too' to his boss on Teams"}
  ],
  "cards": [
    {"type": "story", "about": "Tess", "from": 1, "text": "Tess, tell us how you drove 40 minutes to the wrong airport. For your own birthday trip."},
    {"type": "guess", "about": "Malik", "from": 2, "text": "Who replied \"love you too\" to their boss on Teams?"}
  ],
  "vetoes": 1, "crown": true
}
```

- **people**: everyone the deck is about, `{"name": "Tess"}`. Add photos with
  `boardgame.py photo NAME FILE` (it fills in `photo`). Give someone their own number of Not Tonight
  cards with `"vetoes": 2`.
- **material**: everything they gave you, one thing each, word for word, with who it's about.
  `"skip": true` leaves one out on purpose (it might sting, and you're asking first). This
  is how `check` makes sure every single one ends up on a card.
- **cards**: each one has a **type**, **about** (a name from people, spelled the same), **from** (the
  material id, or a list of ids) and **text** (what gets read out, under 35 words). The types:
  - `story`: STORY TIME. The person named tells the whole story in 60 seconds.
  - `guess`: WHO DID IT? Everyone points; the answer is printed upside down. Don't name them.
  - `quote`: WHO SAID IT? A thing they said, in quotes. Don't name them.
  - `roast`: ROAST. Everyone gets 15 seconds to roast the person named.
  - `defend`: DEFEND YOURSELF. They get 30 seconds; everyone votes guilty or not.
  - `vote`: MOST LIKELY. "Who's most likely to...?" The true story is upside down.
- **vetoes**: Not Tonight cards each (0 to 3, default 1). A person plays one to skip a card about them.
  Each one has its owner's name on it. A person's own `vetoes` wins over this.
- **crown**: the Best Sport card for whoever ends up keeping the most cards (default `true`).
- **ages**: on the cover (default `18+`).

The deck also gets a HOW TO PLAY card, a THE CARDS card (what each type means), and a back for
every card.

## Icons

`boardgame.py icons` lists them, and `icons --sheet` draws them all: anchor, arrow, back, ball, bell,
bird, boat, bomb, bone, book, camera, car, card, cash, cat, check, clock, cloud, coin, crown, dice,
die, dog, down, drop, duck, eye, finish, fish, flag, flame, flower, gem, ghost, gift, heart,
hourglass, house, key, laugh, leaf, lightning, lock, map, mic, minus, moon, mug, note, paw, person,
phone, pin, pizza, plane, plus, potion, quote, rocket, shield, skull, smile, sock, sparkle, star,
stop, sun, swap, sword, target, tree, trophy, up, warning, x, exclaim, hash, question. Any single letter or number works too (`"A"`, `"7"`). Emoji don't print:
use words or an icon.

## The game's folder

`game.json` is the game. `print` writes `<name>.pdf` and `preview.png` (every page, small) next to it;
`look` puts its big pictures in `look/`, named after what they show (`board.png`, `cards-page-7.png`,
`card-front.png`). `print` clears them, because they'd show the game before the print: run `look` again
after printing. Pictures go in `art/`, faces in `photos/`. Nothing else is needed: delete `look/` any
time.

## Pictures (optional)

The game prints with icons and needs no pictures. To add real ones, `boardgame.py art` lists every
slot (the cover, each deck, each card, each pawn) with its shape and a prompt to make it with any
image app. `boardgame.py art SLOT picture.png` puts one in (JPG, PNG, or an iPhone photo on a Mac).
They live in the game's `art/` folder, named after the slot.
