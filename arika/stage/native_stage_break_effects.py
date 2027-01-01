"""EU-beta stage break effects: which effect each breakable stage object uses.

A kind-6 control names a break handler by index (STG control record +0x0C).
Each stage class returns its handler table from vtable slot +0x80; entry 0 is
null. A handler's class supplies the hit and break sounds, whether the object
shakes, and routines that create and update debris. The debris models are a
named group under the STG "EFFECT" root.

Only the names, numbers and addresses needed to describe that are kept here.
The debris motion of the 'wall' and 'inner_wall' families is reproduced in
arika_native_stage_break_runtime, and that of the families in
arika_native_stage_debris_tables in arika_native_stage_debris_motion and
arika_native_stage_debris_objects. The two others make no debris.
Particle effects are known by ID only. Nothing here executes game code.
"""
import hashlib
import struct

from arika.stage.native_stage_controls import ELF_BIAS, ELF_SHA256
from arika.stage.native_stage_damage import verify_native_stage_damage_elf
from arika.stage.native_stage_debris_tables import (
    GUSTS, NUMBERS, OBJECT_NUMBERS, ORDERED_PIECES, PIECES, first_copy)

GP = 0x4FF370
STAGE_TABLE_SLOT = 0x80
PLAY_SOUND_FUNCTION = 0x240E20
PARTICLE_FUNCTION = 0x28FC10
RANDOM_FUNCTION = 0x190450
SHAKE_START, SHAKE_UPDATE = 0x241310, 0x2413A0
FIND_NODE_FUNCTION = 0x19E2F0
WATER_NAME = 0x4C23C0  # the hydrant's second node, looked up by name
STATIC_INITIALISERS = (0x4D0000, 0x4E0000)
STAGE_LOADERS = (0x240000, 0x2B0000)

# Handler vtable slots.
NAME_SLOT, HIT_SOUND_SLOT, BREAK_SOUND_SLOT = 0x08, 0x14, 0x18
HIT_SHAKE_SLOT, BREAK_SHAKE_SLOT = 0x1C, 0x20
CREATE_SLOT, UPDATE_SLOT, GROUP_SLOT = 0x28, 0x2C, 0x34
PIECES_SLOT, PIECE_COUNT_SLOT, CRUMBLE_COUNT_SLOT, PARTICLE_SLOT = (
    0x38, 0x3C, 0x40, 0x44)

# Sounds are (bank, cue, radius): full volume inside half the radius, then a
# linear fall to silence at the radius (0x240E20).
FAMILIES = {
    # name: (create, update, hit sound, break sounds, shakes on hit, on break)
    'itif_1': (0x28A7B0, 0x28B440, (0, 7, 50), ((0, 1, 100),), False, False),
    'itif_2': (0x28A880, 0x28B440, (0, 7, 50), ((0, 1, 100),), False, False),
    'bush': (0x288F80, 0x2899A0, (0, 9, 50), ((0, 9, 50),), False, False),
    'tree': (0x28E360, 0x28F170, (0, 9, 50), ((0, 3, 100),), True, False),
    'large_rock_01': (0x28CC10, 0x28DB10, (0, 7, 50), ((0, 2, 150),), False, False),
    'lizard': (0x28B930, 0x28C150, None, (), False, False),
    'street_light': (0x24DA20, 0x24E820, (0, 6, 50), ((0, 6, 50),), False, False),
    'board': (0x243320, 0x243F80, (0, 6, 50), ((0, 0, 50),), False, False),
    'tree_02': (0x250320, 0x251200, (0, 9, 50), ((0, 3, 100),), True, False),
    'bush_02': (0x244590, 0x244FB0, (0, 9, 50), ((0, 9, 50),), False, False),
    'dust_box': (0x2463E0, 0x247230, (0, 6, 50), ((0, 0, 50),), False, False),
    'telephone_box': (0x24EF70, 0x24FD20, (0, 6, 50), ((0, 0, 100),), False, False),
    'highway': (0x2497C0, 0x24A4A0, (0, 7, 50), ((0, 2, 150),), False, False),
    'car': (0x245460, 0x245F60, (0, 6, 50), ((0, 4, 150),), False, True),
    'post': (0x24C5B0, 0x24CF10, (0, 6, 50), ((0, 0, 50),), False, False),
    'fire_hydrant': (0x247C70, 0x248090, (0, 7, 50), ((0, 0, 50), (2, 1, 50),), False, False),
    'spaceship': (0x24B850, 0x24C000, (0, 6, 50), ((0, 6, 50),), False, False),
    'mouse': (0x24ABB0, 0x24B230, None, (), False, False),
    'tree_03': (0x2833A0, 0x2841F0, (0, 9, 50), ((0, 3, 100),), True, False),
    'tower_03': (0x281690, 0x282F10, (0, 7, 50), ((0, 2, 200),), False, False),
    'palm_03': (0x284F20, 0x285810, (0, 9, 50), ((0, 3, 100),), True, True),
    'sky_car_03': (0x27F9B0, 0x2803C0, (0, 6, 50), ((0, 4, 150),), False, False),
    'tent': (0x280840, 0x281210, (0, 8, 50), ((0, 3, 100),), False, False),
    'yellow_car': (0x285F30, 0x286B30, (0, 6, 50), ((0, 4, 150),), False, False),
    'tower_04': (0x257F20, 0x258DF0, (0, 7, 50), ((0, 2, 150),), False, False),
    'tower_04_top': (0x257060, 0x257920, (0, 7, 50), ((0, 2, 150),), False, False),
    'agessa': (0x2714F0, 0x272450, (0, 9, 50), ((0, 3, 100),), False, False),
    'agessa_bush': (0x272C40, 0x273690, (0, 9, 50), ((0, 9, 50),), False, False),
    'large_rock_05': (0x277070, 0x277C70, (0, 7, 50), ((0, 2, 150),), False, False),
    'rock_05': (0x278390, 0x278C40, (0, 7, 50), ((0, 1, 100),), False, False),
    'house_05': (0x275A00, 0x2767F0, (0, 7, 50), ((0, 2, 150),), False, False),
    'parasol': (0x2689A0, 0x269150, (0, 9, 50), ((0, 4, 100),), False, False),
    'tree_06': (0x269900, 0x26A7F0, (0, 9, 50), ((0, 3, 100),), True, False),
    'coconut': (0x26CDD0, 0x26D890, (0, 9, 100), ((0, 9, 100),), True, True),
    'bush_06': (0x263D10, 0x264730, (0, 9, 50), ((0, 9, 50),), False, False),
    'bu_06': (0x264B90, 0x2652D0, (0, 9, 100), ((0, 9, 100),), False, False),
    'wall': (0x26AD30, 0x26B8D0, (0, 7, 50), ((0, 1, 100),), False, False),
    'inner_wall': (0x26BCC0, 0x26C910, (0, 7, 50), ((0, 0, 100),), False, False),
    'tower_07': (0x2604F0, 0x262020, (0, 7, 50), ((0, 1, 200),), False, False),
    'tank_07': (0x25D690, 0x25E080, (0, 6, 50), ((0, 4, 150),), False, True),
    'tank_07_h': (0x25F500, 0x25FFF0, (0, 6, 50), ((0, 4, 150),), False, True),
    'tank_07_f': (0x25E470, 0x25EF60, (0, 6, 50), ((0, 4, 150),), False, False),
    'airplane': (0x25B030, 0x25BB30, (0, 6, 50), ((0, 4, 150),), False, False),
    'rocket': (0x25CC70, 0x25D190, (0, 6, 50), ((0, 5, 200),), False, False),
    'large_box': (0x2A0B50, 0x2A1660, (0, 7, 50), ((0, 1, 100),), False, False),
    'small_box': (0x2A2110, 0x2A2C20, (0, 7, 50), ((0, 1, 100),), False, False),
    'house_12': (0x2A91B0, 0x2A9FA0, (0, 7, 50), ((0, 2, 150),), False, False),
    'barrel': (0x2A6550, 0x2A7100, (0, 6, 50), ((0, 0, 50),), False, False),
    'tree_12': (0x2A7BD0, 0x2A8B10, (0, 9, 50), ((0, 3, 100),), True, False),
    'car_12': (0x2AA4C0, 0x2AACD0, (0, 6, 50), ((0, 4, 150),), False, False),
    'no_debris': (0x23C500, 0x23C430, None, (), False, False),
    'no_debris_karin': (0x23C500, 0x23C430, (0, 9, 50), (), True, False),
}

