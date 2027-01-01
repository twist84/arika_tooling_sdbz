# Menu sounds

`arika/menu/menu_sound.py` plays what the menu screens ask for, from the opened
archive. **Sound** and **Music** in the Main menu tab turn it off.

- The screens return pairs of a bank and a number, compared with the arguments
  of `0x2FC680` and `0x2FC840` in the original.
- Banks are loaded by `0x2FBCC0`: 0 `snd/stdeff`, 4 `snd/selchr`, 7
  `snd/etceff`, 8 a voice bank. Bank 8 is `snd/mmuvoi` in the main menu
  (`0x3FDF90`), `snd/optvoi` in the options (`0x41912C`) and `snd/etcvoi`
  elsewhere. The narrator chosen in Sound Options picks the file's ending
  (`0x4A3E60`-`0x4A3EA0`).

| Main menu | Sound | Code |
| --- | --- | --- |
| ready | 8, 0: "main menu" | `0x37A120` |
| another item | 7, 14 | `0x37A100` |
| one second on an item | 8, item + 1: its description | `0x37A140` |
| confirm, cancel | 0, 2 and 0, 3; the voice stops | `0x333E40`, `0x333E60` |

- The menu's music is entry 25 of the table at `0x49A6A0` (`sqm/menu_in`, then
  `sqm/menu_lp` again and again), the character select's is entry 0. It goes on
  into Dragon Summoning, Customize and the options (`0x3FE0B0`).

Not reproduced: the console's reverberation, the exact mixing of its sound chip,
the short fades between pieces of music and the other music that Customize
plays while a card changes.
