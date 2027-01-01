"""EU-beta kind-6 hit points: exact instruction evidence and the native table.

Earlier notes called object +0x60 a countdown timer. It is hit points:
0x2403D0 subtracts its second argument, which attack code supplies as damage.
No time or frame counter is involved. Nothing here executes game code.
"""
import hashlib
import struct

from arika.stage.native_stage_controls import ELF_BIAS, ELF_SHA256
from arika.stage.native_stage_state_switch import verify_native_stage_switch_elf

HIT_POINT_TABLE = 0x4858A0
# Selected by STG control record word +0x08 (parsed as parameter_index).
HIT_POINTS = (1, 20, 30, 50, 60, 70, 90, 100, 130, 200, 8000, 12000,
              500, 500, 165000, 0, 1)
# 0x4858D8 is entry 14 of the same table; 0x2403D0 passes it to nested controls.
CASCADE_DAMAGE = HIT_POINTS[14]
DAMAGE_FUNCTION = 0x2403D0
STAGE_RESET_FUNCTION = 0x240220
UPDATE_BLOCK_MASK = 0x100
DRAW_BLOCK_MASK = 0x200
HIT_BLOCK_DISABLE_MASK = 0x10

ELF_DAMAGE_WORDS = {
    # Constructor, hit-point setter and STG loader.
    0x240C20: 0x24020007,  # li v0,7: update, draw and slot +0x20 passes enabled
    0x240C28: 0xAC820028,  # object +0x28 = 7
    0x240C2C: 0x3C050800,  # type bit 0x08000000: "is a kind-6 control"
    0x240C44: 0x24020010,  # default hit-point index 16
    0x240C4C: 0xAC820058,  # store index at +0x58
    0x240C5C: 0x00C52825,  # or the type bit
    0x240C7C: 0xAC850024,  # store type word at +0x24
    0x240C84: 0xAC830060,  # default hit points at +0x60
    0x240C88: 0xAC83005C,  # default maximum at +0x5C
    0x240320: 0xAC850058,  # setter: +0x58 = index
    0x24032C: 0x246358A0,  # table base 0x4858A0
    0x240334: 0x8C630000,  # load table value
    0x240338: 0xAC830060,  # +0x60 = value
    0x240340: 0xAC83005C,  # +0x5C = value
    0x23CC6C: 0x0C08F238,  # loader recurses into children before binding targets
    0x23CCFC: 0x8EA50008,  # control record +0x08: hit-point index
    0x23CD00: 0x0C0900C8,  # jal 0x240320
    0x23CD08: 0x8EA5000C,  # control record +0x0C: break-handler index
    0x23CD0C: 0x0C0900F0,  # jal 0x2403C0
    # 0x2403D0(control, damage, vec4 *, vec4 *).
    0x2403D0: 0x27BDFFA0,  # entry
    0x2403DC: 0x8C830060,  # load hit points +0x60
    0x2403E0: 0x1860007A,  # already <= 0: no phase write
    0x2403EC: 0x00451023,  # hit points - damage
    0x2403F0: 0x1840001D,  # break when the result is <= 0
    0x2403F4: 0xAE020060,  # store hit points
    0x2404AC: 0x24020001,  # phase value 1
    0x2404B0: 0xAE020054,  # +0x54 = 1
    0x2404DC: 0x8E02006C,  # primary target
    0x2404E0: 0x14400020,  # cascade only when a primary exists
    0x240590: 0x8C4858D8,  # cascade damage from 0x4858D8
    0x2405A4: 0x24A50860,  # callback 0x240860
    0x2405A8: 0x3C070800,  # visit kind-6 controls only
    0x2405B8: 0xAFA80020,  # damage is packet word 0
    0x2405BC: 0x0C06F810,  # jal 0x1BE040
    0x24088C: 0x8D050000,  # cascade callback loads the packet damage
    0x240898: 0x0C0900F4,  # jal 0x2403D0 on the nested control
    0x2AE35C: 0x0C0900F4,  # attack path: jal 0x2403D0
    0x2AF2C0: 0x0C0900F4,  # second attack path: jal 0x2403D0
    # Target changes propagate through the subtree.
    0x2402BC: 0x24060001,  # initial primary: a2 = 1
    0x2402D0: 0x0C06F810,  # jal 0x1BE040
    0x2402D4: 0x24A509F0,  # callback 0x2409F0
    0x2402EC: 0x24A509A0,  # initial secondary: callback 0x2409A0
    0x240300: 0x0C06F810,  # jal 0x1BE040
    0x240304: 0x24070020,  # hit nodes only
    0x240748: 0x24A509A0,  # switch, primary: callback 0x2409A0
    0x24075C: 0x0C06F810,  # jal 0x1BE040
    0x240760: 0x24070020,  # hit nodes only
    0x240784: 0x24A509F0,  # switch, secondary: callback 0x2409F0
    0x240794: 0x0C06F810,  # jal 0x1BE040
    0x240798: 0x24060001,  # a2 = 1
    0x240A78: 0x0C06F810,  # nested control: its primary is traversed
    0x240AA8: 0x0C06F810,  # nested control: its secondary is traversed
    0x240AB0: 0x0000102D,  # return 0: do not descend further
    0x2409AC: 0x30420020,  # type bit 0x20: hit node
    0x2409C0: 0x0C06AF4C,  # enable: jal 0x1ABD30
    0x2409C4: 0x24050010,  # hit-block mask 0x10
    0x2409D0: 0x0C06AF5C,  # disable: jal 0x1ABD70
    0x2409D4: 0x24050010,  # hit-block mask 0x10
    0x240A24: 0x0C06AF4C,  # enable: jal 0x1ABD30
    0x240A28: 0x24050010,  # hit-block mask 0x10
    0x1BE074: 0x8C830024,  # typed traversal reads +0x24
    0x1BE078: 0x00731824,  # against the requested type mask
    0x1BE07C: 0x14600040,  # match: call back
    0x1BE084: 0x10A0003C,  # descend unless the callback returned 0
    # Stage reset 0x240220.
    0x24022C: 0x24A508D0,  # first pass: 0x2408D0
    0x24023C: 0x0C06F810,  # jal 0x1BE040
    0x240240: 0x3C070800,  # kind-6 controls
    0x24024C: 0x24A50910,  # second pass: 0x240910
    0x240254: 0x0C06F810,  # jal 0x1BE040
    0x240258: 0x3C070800,  # kind-6 controls
    0x2408D0: 0x27BDFFF0,  # separate function, not part of 0x240860
    0x2408D8: 0x8C82005C,  # load maximum
    0x2408DC: 0xAC800054,  # phase = 0
    0x2408E0: 0xAC820060,  # hit points = maximum
    0x240904: 0x24020001,  # return 1: descend
    0x240988: 0x0000102D,  # 0x240910 returns 0: outermost controls only
    0x23B3E4: 0x12A00006,  # caller is conditional
    0x23B3F8: 0x0C090088,  # jal 0x240220
    # Consumers of object +0x28 bits.
    0x1BDE0C: 0x30620001,  # update enable bit 1
    0x1BDE18: 0x30620100,  # update blocked by 0x100
    0x1BDE3C: 0x8F390018,  # dispatch vtable +0x18
    0x1BDDAC: 0x30620002,  # draw enable bit 2
    0x1BDDB8: 0x30620200,  # draw blocked by 0x200
    0x1BDDDC: 0x8F39001C,  # dispatch vtable +0x1C
    0x1BDF90: 0x02A0F809,  # pass traversal calls back
    0x1BDF98: 0x10400011,  # returned 0: skip the whole subtree
    0x1C41A0: 0x30620100,  # scene update honours 0x100
    0x1C41BC: 0x24A5DE00,  # callback 0x1BDE00
    0x1C41C8: 0x0C06F798,  # jal 0x1BDE60
    0x1C4144: 0x30620200,  # scene draw honours 0x200
    0x1C4160: 0x24A5DDA0,  # callback 0x1BDDA0
    0x1C4168: 0x0C06F798,  # jal 0x1BDE60
    0x19DA54: 0x0C06721C,  # CMeshNode +0x1C queues a draw entry: jal 0x19C870
    0x19C990: 0xAC700004,  # draw entry keeps the node pointer
    0x1C53F4: 0x304200FF,  # CClipNode update returns in-view
    0x1C5418: 0x34630A00,  # out of view: set 0xA00, which includes 0x200
    # Consumers of hit-block +0xC8 bit 0x10.
    0x1ABD44: 0x00641824,  # enable clears the bit
    0x1ABD80: 0x00651825,  # disable sets the bit
    0x1AC258: 0x3C020010,  # query reject mask, high half
    0x1AC25C: 0x34420010,  # query reject mask 0x00100010
    0x1AC26C: 0x00621024,  # test hit block
    0x1AC270: 0x14400023,  # reject: next hit block
}
# CMeshNode vtable 0x4E3700 slot +0x1C, the slot the 0x200 bit blocks.
ELF_DAMAGE_POINTERS = {0x4E371C: 0x0019D9B0}