HANDLER_CLASSES = {
    # class: (vtable, family, debris group, particle effect IDs)
    'CStgItif01Func': (0x4EA2C0, 'itif_1', 'itif00k', (0,)),
    'CStgItif02Func': (0x4EA300, 'itif_2', 'itif00k', (2,)),
    'CStgBush01Func': (0x4EA1C0, 'bush', 'tree1k', ()),
    'CStgBush02Func': (0x4EA200, 'bush', 'tree2k', ()),
    'CStgTree01Func': (0x4EA500, 'tree', 'tree00k', (3,)),
    'CStgTree02Func': (0x4EA540, 'tree', 'tree01k', (3,)),
    'CStgTree03Func': (0x4EA580, 'tree', 'tree03k', (3,)),
    'CStgTree04Func': (0x4EA5C0, 'tree', 'tree04k', (3,)),
    'CStg01Lrock01Func': (0x4EA3C0, 'large_rock_01', 'itef20', (0,)),
    'CStg01Lrock02Func': (0x4EA410, 'large_rock_01', 'itef21', (0,)),
    'CStg01Lrock03Func': (0x4EA460, 'large_rock_01', 'itef22', (0,)),
    'CStg01Lrock04Func': (0x4EA6E0, 'large_rock_01', 'itef23', (0,)),
    'CStg01Lrock05Func': (0x4EA730, 'large_rock_01', 'itef24', (0,)),
    'CStg01Lrock06Func': (0x4EA780, 'large_rock_01', 'itef25', (0,)),
    'CStg01Lrock07Func': (0x4EA640, 'large_rock_01', 'itef27', (0,)),
    'CStg01Lrock08Func': (0x4EA690, 'large_rock_01', 'itef28', (0,)),
    'CStg01LizardFunc': (0x4EA380, 'lizard', 'gm02', ()),
    'CStg02St147Func': (0x4E7B90, 'street_light', 'ef00', (7,)),
    'CStg02GaitouFunc': (0x4E7500, 'street_light', 'ef01', (0,)),
    'CStg02StreetFunc': (0x4E7C10, 'street_light', 'ef02', (7,)),
    'CStg02OnewayFunc': (0x4E7990, 'street_light', 'ef03', (7,)),
    'CStg02OneLightFunc': (0x4E7910, 'street_light', 'ef06', (0,)),
    'CStg02LightFunc': (0x4E7890, 'street_light', 'ef05', (0,)),
    'CStg02TwoLightFunc': (0x4E7DF0, 'street_light', 'ef04', (0,)),
    'CStg02Kanban1Func': (0x4E77F0, 'board', 'ef07', (4,)),
    'CStg02Kanban2Func': (0x4E7840, 'board', 'ef08', (4,)),
    'CStg02TreeLFunc': (0x4E7D30, 'tree_02', 'ef14', (1,)),
    'CStg02TreeRkFunc': (0x4E7D70, 'tree_02', 'ef12', (1,)),
    'CStg02TreeRnFunc': (0x4E7DB0, 'tree_02', 'ef13', (1,)),
    'CStg02SakuFunc': (0x4E7A10, 'board', 'ef11', (3,)),
    'CStg02BushGTreeFunc': (0x4E72A0, 'bush_02', 'ef15', ()),
    'CStg02DustBoxFunc': (0x4E7330, 'dust_box', 'ef10', (5,)),
    'CStg02TelBoxFunc': (0x4E7CA0, 'telephone_box', 'ef09', (8,)),
    'CStg02HIWay17Func': (0x4E75C0, 'highway', 'ef17', (12,)),
    'CStg02HIWay18Func': (0x4E7610, 'highway', 'ef18', (12,)),
    'CStg02HIWay19Func': (0x4E7660, 'highway', 'ef19', (12,)),
    'CStg02HIWay20Func': (0x4E76B0, 'highway', 'ef20', (12,)),
    'CStg02HIWay21Func': (0x4E7700, 'highway', 'ef21', (12,)),
    'CStg02HIWay22Func': (0x4E7750, 'highway', 'ef22', (12,)),
    'CStg02Wagon1Func': (0x4E7E30, 'car', None, (10,)),
    'CStg02Wagon2Func': (0x4E7E80, 'car', 'ef31', (10,)),
    'CStg02Fiat1Func': (0x4E7380, 'car', 'ef27', (9,)),
    'CStg02Fiat2Func': (0x4E73D0, 'car', None, (9,)),
    'CStg02Fiat3Func': (0x4E7420, 'car', 'ef29', (9,)),
    'CStg02Fiat4Func': (0x4E7470, 'car', None, (9,)),
    'CStg02SkyCar1Func': (0x4E7A60, 'car', 'ef24', (11,)),
    'CStg02SkyCar2Func': (0x4E7AB0, 'car', 'ef25', (11,)),
    'CStg02SkyCar3Func': (0x4E7B00, 'car', 'ef26', (11,)),
    'CStg02TaxiFunc': (0x4E7C50, 'car', 'ef23', (8,)),
    'CStg02PostFunc': (0x4E79D0, 'post', 'ef33', (5,)),
    'CStg02FireplugFunc': (0x4E74C0, 'fire_hydrant', 'ef34', (6,)),
    'CStg02SpaceshipFunc': (0x4E7B50, 'spaceship', 'ef35', (2,)),
    'CStg02MouseFunc': (0x4E78D0, 'mouse', 'gm07', ()),
    'CStg03TreeHagikiFunc': (0x4E9C60, 'tree_03', 'hagiki', (1,)),
    'CStg03TreeHajikiFunc': (0x4E9CB0, 'tree_03', 'hajiki', (1,)),
    'CStg03TreeSmkiiFunc': (0x4E9DF0, 'tree_03', 'smkii', (1,)),
    'CStg03TreeWoodeFunc': (0x4E9EE0, 'tree_03', 'woode', (1,)),
    'CStg03TowerStouurFunc': (0x4E9BD0, 'tower_03', 'stouur', ()),
    'CStg03TowerStoulFunc': (0x4E9B90, 'tower_03', 'stoul', ()),
    'CStg03YashiYashlFunc': (0x4E9F70, 'palm_03', 'yashl', (0,)),
    'CStg03YashiYasirFunc': (0x4E9FB0, 'palm_03', 'yasir', (0,)),
    'CStg03TreeTaibbFunc': (0x4E9E40, 'tree_03', 'taibb', (4,)),
    'CStg03TreeTaiooFunc': (0x4E9E90, 'tree_03', 'taioo', (4,)),
    'CStg03TreeOkbggFunc': (0x4E9D00, 'tree_03', 'okbgg', (4,)),
    'CStg03TreeOkillFunc': (0x4E9D50, 'tree_03', 'okill', (4,)),
    'CStg03TreeOkokkFunc': (0x4E9DA0, 'tree_03', 'okokk', (4,)),
    'CStg03SkycaFunc': (0x4E9AB0, 'sky_car_03', 'skyca', (6,)),
    'CStg03TentuFunc': (0x4E9B00, 'tent', 'tentu', (3,)),
    'CStg03YerowFunc': (0x4E9FF0, 'yellow_car', 'yerow', (5,)),
    'CStg03KarinTowerFunc': (0x4EA850, 'no_debris_karin', None, ()),
    'CStg04ToubuFunc': (0x4E8150, 'tower_04', 'toubu', (1,)),
    'CStg04Toubu1Func': (0x4E8110, 'tower_04_top', 'toub1', (1,)),
    'CStg05AgessaSFunc': (0x4E9280, 'agessa', 'ef01', (1,)),
    'CStg05AgessaMFunc': (0x4E9240, 'agessa', 'ef00', (1,)),
    'CStg05AgessaLFunc': (0x4E9200, 'agessa', 'ef02', (1,)),
    'CStg02BushAgessaFunc': (0x4E9300, 'agessa_bush', 'ef03', ()),
    'CStg05Lrock01Func': (0x4E9670, 'large_rock_05', 'ef04', (0,)),
    'CStg05Lrock02Func': (0x4E96B0, 'large_rock_05', 'ef05', (0,)),
    'CStg05Lrock03Func': (0x4E96F0, 'large_rock_05', 'ef06', (0,)),
    'CStg05Lrock04Func': (0x4E9730, 'large_rock_05', 'ef07', (0,)),
    'CStg05Lrock05Func': (0x4E9770, 'large_rock_05', 'ef08', (0,)),
    'CStg05Rock06Func': (0x4E97F0, 'rock_05', 'ef09', (0,)),
    'CStg05Rock07Func': (0x4E9840, 'rock_05', 'ef10', (0,)),
    'CStg05Rock08Func': (0x4E9890, 'rock_05', 'ef09', (0,)),
    'CStg05House01Func': (0x4E9440, 'house_05', 'ef11', (2,)),
    'CStg05House02Func': (0x4E9490, 'house_05', 'ef12', (2,)),
    'CStg05House03Func': (0x4E94E0, 'house_05', 'ef13', (2,)),
    'CStg05House04Func': (0x4E9530, 'house_05', 'ef14', (2,)),
    'CStg05House05Func': (0x4E9580, 'house_05', 'ef15', (2,)),
    'CStg05House06Func': (0x4E95D0, 'house_05', 'ef16', (2,)),
    'CStg06ParasolFunc': (0x4E8E50, 'parasol', 'efkasa', (3,)),
    'CStg06YashiTreeFunc': (0x4E90B0, 'tree_06', 'ef21', (2,)),
    'CStg06T01TreeFunc': (0x4E8ED0, 'tree_06', 'eft01', (0,)),
    'CStg06T06TreeFunc': (0x4E8F20, 'tree_06', 'eft06', (0,)),
    'CStg06YashinoMIFunc': (0x4E9060, 'coconut', 'efy00', ()),
    'CStg06T00BushFunc': (0x4E8E90, 'bush_06', 'eft00', ()),
    'CStg06BuFunc': (0x4E87B0, 'bu_06', 'efb14', (1,)),
    'CStg06Face0Func': (0x4E87F0, 'wall', 'efg00', (1,)),
    'CStg06Face1Func': (0x4E8840, 'wall', 'efg01', (1,)),
    'CStg06Mon0Func': (0x4E8A00, 'wall', 'efm00', (4,)),
    'CStg06Mon1Func': (0x4E8A50, 'wall', 'efm01', (4,)),
    'CStg06Mon2Func': (0x4E8AA0, 'wall', 'efm02', (4,)),
    'CStg06Mon3Func': (0x4E8AF0, 'wall', 'efm03', (4,)),
    'CStg06Inner3Func': (0x4E8910, 'inner_wall', 'efk03', (7,)),
    'CStg06Inner4Func': (0x4E8960, 'inner_wall', 'efk04', (7,)),
    'CStg06Inner5Func': (0x4E89B0, 'inner_wall', 'efk05', (7,)),
    'CStg06BlockFunc': (0x4E8720, 'wall', 'efb00', (5,)),
    'CStg06Out0Func': (0x4E8B40, 'wall', 'efk00', (6,)),
    'CStg06Out1Func': (0x4E8C80, 'wall', 'efk01', (6,)),
    'CStg06Out6Func': (0x4E8CD0, 'wall', 'efk06', (6,)),
    'CStg06Out7Func': (0x4E8D20, 'wall', 'efk07', (6,)),
    'CStg06Out8Func': (0x4E8D70, 'wall', 'efk08', (6,)),
    'CStg06Out9Func': (0x4E8DC0, 'wall', 'efk09', (6,)),
    'CStg06Out10Func': (0x4E8B90, 'wall', 'efk10', (6,)),
    'CStg06Out11Func': (0x4E8BE0, 'wall', 'efk11', (6,)),
    'CStg06Out12Func': (0x4E8C30, 'wall', 'efk12', (6,)),
    'CStg06PuarBreakFunc': (0x4EB1C0, 'no_debris', None, ()),
    'CStg07TowerCellFunc': (0x4E8620, 'tower_07', 'efba00', ()),
    'CStg07Tank1Func': (0x4E83D0, 'tank_07', 'senef00', (5,)),
    'CStg07Tank2Func': (0x4E8420, 'tank_07', 'senef15', (5,)),
    'CStg07Tank3Func': (0x4E8470, 'tank_07', 'senef04', (5,)),
    'CStg07Tank4Func': (0x4E84C0, 'tank_07', 'senef27', (5,)),
    'CStg07TankHFunc': (0x4E85A0, 'tank_07_h', 'senef09', (5,)),
    'CStg07TankFFunc': (0x4E8560, 'tank_07_f', 'senef10', (5,)),
    'CStg07AirplaneFunc': (0x4E8310, 'airplane', 'bplef21', (4,)),
    'CStg07RocketFunc': (0x4E8390, 'rocket', 'senef00', (3,)),
    'CStg10BoxL00Func': (0x4EAE20, 'large_box', 'ef00', ()),
    'CStg10BoxL01Func': (0x4EAF10, 'large_box', 'ef01', ()),
    'CStg10BoxL02Func': (0x4EAE70, 'large_box', 'ef02', ()),
    'CStg10BoxL03Func': (0x4EAEC0, 'large_box', 'ef03', ()),
    'CStg10BoxL04Func': (0x4EB000, 'large_box', 'ef04', ()),
    'CStg10BoxL05Func': (0x4EAF60, 'large_box', 'ef05', ()),
    'CStg10BoxS06Func': (0x4EAFB0, 'small_box', 'ef06', ()),
    'CStg10BoxS07Func': (0x4EB0E0, 'small_box', 'ef07', ()),
    'CStg10BoxS08Func': (0x4EB130, 'small_box', 'ef08', ()),
    'CStg12House01Func': (0x4EB510, 'house_12', 'ef00', (0,)),
    'CStg12House02Func': (0x4EB5F0, 'house_12', 'ef01', (0,)),
    'CStg12Barrel01Func': (0x4EB2B0, 'barrel', 'ef02', (0,)),
    'CStg12Barrel02Func': (0x4EB300, 'barrel', 'ef03', (0,)),
    'CStg12JarFunc': (0x4EB350, 'barrel', 'ef04', (0,)),
    'CStg12BenchFunc': (0x4EB3A0, 'barrel', 'ef05', (0,)),
    'CStg12WellFunc': (0x4EB3F0, 'barrel', 'ef08', (0,)),
    'CStg12ChairFunc': (0x4EB440, 'barrel', 'ef09', (0,)),
    'CStg12Tree01Func': (0x4EB490, 'tree_12', 'ef10', (0,)),
    'CStg12CarFunc': (0x4EB5B0, 'car_12', 'ef07', (0,)),
}

