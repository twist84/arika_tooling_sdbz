# Who watches the match

Some stages have living things that are no part of `sNNa.stg`: models `stg/sgmkNN/sgmkNN`
with motions of their own (`.pmt`). The list of files of a stage names them (`0x4F8580` and on).
`arika_rules::bystanders` (`arika-rs/arika_rules/src/bystanders.rs`) moves them,
`arika/fight/bystanders.py` tells their files, and `c_bystander_body` in
`arika/fight/fight_view.py` draws those who are in the picture.

| Stage | Model | Who | Set up, each frame |
| --- | --- | --- | --- |
| 2, 9 | `sgmk27` (`27b`) | Suppaman, on his skateboard | `0x28FDB0`, `0x290150` |
| 2, 9 | `sgmk35` (`35b`) | Oolong, who drives the taxi | `0x2A5AE0`, `0x2A5D40` |
| 3, above | `sgmk13` | Mr. Popo on a carpet | `0x27BC90`, `0x27BED0` |
| 3, below | `sgmk10` | Upa, beside his tent | `0x27A690`, `0x27A990` |
| 4 | `sgmk33` | Chiaotzu | `0x2A30F0`, `0x2A3390` |
| 5 | `sgmk30` | a Namekian, which one is not known | `0x297C80`, `0x297F50` |
| 6 | `sgmk20` | the announcer | `0x266DA0`, `0x267000` |
| 7 | `sgmk31` | Mr. Satan | `0x298CD0`, `0x298F70` |
| 12 | `sgmk41` | Bubbles | `0x2AB230`, `0x2AB4D0` |

## Those who wait for something to break

What breaks sets a flag of the stage, `+4`, and a thing of the stage hands it on.

- The telephone box of stage 2 (`CStg02TelBoxFunc`, `0x24EF70`) lets Suppaman out, each time
  (`0x290780`). His place is in the box.
- Any car there (`0x245460`) lets Oolong out (`0x2A64A0`), once in a match. His place is
  that of the taxi.
- The plane beside the ring of stage 7 (`CStg07AirplaneFunc`, `0x25B030`) makes Mr. Satan run to
  (-300, 12, -200), and on to (-500, 12, -105), where he stays (`0x29A440`).

## What they do

- Mr. Satan: out of 16 times he laughs 12 (`0x48DEC0`), and each time looks between the
  fighters. While one of them is within 100 of him he cowers.
- Chiaotzu has 20 places above the Snake Way (`0x48E6D0`), and goes half a unit in a frame. He
  stays for 5 to 10 seconds, and every 4 seconds begins one of four motions.
- The Namekian has four places (`0x48DE50`), and is startled within 50.
- The announcer paces 13 to each side once in 16 times (`0x487BD0`), and steps 17 aside from who
  comes within 50.
- Upa is a third of his size, on a circle of 25. Within 40 he jumps and runs the other way.
- Bubbles hops when the fighters are higher than the top of the planet, and runs around it
  from who comes within 32. That he stands on the ground of it, 300 from its middle, was
  not read but follows from the picture.

## Not here

- `sgmk26` of stage 3, a blue cat on a yellow cloud, comes down from above when something breaks (`0x27C100`, `0x27C4E0`,
  `0x27D750`), and swings. What breaks was not settled.
- `sgmk01`, with wings, is in the list of stage 1. What moves it was not found.
- Mr. Satan can also fall (states 7 to 10), near his last place.
- The dust when Suppaman jumps, and the blend of half a second from one motion to the next.

Nothing in the files names them. Oolong wears what he does in the scene of the wishes
(`sgmk40`); the others are told by how they look and where they are.

Checked beside footage of the original: where Mr. Satan stands, and that he laughs.