def native_stage_hit_points(parameter_index):
    """Return the native starting hit points, or None outside the known table."""
    if type(parameter_index) is not int:
        raise ValueError('hit-point index must be an integer')
    if 0 <= parameter_index < len(HIT_POINTS):
        return HIT_POINTS[parameter_index]
    return None


def verify_native_stage_damage_elf(data):
    """Verify the exact executable, every table here, and the earlier tables."""
    if type(data) is not bytes or hashlib.sha256(data).hexdigest() != ELF_SHA256:
        raise ValueError('exact EU-beta ELF SHA-256 required')
    verify_native_stage_switch_elf(data)
    for table in (ELF_DAMAGE_WORDS, ELF_DAMAGE_POINTERS):
        for address, expected in table.items():
            if struct.unpack_from('<I', data, address - ELF_BIAS)[0] != expected:
                raise ValueError(
                    'stage damage opcode/pointer mismatch at 0x%08X' % address)
    values = struct.unpack_from(
        '<%di' % len(HIT_POINTS), data, HIT_POINT_TABLE - ELF_BIAS)
    if values != HIT_POINTS:
        raise ValueError('stage hit-point table mismatch')
    return {
        'verified_damage_words': len(ELF_DAMAGE_WORDS),
        'verified_pointers': len(ELF_DAMAGE_POINTERS),
        'verified_hit_point_entries': len(values),
        'original_runtime_executed': False,
    }