# Three car classes have a group variable that no code ever sets. Shipped
# stages never select them.
UNUSED_CLASSES = ('CStg02Wagon1Func', 'CStg02Fiat2Func', 'CStg02Fiat4Func')

STAGE_HANDLERS = {
    # stage: (table, classes for handler index 1 and up)
    '00': (0x4FCE40, ''''''.split()),
    '01': (0x48ADE0, '''
        CStgItif01Func CStgItif02Func CStgBush01Func CStgBush02Func
        CStgTree01Func CStgTree02Func CStgTree03Func CStgTree04Func
        CStg01Lrock01Func CStg01Lrock02Func CStg01Lrock03Func
        CStg01Lrock04Func CStg01Lrock05Func CStg01Lrock06Func
        CStg01Lrock07Func CStg01Lrock08Func CStg01LizardFunc'''.split()),
    '02': (0x486030, '''
        CStg02St147Func CStg02GaitouFunc CStg02StreetFunc
        CStg02OnewayFunc CStg02OneLightFunc CStg02LightFunc
        CStg02TwoLightFunc CStg02Kanban1Func CStg02Kanban2Func
        CStg02TreeLFunc CStg02TreeRkFunc CStg02TreeRnFunc CStg02SakuFunc
        CStg02BushGTreeFunc CStg02DustBoxFunc CStg02TelBoxFunc
        CStg02HIWay17Func CStg02HIWay18Func CStg02HIWay19Func
        CStg02HIWay20Func CStg02HIWay21Func CStg02HIWay22Func
        CStg02Wagon1Func CStg02Wagon2Func CStg02Fiat1Func
        CStg02Fiat2Func CStg02Fiat3Func CStg02Fiat4Func
        CStg02SkyCar1Func CStg02SkyCar2Func CStg02SkyCar3Func
        CStg02TaxiFunc CStg02PostFunc CStg02FireplugFunc
        CStg02SpaceshipFunc CStg02MouseFunc'''.split()),
    '03': (0x48A3F0, '''
        CStg03TreeHagikiFunc CStg03TreeHajikiFunc CStg03TreeSmkiiFunc
        CStg03TreeWoodeFunc CStg03TowerStouurFunc CStg03TowerStoulFunc
        CStg03YashiYashlFunc CStg03YashiYasirFunc CStg03TreeTaibbFunc
        CStg03TreeTaiooFunc CStg03TreeOkbggFunc CStg03TreeOkillFunc
        CStg03TreeOkokkFunc CStg03SkycaFunc CStg03TentuFunc
        CStg03YerowFunc CStg03KarinTowerFunc'''.split()),
    '04': (0x486A30, '''
        CStg04ToubuFunc CStg04Toubu1Func'''.split()),
    '05': (0x488140, '''
        CStg05AgessaSFunc CStg05AgessaMFunc CStg05AgessaLFunc
        CStg02BushAgessaFunc CStg05Lrock01Func CStg05Lrock02Func
        CStg05Lrock03Func CStg05Lrock04Func CStg05Lrock05Func
        CStg05Rock06Func CStg05Rock07Func CStg05Rock08Func
        CStg05House01Func CStg05House02Func CStg05House03Func
        CStg05House04Func CStg05House05Func CStg05House06Func'''.split()),
    '06': (0x487980, '''
        CStg06ParasolFunc CStg06YashiTreeFunc CStg06T01TreeFunc
        CStg06T06TreeFunc CStg06YashinoMIFunc CStg06T00BushFunc
        CStg06BuFunc CStg06Face0Func CStg06Face1Func CStg06Mon0Func
        CStg06Mon1Func CStg06Mon2Func CStg06Mon3Func CStg06Inner3Func
        CStg06Inner4Func CStg06Inner5Func CStg06BlockFunc CStg06Out0Func
        CStg06Out1Func CStg06Out6Func CStg06Out7Func CStg06Out8Func
        CStg06Out9Func CStg06Out10Func CStg06Out11Func CStg06Out12Func
        CStg06PuarBreakFunc'''.split()),
    '07': (0x487230, '''
        CStg07TowerCellFunc CStg07Tank1Func CStg07Tank2Func
        CStg07Tank3Func CStg07Tank4Func CStg07TankHFunc CStg07TankFFunc
        CStg07AirplaneFunc CStg07RocketFunc'''.split()),
    '08': (0x48AB90, '''
        CStgItif01Func CStgItif02Func CStgBush01Func CStgBush02Func
        CStgTree01Func CStgTree02Func CStgTree03Func CStgTree04Func
        CStg01Lrock01Func CStg01Lrock02Func CStg01Lrock03Func
        CStg01Lrock04Func CStg01Lrock05Func CStg01Lrock06Func
        CStg01Lrock07Func CStg01Lrock08Func CStg01LizardFunc'''.split()),
    '09': (0x4870B0, '''
        CStg02St147Func CStg02GaitouFunc CStg02StreetFunc
        CStg02OnewayFunc CStg02OneLightFunc CStg02LightFunc
        CStg02TwoLightFunc CStg02Kanban1Func CStg02Kanban2Func
        CStg02TreeLFunc CStg02TreeRkFunc CStg02TreeRnFunc CStg02SakuFunc
        CStg02BushGTreeFunc CStg02DustBoxFunc CStg02TelBoxFunc
        CStg02HIWay17Func CStg02HIWay18Func CStg02HIWay19Func
        CStg02HIWay20Func CStg02HIWay21Func CStg02HIWay22Func
        CStg02Wagon1Func CStg02Wagon2Func CStg02Fiat1Func
        CStg02Fiat2Func CStg02Fiat3Func CStg02Fiat4Func
        CStg02SkyCar1Func CStg02SkyCar2Func CStg02SkyCar3Func
        CStg02TaxiFunc CStg02PostFunc CStg02FireplugFunc
        CStg02SpaceshipFunc CStg02MouseFunc'''.split()),
    '10': (0x48DDF0, '''
        CStg10BoxL00Func CStg10BoxL01Func CStg10BoxL02Func
        CStg10BoxL03Func CStg10BoxL04Func CStg10BoxL05Func
        CStg10BoxS06Func CStg10BoxS07Func CStg10BoxS08Func'''.split()),
    '11': (0x4FCFE0, ''''''.split()),
    '12': (0x48E4A0, '''
        CStg12House01Func CStg12House02Func CStg12Barrel01Func
        CStg12Barrel02Func CStg12JarFunc CStg12BenchFunc CStg12WellFunc
        CStg12ChairFunc CStg12Tree01Func CStg12CarFunc'''.split()),
}

