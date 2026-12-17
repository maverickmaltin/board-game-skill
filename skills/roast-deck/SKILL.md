---
name: roast-deck
description: "Turn your friends' names, inside jokes and most embarrassing stories into a printable party card game, with every single one on a card, so every time someone draws a card somebody at the table gets exposed. Story time, who did it, who said it, roasts, defend yourself and most likely cards, a Not Tonight card for everyone, and their faces on the cards if you add photos. One PDF to print at home. Use for /roast-deck, \"roast deck\", \"roast my friends\", \"a card game about my friends\", \"inside jokes game\", \"game night with my friends\", \"embarrassing stories game\"."
argument-hint: "[your friends' names, inside jokes and stories]"
---

# /roast-deck

The friends' card game. Give it everyone's names, the inside jokes and the most embarrassing stories,
and every single one goes on a card. Draw a card, read it out loud, and somebody at the table gets
exposed: they tell the story, everyone guesses who did it, or everyone gets 15 seconds to roast them.
Whoever a card is about keeps it, and whoever ends up with the most wins Best Sport. Everyone gets a
Not Tonight card to skip one card about them, no questions asked. It's part of the board game pack,
and it comes out as one PDF they print at home.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" new "Friday Night Roast" --roast
```

It's the `/new-game` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/new-game/boardgame.py`. Each deck is one folder in `~/Documents/Board Games/` (the
`NEW` line), and the whole deck lives in its `game.json`: read the roast deck part of
`game-format.md` in the new-game folder before you write one. It's free, and everything they tell you
stays in that folder on their computer.

## 1. The material

Ask for everything in one message (skip what they already gave you):

- **Who's playing**: everyone's name, the way the group says it ("Big Mike", not "Michael"). Suggest
  they put themselves in too: it's only fair.
- **For each person**: inside jokes, embarrassing stories, things they always say, terrible habits,
  famous moments. As many as they like; three or more each makes a great deck. Rough notes are fine.
- **A name for the deck**, if they have one (or you make one up from the jokes).
- **Photos** (optional): one of each person's face makes their cards hit harder.

## 2. Every single one goes in

Run `new "Name" --roast`, then write `game.json`:

- **people**: everyone, names spelled exactly the same everywhere. Everyone gets one Not Tonight
  card; anyone who wants more gets `"vetoes": 2` (up to 3) on their entry.
- **material**: everything they gave you, word for word, one thing each, with who it's about. Split
  a paragraph with three stories into three. This is the list `check` holds you to.
- **cards**: at least one card for every single thing in material, with `from` pointing to it. Pick
  the type that makes it funniest out loud:
  - `story` (STORY TIME): a story with a good ending. The person tells it in 60 seconds.
  - `guess` (WHO DID IT?): something only one person would do. Everyone points. Don't name them.
  - `quote` (WHO SAID IT?): a thing someone really said, in quotes, word for word. Don't name them.
    If it's something they did, not something they said, it's a `guess`.
  - `roast` (ROAST): a habit or a trait everyone can riff on for 15 seconds.
  - `defend` (DEFEND YOURSELF): something that needs explaining. Everyone votes guilty or not.
  - `vote` (MOST LIKELY): "Who's most likely to...?", built from a real story; the answer is
    upside down.
- Keep their words and their details: the names, the places, the numbers. Write it to be read out
  loud: short, punchy, under 35 words, the funny bit at the end.
- **Spread it out**: everyone on at least two or three cards, nobody on twice as many as anyone else.
  Extra cards can reuse a story in another type (a `story` and a `vote` from the same one).
- **Never make anything up about a real person.** Every card comes from something they told you.

## 3. Check every single one is on a card

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" check
```

It must say "All N things you were given are on a card." Fix every `FIX` line: anything missing gets
its card. Read the `CHECK` lines too: a guessing card that gives away the name, someone with no cards,
someone with twice as many as someone else. It also flags anything that touches things that really sting
(health, bodies, money and work, loss, the law, who someone loves, faith and background), in a card
or in what they told you. Don't print those yet: mark that material `"skip": true`, leave its card
out, and ask about each one by name in your hand-over ("I left out the one about Jamie's six months
out of work. Does Jamie laugh about that one?"). On a yes, take the skip off, add its card, and print
again. Don't soften it into something they didn't say.

Photos: add each one with `boardgame.py photo "Name" their-photo.jpg` (an iPhone photo works on a
Mac). It goes on every card about them, except the guessing ones, where it would give it away.

## 4. Print it and look

```bash
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" print
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" look cards
python3 "${CLAUDE_SKILL_DIR}/../new-game/boardgame.py" look card 3
```

`print` makes the one PDF: a front page with how to play and how to print it, then the cards, nine to
a page, each page followed by its backs. The deck also gets HOW TO PLAY and THE CARDS cards, a Not
Tonight card for everyone and the Best Sport card. Look at the card pages yourself (`look backs` shows their backs): every
card readable, the answers upside down on the guessing ones, the faces right.

## 5. Hand it over

Show them a page of cards and the PDF's path, and say: how many cards, how many about each person,
and how to play in three lines (draw, read it out, do what it says; whoever it's about keeps it; most
cards wins Best Sport). Then the printing: print at 100% ("Actual size"), the card pages two-sided
("flip on long edge") so every card gets its back, or just the fronts on a one-sided printer. Card
stock if they have it, then cut along the light lines. Tell them to keep it face down until game
night, so nobody reads ahead.

## The lines it won't cross

- **Roasting, not bullying.** It's for friends who are all in on it and all at the table. Not for
  someone who isn't playing, not to humiliate anyone, and nothing that could get someone in real
  trouble at work, with the law, or with a partner.
- **The gentle check.** Anything about health, bodies, weight, money trouble, grief, sexuality,
  religion or where someone's from stays out unless they tell you that person jokes about it
  themselves. No slurs, ever.
- **Nothing made up.** Every card comes from what they told you. It never invents a story about a
  real person.
- **Everyone can say no.** Every deck has a Not Tonight card for each person, with their name on it:
  one each, or more for anyone who wants them (`"vetoes": 2` on that person).
- **It stays on their computer.** The stories stay in the deck's folder. Nothing gets posted or sent.

The last line is the question: **want more cards on anyone, or is it ready for game night?**
