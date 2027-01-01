# How the game works

Notes on the European beta, `SLES_541.61`. Addresses are those of its program. What was only read and never run
beside the original says so, and so does what is open.

[SCREENS_COMPARED.md](SCREENS_COMPARED.md) tells which screens match the original, and what is missing.

## From power-on to the menu

| | |
| --- | --- |
| [BUILDS](BUILDS.md) | how the beta, the final versions and the arcade disc differ |
| [NATIVE_BOOT](NATIVE_BOOT.md) | the order of it all, and what the editor takes together |
| [NATIVE_LOGOS](NATIVE_LOGOS.md) | the logos |
| [NATIVE_WARNING_SCREEN](NATIVE_WARNING_SCREEN.md) | the choice of 50 or 60 Hz |
| [NATIVE_TITLE_SCREEN](NATIVE_TITLE_SCREEN.md), [NATIVE_PRESS_START_SCREEN](NATIVE_PRESS_START_SCREEN.md) | the title |
| [NATIVE_MEMORY_CARD](NATIVE_MEMORY_CARD.md), [NATIVE_LOADING](NATIVE_LOADING.md) | dialogs of the memory card, loading screens and fades |
| [NATIVE_APP_HANDOFF](NATIVE_APP_HANDOFF.md), [NATIVE_DEMO_MAIN_UPDATE](NATIVE_DEMO_MAIN_UPDATE.md) | from the title to the demo |
| [NATIVE_SCREEN_FLOW_INTEGRATION](NATIVE_SCREEN_FLOW_INTEGRATION.md) | how the editor joins these |

## The main menu

| | |
| --- | --- |
| [MAIN_MENU](MAIN_MENU.md) | its tables: entries, routes, help and sprites |
| [MENU_GEOMETRY](MENU_GEOMETRY.md) | where its parts are |
| [NATIVE_MENU_PARTS](NATIVE_MENU_PARTS.md), [NATIVE_MENU_ITEMS](NATIVE_MENU_ITEMS.md) | how its shared parts and its items move |
| [NATIVE_DRAGON_PARTICLES](NATIVE_DRAGON_PARTICLES.md) | the particles of Dragon Summoning |
| [NATIVE_MENU_INPUT](NATIVE_MENU_INPUT.md), [NATIVE_MENU_INTERACTION](NATIVE_MENU_INTERACTION.md) | buttons, and the menu in the editor |
| [NATIVE_MENU_HELP_DRAW](NATIVE_MENU_HELP_DRAW.md), [NATIVE_MENU_SOUND](NATIVE_MENU_SOUND.md) | the help text, and sounds |
| [NATIVE_MENU_RNG](NATIVE_MENU_RNG.md), [NATIVE_MENU_TRIG_DISPATCH](NATIVE_MENU_TRIG_DISPATCH.md) | random numbers, sine and cosine |
| [NATIVE_MAIN_MENU_LIFECYCLE](NATIVE_MAIN_MENU_LIFECYCLE.md), [NATIVE_SHARED_VISUAL_LIFECYCLE](NATIVE_SHARED_VISUAL_LIFECYCLE.md) | how it begins and ends, and in which order it draws |
| [NATIVE_MENU_GS](NATIVE_MENU_GS.md) | what the GS is told |
| [NATIVE_VIDEO_DISPLAY](NATIVE_VIDEO_DISPLAY.md), [PCSX2_COMPARISON_RENDERING](PCSX2_COMPARISON_RENDERING.md), [TEXTURED_MENU](TEXTURED_MENU.md) | coordinates, and comparing with PCSX2 and in a browser |
| [NATIVE_MENU_LIFECYCLE_PLAN](NATIVE_MENU_LIFECYCLE_PLAN.md), [NATIVE_MENU_PHASE6_OFFLINE](NATIVE_MENU_PHASE6_OFFLINE.md) | the plan of this work and one of its audits, as they were then |

## Other screens

