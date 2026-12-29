# Shenron's wishes

App 43 (`CAppShenronMain`, `0x402550`) follows Dragon Summoning. The menu in
which a wish is chosen is reproduced, with the rules and effects of all wishes.
Shenron, the fighter and the camera around them are not.

## The menu (`0x36E080`)

1. Two buttons: the wishes of the card, "Your wish is granted", and those of the
   save, "Your wish has been enhanced". The second comes with the third wish of
   a save (`0x381D40`). NEW marks one with new wishes.
2. New wishes are told one by one. Each takes 200 frames before Confirm counts.
3. Three lists, changed with left and right, and what the chosen wish does. The
   text in red is a warning. Cancel goes back to the buttons.

A wish is green when it is on offer, yellow and pulsing when it is new, white
when it was granted before and grey when it is out of reach. Secrets are shown
as question marks. Grey ones and secrets are refused.

## The rules (`0x3864A0`)

Each wish keeps a state: in the card at `+0x50`, or in the save at `0x5E8474`.
`0x381C40` changes it when the menu opens. The save also counts granted wishes
(`0x5E8481`, at most 20).

| Wish | On offer |
| --- | --- |
| move faster; more energy | after 50 and 100 fights of the card |
| Yamcha's move | the card has inherited |
| Nappa's move; be popular (Krillin) | bits 5 and 6 of the card's `+0x4C` |
| a new colour | one of the first eight is missing |
| a better outfit (8 fighters) | three colours, and a special one is missing |
| new scouter; final scouter | power over 1,000,000; over 5,000,000 and the first scouter |
| ultimate move (6 fighters) | bit 4 of `+0x4C`, not learned yet |
| use a fighter | not free yet; Videl after 8 wishes, Cyborg Frieza after 10 |
| a narrator | not free yet; Buu and Videl need a bit of the save |
| wallpaper; King Kai's planet | a bit of the save; five of `0x5E8480` |

- What sets those bits happens in matches and was not looked into.
- A rival's move and a new name are drawn by lot. Names come from four for each
  fighter; the last two need a power of 200,000 and 1,000,000.
- Granting a wish takes the Dragon Balls (`0x386F20`).

In the editor, freed fighters appear in the character select and Customize, and
narrators and the wallpaper in the options.

## What Shenron says (`0x36FF50`)

"Select one, and only one, of the following", "Very well" and "Farewell" are
pictures over a cloud that breathes; two coloured shadows tremble by lot. The
window with the answer (`0x387950`) stays at least three seconds. Then the game
saves, if Auto-Save is on.

## Not reproduced

- Shenron, the fighter, the camera and the effects. How long he takes between
  the steps is made up.
- What the granted skills and items do in a match.

## How it was checked

`wish_menu_oracle.py` runs the original menu and wishes beside the model with
random cards, saves and buttons, or led to one wish. Sprites, texts and sounds
of every frame agree, and so do the answer, the card and the save after each
granted wish.

    python wish_menu_oracle.py path/to/SLES_541.61 --runs 20

The captions and the answer window were compared by eye with single frames of
the original code.