DEBRIS_CLASSES = {
    # class: (piece names by slot, distinct pieces, crumbling pieces)
    'CStg06Face0Func': ('''
        _1gkabef00 _1gkabef01 _1gkabef03 _1gkabef02 _1gkabef07
        _1gkabef04 _1gkabef05 _1gkabef06'''.split(), 8, 5),
    'CStg06Face1Func': ('''
        _1gkabef08 _1gkabef09 _1gkabef11 _1gkabef12 _1gkabef10
        _1gkabef13 _1gkabef14 _1gkabef14'''.split(), 7, 5),
    'CStg06Mon0Func': ('''
        _1dmonef08 _1dmonef00 _1dmonef01 _1dmonef02 _1dmonef03
        _1dmonef07 _1dmonef04 _1dmonef05'''.split(), 8, 5),
    'CStg06Mon1Func': ('''
        _1dmonef23 _1dmonef22 _1dmonef25 _1dmonef12 _1dmonef13
        _1dmonef09 _1dmonef10 _1dmonef11'''.split(), 8, 5),
    'CStg06Mon2Func': ('''
        _1uramef00 _1uramef01 _1uramef02 _1dmonef14 _1dmonef15
        _1dmonef16 _1dmonef14 _1dmonef15'''.split(), 6, 2),
    'CStg06Mon3Func': ('''
        _1uramon5 _1uramon6 _1uramon3 _1uramon4 _1dmonef18 _1dmonef19
        _1dmonef20 _1dmonef21'''.split(), 8, 4),
    'CStg06Inner3Func': ('''
        _1skabef00 _1skabef02 _1skabef03 _1skabef06 _1skabef04
        _1skabef05 _1skabef01 _1skabef07'''.split(), 8, 4),
    'CStg06Inner4Func': ('''
        _1skabef10 _1skabef9 _1skabef14 _1skabef8 _1skabef11
        _1skabef12 _1skabef13 _1skabef13'''.split(), 7, 3),
    'CStg06Inner5Func': ('''
        _1skabef17 _1skabef18 _1skabef15 _1skabef16 _1skabef18
        _1skabef18 _1skabef18 _1skabef18'''.split(), 4, 4),
    'CStg06BlockFunc': ('''
        _1kuzu19 _1butai17 _1kuzu21 _1kuzu20 _1butai16 _1butai15
        _1kuzu22 _1kuzu22'''.split(), 7, 0),
    'CStg06Out0Func': ('''
        _2lkabeef00 _2lkabeef01 _2lkabeef03 _2lkabeef04 _2lkabeef06
        _2lkabeef24 _2lkabeef25 _2lkabeef26'''.split(), 8, 8),
    'CStg06Out1Func': ('''
        _2lkabeef12 _2lkabeef58 _2lkabeef59 _2lkabeef60 _2lkabeef61
        _2lkabeef8 _2lkabeef10 _2lkabeef8'''.split(), 7, 8),
    'CStg06Out6Func': ('''
        _2lkabeef27 _2lkabeef28 _2lkabeef30 _2lkabeef31 _2lkabeef32
        _2lkabeef33 _2lkabeef34 _2lkabeef05'''.split(), 8, 8),
    'CStg06Out7Func': ('''
        _2lkabeef35 _2lkabeef36 _2lkabeef37 _2lkabeef38 _2lkabeef39
        _2lkabeef40 _2lkabeef41 _2lkabeef42'''.split(), 8, 8),
    'CStg06Out8Func': ('''
        _2lkabeef44 _2lkabeef45 _2lkabeef46 _2lkabeef47 _2lkabeef48
        _2lkabeef49 _2lkabeef07 _2lkabeef07'''.split(), 7, 8),
    'CStg06Out9Func': ('''
        _2lkabeef50 _2lkabeef51 _2lkabeef52 _2lkabeef53 _2lkabeef54
        _2lkabeef55 _2lkabeef56 _2lkabeef57'''.split(), 8, 8),
    'CStg06Out10Func': ('''
        _2lkabeef64 _2lkabeef65 _2lkabeef66 _2lkabeef67 _2lkabeef68
        _2lkabeef69 _2lkabeef70 _2lkabeef71'''.split(), 8, 8),
    'CStg06Out11Func': ('''
        _2lkabeef72 _2lkabeef73 _2lkabeef74 _2lkabeef75 _2lkabeef78
        _2lkabeef79 _2lkabeef80 _2lkabeef72'''.split(), 7, 8),
    'CStg06Out12Func': ('''
        _2lkabeef81 _2lkabeef82 _2lkabeef83 _2lkabeef84 _2lkabeef85
        _2lkabeef86 _2lkabeef87 _2lkabeef81'''.split(), 7, 8),
}