| | |
| --- | --- |
| [NATIVE_OPTIONS_MENU](NATIVE_OPTIONS_MENU.md) | Options and Ranking |
| [NATIVE_CARD_SCREENS](NATIVE_CARD_SCREENS.md) | character cards: select, Customize and Dragon Summoning |
| [NATIVE_WISHES](NATIVE_WISHES.md) | Shenron, and what he grants |
| [NATIVE_Z_SURVIVOR](NATIVE_Z_SURVIVOR.md) | Z Survivor |
| [RESULTS](RESULTS.md) | after a match |

## A match

| | |
| --- | --- |
| [NATIVE_FIGHT_MOVEMENT](NATIVE_FIGHT_MOVEMENT.md) | walking, jumping, dashes and combos |
| [NATIVE_FIGHT_HITS](NATIVE_FIGHT_HITS.md), [NATIVE_FIGHT_THROWS](NATIVE_FIGHT_THROWS.md), [NATIVE_FIGHT_HOMING](NATIVE_FIGHT_HOMING.md) | blows, throws and the homing attack |
| [NATIVE_FIGHT_BLASTS](NATIVE_FIGHT_BLASTS.md), [NATIVE_FIGHT_SPECIALS](NATIVE_FIGHT_SPECIALS.md), [NATIVE_FIGHT_SKILLS](NATIVE_FIGHT_SKILLS.md) | ki blasts, special moves, and what cards add |
| [NATIVE_FIGHT_ROUNDS](NATIVE_FIGHT_ROUNDS.md), [NATIVE_SCOUTER](NATIVE_SCOUTER.md), [NATIVE_FIGHT_PAUSE](NATIVE_FIGHT_PAUSE.md) | rounds and gauges, the scouter, the pause menu |
| [ROYAL_RUMBLE](ROYAL_RUMBLE.md) | more than two fighters at once, which the original does not have |
| [NATIVE_FIGHT_COMPUTER](NATIVE_FIGHT_COMPUTER.md), [NATIVE_FIGHT_TRAINING](NATIVE_FIGHT_TRAINING.md) | how the computer plays, and Training |
| [NATIVE_SCENES](NATIVE_SCENES.md), [NATIVE_FIGHT_SIGHT](NATIVE_FIGHT_SIGHT.md) | the scenes around it, and what hides from the camera |
| [NATIVE_FIGHT_SOUND](NATIVE_FIGHT_SOUND.md) | sounds and flashes |

## Stages, and how things are drawn

| | |
| --- | --- |
| [NATIVE_STAGE_AREAS](NATIVE_STAGE_AREAS.md), [NATIVE_BYSTANDERS](NATIVE_BYSTANDERS.md) | stages with two areas, and who watches |
| [NATIVE_FIGHT_BREAKS](NATIVE_FIGHT_BREAKS.md), [NATIVE_STAGE_STATE](NATIVE_STAGE_STATE.md), [NATIVE_STAGE_BREAK_EFFECTS](NATIVE_STAGE_BREAK_EFFECTS.md) | what breaks, its state, and the pieces that fly |
| [NATIVE_STAGE_BACKGROUND](NATIVE_STAGE_BACKGROUND.md) | the colour behind a stage |
| [NATIVE_SHADING](NATIVE_SHADING.md), [NATIVE_VU_PROGRAMS](NATIVE_VU_PROGRAMS.md) | tones, outlines, and the programs of the vector unit |

## The program itself

| | |
| --- | --- |
| [NATIVE_APP_REGISTRY_GRAPH](NATIVE_APP_REGISTRY_GRAPH.md) | its 47 applications, and which starts which |
| [NATIVE_FACTORY_PROVIDER_AUDIT](NATIVE_FACTORY_PROVIDER_AUDIT.md), [NATIVE_EE_RUNTIME_TRACE](NATIVE_EE_RUNTIME_TRACE.md) | how they are made, and how to trace that |
| [FFON](FFON/5-24-2_FFON_format.md) | the format of its font |

Formats of models, sounds and stages are in [`../docs`](../docs).
