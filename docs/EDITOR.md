# The editor

`arika/editor/editor.py` opens the files of the game in one window. It needs Python 3.10 or newer, the packages of
`requirements.txt`, and the library that `native/build.py` makes.

```sh
python -m pip install -r requirements.txt
python native/build.py
python -m arika
```

On Windows `launch_editor.bat` does the last two.

- [Opening](#opening) · [Workspaces](#workspaces) · [Looking around](#looking-around)
- [Choosing, hiding and locking](#choosing-hiding-and-locking) · [Moving, turning and scaling](#moving-turning-and-scaling)
- [Materials and textures](#materials-and-textures) · [Characters](#characters) · [What breaks on a stage](#what-breaks-on-a-stage)
- [Saving](#saving) · [The game](#the-game) · [Controllers](#controllers)
- [Settings](#settings) · [Graphics](#graphics)

## Opening

**File > Open** takes any file, **Open archive** the pair of `INFO.DAT` and `GAME.DAT`. A file or a folder may also
be dropped on the window, or named on the command line. The archive panel finds files by what is in them:
`goku .mdl` or `stage 3`. **Open Recent** keeps the last stages, projects, models, archives, textures, sounds and
motions; those that have moved are grey.

A stage is read with the model, textures and collision of the same name beside it.

## Workspaces

The tabs at the top, or `Ctrl+1` to `Ctrl+8`:

| Workspace | For |
| --- | --- |
| Scene | a stage and its objects |
| Materials | textures and colours on the model |
| Textures | one texture at a time; wheel to zoom, drag to move |
| Object | the chosen objects alone, and the motions of a character |
| Game | the menus, scenes and matches; `F11` shows only the picture |
| Audio, Fonts, Scripts | one kind of file each |

Each has its own panels and keeps them as they are left. **Window > Reset layout** puts back those of all workspaces.

## Looking around

| | |
| --- | --- |
| Middle mouse, or Alt and left | turn |
| with Shift | move sideways |
| with Ctrl, or the wheel | nearer and further |
| Home | the whole scene |
| Numpad period | the chosen objects |
| Numpad 1, 3, 7 | front, right, top; with Ctrl the other side |
| Numpad 5 | with or without perspective |
| Numpad 2, 4, 6, 8 | turn by 15 degrees; with Ctrl move |
| Numpad 9 | from behind |
| Numpad / | only the chosen objects, and back |

Keys count once the view has been clicked. The compass at the top right turns to an axis by a click and freely by
dragging. Up is Y. **Viewport** has the grid, the axes, the highlight, culling, collision and the background, for each
view on its own; these are not saved.

What is shown are textures and colours without light. How the game shades is in
[NATIVE_SHADING.md](../research/NATIVE_SHADING.md); the matches of the Game workspace do that, this view does not.

## Choosing, hiding and locking

Click to choose, Shift or Ctrl and click for more, an empty place for none. `A` takes all, Alt+A or Esc none. The view
and the list of objects follow each other, and choosing a group means all that is in it. **Properties** shows the last
one chosen.

Each row of the list can be shown or hidden and locked or not, with all below it. `H` hides and Alt+H shows all.
**Everything begins locked:** unlock an object before moving it. A lock holds its place, not its material. Both are
kept in the project, and neither changes the files of the game.

Delete or `X` removes what is chosen, unless part of it is locked. Ctrl+D doubles it. Ctrl+Z takes either back.

## Moving, turning and scaling

`G` moves, `R` turns, `S` scales and `T` has all three at once. Drag an arrow, a ring, a square between two axes or the
middle.

- `X`, `Y`, `Z` hold to one axis; the same key again holds to that of the world.
- Digits set the exact amount: units, degrees, or a factor (`2` doubles). With two axes, separate them by a comma.
- Shift is finer, and Ctrl goes in steps, which the **Snap** menu sets.
- Enter or letting go keeps it. Esc or the right button takes it back. Each is one step to undo.

**Orientation** tells whose axes count: Global, Local, Normal (as Local for whole objects), Gimbal, View, Cursor or
Custom. **Pivot** tells around what: the middle, the active object, each its own, or the 3D cursor. Shift and the
right button put that cursor on the ground; the **View** menu puts it at an object, turns it like one, and makes or
clears a custom orientation.

With a parent chosen its children come along once, not twice. Properties can lock single axes, and both ways respect
that. Angles there are in radians.

## Materials and textures

A material has a texture or none, a tint, how clear it is, and whether its back shows. Changes count for everything
that has it. **Import image** puts a picture into the project; choose it and **Apply material**. The panel of textures
only shows them: a click opens one.

## Characters

**File > Add character** takes a model of the game (`.mdl`, with its `.pix`) or glTF. One of the game comes with its
skeleton, and with its motions when they lie beside it or in the open archive. Alternate hands, faces and weapons are
hidden at first. The new one is locked, like all others.

**File > Add animated character** takes glTF with animations, or a model and its `.pmt`, and opens the **Animation
Timeline**: choose a clip, play it or drag the slider. Nothing can be edited until **Stop**, which brings back the
pose from before. Only linear keys are supported, as the motions of the game have them, and no morphs.

**File > Add example Goku** adds one that you have to make yourself, as it comes from the game: use `animate`, see
[ACTIONS.md](ACTIONS.md#automatic-common-action-skeletal-previews), and save it as
`examples/goku_action_232_native_poses.gltf` at the top of the repository.

Native negative skin weights are clamped. glTF with sparse accessors, required extensions, anything but triangles or
more than four weights is refused.

## What breaks on a stage

Nothing in these menus is saved, and nothing changes the stage. They are in **Viewport**:

- **Preview native stage state** hides what the game hides, such as the broken half of things. **Native stage state
  scenario** chooses between how it begins, switched and restored.
- **Native stage runtime** keeps hit points. Hit or break an object, and its pieces fly; let the update pass that
  switches it go by, reset all, or list what each has left.

[NATIVE_STAGE_STATE.md](../research/NATIVE_STAGE_STATE.md) and
[NATIVE_STAGE_BREAK_EFFECTS.md](../research/NATIVE_STAGE_BREAK_EFFECTS.md) tell how the game does it.

## Saving

| | Has | Lacks |
| --- | --- | --- |
| **Save project** (Ctrl+S) | everything, in one `.arika-scene.json` | |
| **Export glTF** (Ctrl+E) | objects, characters, materials and pictures | |
| **Save STG copy** | the places of a stage's own objects, every other byte as it was | characters, materials, pictures, removed objects |

Undo goes back 20 steps. Files that were read are never written over. Stages and models from an open archive can be
saved as a project, but not as STG or glTF.

A project holds data of the game. **Do not commit or share one.**

## The game

The Game workspace plays from the logos on, with the files of an open archive. What is played how is in
[the research notes](../research/README.md).

### Choosing the stage of a match

The list beside **Music** in the Game tab decides where the matches of the menus
take place. **Any stage** leaves it to the game. With a stage chosen, Original,
Z Survivor and Versus all use it, beginning with the next match, and the world
map shows it. Training keeps its room.

Three stages change during a match. From the edge of Kami's Lookout, the heavy
homing attack (guard and heavy) or a heavy attack out of a dash throws the other
one down to another place. In Enma's Palace a heavy attack out of a dash goes
through the clouds, and a light one comes back up. Both have to be the first hit
of a combo. On Planet Namek enough broken rocks, houses and trees ruin the place
for the next round.

**Memory cards** puts a memory card of PCSX2 into a slot, a file or a folder, or makes a new one. Load it in
the game: in its options, or with Select where cards are chosen. With Auto-Save on, a card
that learned in a match is saved after it. The first time a card is written, a copy stays
beside it. Close PCSX2 before. A save of another version is taken, too; to play with one
elsewhere, give its folder the name of that version (`research/NATIVE_MEMORY_CARD.md`).

### The save editor

**Memory cards > Save editor** opens a window for the saves on a memory card, also of one
that is in no slot. On the left are the character cards, on the right the chosen one as the
game draws it. It follows every change.

- **Card**: name, fighter, level, battle points, wins, Dragon Balls, costumes and so on.
- **Skills**: tick them, or let the card learn the next one of its tree as in the game.
- **Save**, **Options**, **Ranking**: who is free, what the wishes opened, and the rest.
- **Copy** and **Paste** also work between saves and memory cards. The list above holds the
  save of each version on the card, and begins a new one for the others.

Remarks below the picture say what the game would not make itself. Such a card can be
written all the same; the game took those that were tried. Nothing is written before
**Save**, and the first time a copy of the memory card is kept beside it. Load the save in
the game afterwards, since it does not look at the memory card by itself.

**More than two at once.** In a match of Versus, the list beside the stage has
three or four fighters at once, and a royal rumble, where the next one comes when
somebody is out. This is not in the original game. Backspace, or Select, turns you
to the next opponent.

## Controllers

The Main menu tab takes game controllers: Xbox, PlayStation, Switch and most
others that SDL knows. The first one is player 1 and the next is player 2;
they may be plugged in or out at any time, and the keyboard goes on working.
They need PySDL2 and pysdl2-dll from `requirements.txt`; without
those the editor starts as before.

The buttons mean what they mean in the game. In menus Cross (A) confirms and
Triangle (Y) goes back; Start changes a costume or lets the other player join,
and Select loads a memory card. Start leaves a scene, each player the own
entrance, and pauses a match. In matches the buttons are those of Options, Key Config, for each player: at
first Square (X) and Triangle (Y) attack, Cross (A) guards, Circle (B) jumps,
L1 throws, L2 dashes, and R1 and R2 are homing attacks. The left stick does
what the directional buttons do. Buttons only count while the editor is in
front. A controller shakes when its vibration is turned on in Key Config, but
not in matches yet.

## Settings

`~/.arika/editor_settings.json` (on Windows `%USERPROFILE%\.arika\editor_settings.json`) has the recent files, the last
folders, and the window with its panels. Without it, or when it cannot be read, all is as at first.

## Graphics

The views use WebGPU: Direct3D 12 on Windows, Vulkan on Linux, Metal on macOS. There is no OpenGL. If the picture
stays empty or flickers on Windows, set `ARIKA_PRESENT_METHOD=bitmap` before starting. Errors of the graphics card show
in the status bar.