# Debris motion constants, by family. Every family shares one update routine
# body; 'wall' and 'inner_wall' differ only while creating the pieces.
SPEEDS = {'wall': 0x487F10, 'inner_wall': 0x487FA0}
SPEED_VALUES = {
    'wall': (1.3, 1.7, 1.0, 1.5, 3.0, 4.2, 2.8, 3.5),
    'inner_wall': (0.3, 0.7, 0.2, 0.5, 1.0, 1.2, 0.8, 0.25)}
SPINS = {'wall': 0x487F50, 'inner_wall': 0x487FE0}
# First row for flying pieces, second for crumbling ones.
SPIN_VALUES = (
    (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
    (0.015, 0.023, 0.03, 0.01, 0.035, 0.019, 0.027, 0.02))

ELF_BREAK_WORDS = {
    # 0x2403D0 runs the effect.
    0x24040C: 0x0320F809,  # hit without breaking: handler slot +0x14 (sound)
    0x24041C: 0x8F39001C,  # then ask slot +0x1C whether to shake
    0x2404A0: 0x44826000,  # power 1.0
    0x2404D0: 0x8F390028,  # broken: create debris with slot +0x28
    0x2404F8: 0x8F390018,  # break sound, slot +0x18
    0x240518: 0x8F390020,  # shake the replacement when slot +0x20 says so
    # Shake: y = base + amplitude * sin(2 pi * 25 * t).
    0x241340: 0x3C033ECC,  # initial amplitude 0.4
    0x2413BC: 0x3C023D0F,  # minus 0.035 for each update
    0x241414: 0x3C0241C8,  # 25 cycles per second
    0x241424: 0x0C06171E,  # sine
    # Wall debris.
    0x26B918: 0x3C024270,  # step = 60 * frame seconds
    0x26B93C: 0x46020841,  # life -= step
    0x26B9A0: 0x3C0241A0,  # fade out over the last 20
    0x26BB40: 0x3C02BE80,  # bounce: vertical speed * -0.25
    0x26BB50: 0x3C023E99,  # sideways * 0.3; rest below 0.3
    0x26BB64: 0x3C023ECC,  # spin * 0.4
    0x26BDF8: 0x3C0242F0,  # life 120
}


def native_break_handler(stage, index):
    """Describe one handler of a stage number such as '06'; None for no effect.

    An index past the table reads the zero word after it, as stage 05 does.
    """
    if stage not in STAGE_HANDLERS:
        raise ValueError('unknown stage number: %r' % (stage,))
    names = STAGE_HANDLERS[stage][1]
    if type(index) is not int or index < 0:
        raise ValueError('invalid break handler index: %r' % (index,))
    if not 0 < index <= len(names):
        return None
    return native_break_class(names[index - 1])


# Particle effects that the create routine names itself, not the class.
FAMILY_PARTICLES = {
    'large_box': (14,), 'small_box': (14,), 'tower_03': (2,), 'tower_07': (6,)}


def native_break_class(name):
    vtable, family, group, particles = HANDLER_CLASSES[name]
    particles = particles or FAMILY_PARTICLES.get(family, ())
    create, update, hit, broken, hit_shake, break_shake = FAMILIES[family]
    pieces = DEBRIS_CLASSES.get(name)
    values = ()
    if name in PIECES:
        names, values = PIECES[name]
        pieces = names.split(), first_copy(family, name), None
    return {
        'class': name, 'vtable': vtable, 'family': family, 'group': group,
        'create': create, 'update': update, 'particles': particles,
        'hit_sound': hit, 'break_sounds': broken,
        'shakes_when_hit': hit_shake, 'shakes_when_broken': break_shake,
        'motion_recovered': pieces is not None,
        'pieces': tuple(pieces[0]) if pieces else (),
        'ordered_pieces': ORDERED_PIECES.get(family, 0),
        'piece_count': pieces[1] if pieces else None,
        'crumble_count': pieces[2] if pieces else None,
        'values': values,
    }


def stage_number(path):
    """Stage number from an 's06a'-style file name; None when there is none."""
    name = str(path).replace('\\', '/').rsplit('/', 1)[-1].lower()
    number = name[1:3]
    return number if name[:1] == 's' and number in STAGE_HANDLERS else None


class _c_elf:
    """Just enough constant tracking to read the original's small getters."""

    def __init__(self, data):
        self.m_data = data

    def word(self, address):
        return struct.unpack_from('<I', self.m_data, address - ELF_BIAS)[0]

    def text(self, address):
        start = address - ELF_BIAS
        return self.m_data[start:self.m_data.index(b'\0', start)].decode('ascii')

    def floats(self, address, count):
        return struct.unpack_from('<%df' % count, self.m_data, address - ELF_BIAS)

    @staticmethod
    def step(word, registers, floats=None):
        op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
        rd, immediate = word >> 11 & 31, word & 0xFFFF
        near = (immediate ^ 0x8000) - 0x8000
        base = registers.get(rs)
        if type(base) is tuple and op != 0:
            base = None
        if op == 0x0F:
            registers[rt] = immediate << 16
        elif op == 0x09:
            registers[rt] = None if base is None else base + near
        elif op == 0x0D:
            registers[rt] = None if base is None else base | immediate
        elif op == 0x23:  # loads are kept as ('at', address)
            registers[rt] = None if base is None or type(base) is tuple else (
                'at', base + near)
        elif op == 0 and word & 63 in (0x21, 0x2D) and rt == 0 and word:
            registers[rd] = base
        elif op == 0x11 and rs == 4 and floats is not None:
            floats[rd] = registers.get(rt)

    def routine(self, function):
        """Yield a routine's words, each delay slot before its jump."""
        address = function
        while True:
            word = self.word(address)
            jumps = word == 0x03E00008 or word >> 26 == 3
            if jumps:
                yield self.word(address + 4)
            yield word
            if word == 0x03E00008:
                return
            address += 8 if jumps else 4

    def constant(self, function):
        registers = {0: 0, 28: GP}
        for word in self.routine(function):
            self.step(word, registers)
        return registers.get(2)

    def sounds(self, function):
        registers, floats, result = {0: 0, 28: GP}, {}, []
        for word in self.routine(function):
            if word == 0x0C000000 | PLAY_SOUND_FUNCTION >> 2:
                radius = struct.unpack('<f', struct.pack('<I', floats[12]))[0]
                result.append((registers[4], registers[5], radius))
            else:
                self.step(word, registers, floats)
        return result

    def group_names(self):
        """Group variable to node name, from the stage loaders' lookups."""
        registers, found, result = {0: 0, 28: GP}, None, {}
        pending = None
        for address in range(*STAGE_LOADERS, 4):
            word = self.word(address)
            self.step(word, registers)
            if pending is not None:
                found, pending = registers.get(5), None
            elif word == 0x0C000000 | FIND_NODE_FUNCTION >> 2:
                pending = True
            elif word >> 26 == 3:
                found = None
            elif word >> 16 == 0xAF82 and found:  # sw v0,offset(gp)
                result[GP + ((word & 0xFFFF ^ 0x8000) - 0x8000)] = (
                    self.text(found))
                found = None
        return result

    def static_vtables(self):
        """Object address to vtable, from the static initialisers' stores."""
        registers, result = {0: 0, 28: GP}, {}
        for address in range(*STATIC_INITIALISERS, 4):
            word = self.word(address)
            if word >> 26 == 0x2B:
                base = registers.get(word >> 21 & 31)
                if type(base) is int:
                    result[base + ((word & 0xFFFF ^ 0x8000) - 0x8000)] = (
                        registers.get(word >> 16 & 31))
            else:
                self.step(word, registers)
        return result


def verify_native_stage_break_effects_elf(data):
    """Check the exact executable and every table in this module against it."""
    if type(data) is not bytes or hashlib.sha256(data).hexdigest() != ELF_SHA256:
        raise ValueError('exact EU-beta ELF SHA-256 required')
    verify_native_stage_damage_elf(data)
    elf = _c_elf(data)

    def check(condition, what):
        if not condition:
            raise ValueError('stage break effect mismatch: ' + what)

    for address, expected in ELF_BREAK_WORDS.items():
        check(elf.word(address) == expected, 'word at 0x%08X' % address)
    vtables, groups = elf.static_vtables(), elf.group_names()
    for stage, (table, names) in STAGE_HANDLERS.items():
        for index, name in enumerate(names, 1):
            handler = elf.word(table + index * 4)
            check(vtables.get(handler) == HANDLER_CLASSES[name][0],
                  'stage %s handler %d' % (stage, index))
        if names:
            check(elf.word(table) == 0, 'stage %s handler 0' % stage)
            check(vtables.get(elf.word(table + 4 * len(names) + 4)) is None,
                  'stage %s table length' % stage)
    for name in HANDLER_CLASSES:
        info = native_break_class(name)
        slot = lambda offset: elf.word(info['vtable'] + offset)
        pointer = elf.constant(slot(NAME_SLOT))[1]
        check(elf.text(elf.word(pointer)) == name, name + ' name')
        check((slot(CREATE_SLOT), slot(UPDATE_SLOT)) ==
              (info['create'], info['update']), name + ' routines')
        if info['family'] not in ('no_debris', 'no_debris_karin'):
            variable = elf.constant(slot(GROUP_SLOT))[1]
            check(groups.get(variable) == info['group'], name + ' group')
        hit = [info['hit_sound']] if info['hit_sound'] else []
        check(elf.sounds(slot(HIT_SOUND_SLOT)) == hit, name + ' hit sound')
        check(elf.sounds(slot(BREAK_SOUND_SLOT)) == list(info['break_sounds']),
              name + ' break sounds')
        check((elf.constant(slot(HIT_SHAKE_SLOT)),
               elf.constant(slot(BREAK_SHAKE_SLOT))) ==
              (info['shakes_when_hit'], info['shakes_when_broken']),
              name + ' shake')
        if not info['motion_recovered']:
            continue
        if info['family'] in ORDERED_PIECES or not info['pieces']:
            continue
        table = elf.constant(slot(PIECES_SLOT))
        check(tuple(elf.text(elf.word(table + 4 * index))
                    for index in range(len(info['pieces'])))
              == info['pieces'], name + ' pieces')
        if name in PIECES:
            for offset, value in zip((0x3C, 0x40, 0x44), info['values']):
                check(elf.constant(slot(offset)) == value, name + ' values')
            continue
        check((elf.constant(slot(PIECE_COUNT_SLOT)),
               elf.constant(slot(CRUMBLE_COUNT_SLOT))) ==
              (info['piece_count'], info['crumble_count']), name + ' counts')
        if info['family'] == 'wall':
            check((elf.constant(slot(PARTICLE_SLOT)),) == info['particles'],
                  name + ' particle')
    single = lambda values: tuple(
        struct.unpack('<f', struct.pack('<f', value))[0] for value in values)
    for family in SPEEDS:
        check(elf.floats(SPEEDS[family], 8) == single(SPEED_VALUES[family]),
              family + ' speeds')
        check(elf.floats(SPINS[family], 16) ==
              single(SPIN_VALUES[0] + SPIN_VALUES[1]), family + ' spins')
    for family, (speeds, speed_rows, spins, spin_rows) in NUMBERS.items():
        for table, rows in ((speeds, speed_rows), (spins, spin_rows)):
            flat = sum(rows, ())
            check(elf.floats(table, len(flat)) == single(flat),
                  family + ' speeds or spins')
    for family, kinds in OBJECT_NUMBERS.items():
        for kind, rows in kinds.items():
            for table, row in rows:
                check(elf.floats(table, len(row)) == single(row),
                      '%s %s' % (family, kind))
    check(elf.text(WATER_NAME) in PIECES['CStg02FireplugFunc'][0],
          'water node name')
    for family, (table, gusts) in GUSTS.items():
        check(elf.floats(table, 4) == single(gusts), family + ' gusts')
    return {
        'verified_break_words': len(ELF_BREAK_WORDS),
        'verified_stage_tables': len(STAGE_HANDLERS),
        'verified_handler_classes': len(HANDLER_CLASSES),
        'verified_debris_classes': len(DEBRIS_CLASSES) + len(PIECES),
        'original_runtime_executed': False,
    }
