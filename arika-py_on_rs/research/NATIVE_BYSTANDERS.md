# Who watches the match

Some stages have living things that are no part of `sNNa.stg`: models `stg/sgmkNN/sgmkNN`
with motions of their own (`.pmt`). The list of files of a stage names them (`0x4F8580` and on).
`arika_bystanders.py` moves them and `c_onlooker` in `arika_fight_view.py` draws them.

| Stage | Model | Who | Set up, each frame | Here |
| --- | --- | --- | --- | --- |
| 7 | `sgmk31` | Mr. Satan | `0x298CD0`, `0x298F70` | yes |
| 4 | `sgmk33` | Chiaotzu | `0x2A30F0`, `0x2A3390` | yes |
| 2, 9 | `sgmk27` (`27b`) | Great Saiyaman | `0x28FDB0`, `0x290150` | no |
| 2, 9 | `sgmk35` (`35b`) | | `0x2A5AE0` | no |
| 6 | `sgmk20` | a man in a suit | `0x266DA0`, `0x267000` | no |
| | `sgmk30` | | `0x297C80`, `0x297F50` | no |
| | `sgmk10` | | `0x27A690`, `0x27A990` | no |
| | `sgmk13` | somebody on a carpet | `0x27BC90` | no |
| | `sgmk26` | | `0x27C100`, `0x27C4E0` | no |
| | `sgmk41` | a monkey | `0x2AB230`, `0x2AB4D0` | no |
| | `sgmk01` | something with wings | | no |

- Mr. Satan stands at (-110, 12, -220). Out of 16 times he laughs 12 (`0x48DEC0`), and each time
  looks between the fighters. While one of them is within 100 of him he cowers.
- He can also run away and fall (states 7 to 12, motions 3105 to 3107), when `+0x14` of him is 1
  or 2. What sets it was not found, and that is not here.
- Chiaotzu has 20 places above the Snake Way (`0x48E6D0`), and goes half a unit in a frame. He
  stays for 5 to 10 seconds, and every 4 seconds begins one of four motions.
- The original blends from one motion to the next for half a second; here they change at once.

Checked beside footage of the original: where Mr. Satan stands, and that he laughs.
