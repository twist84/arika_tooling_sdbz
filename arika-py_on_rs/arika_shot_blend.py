"""How the parts of a shot go over what is behind them.

A model covers it as its picture is clear, unless the original sets another
way for it (`0x19D7C0`, `+0x1CC`): 1 covers, 2 adds its light, and 3 takes
light away. See `research/NATIVE_FIGHT_BLASTS.md`.
"""
COVERS, SOLID, ADDS, TAKES = 'clear', 'solid', 'light', 'dark'

# By the class of `arika_shots.py`: of its model, and of parts that differ.
# One that is not here goes like the class that it comes from.
WAYS = {
    'c_shot': (ADDS, {}),
    'c_worn': (COVERS, {}),                         # 0x222220
    'c_under': (COVERS, {}),                        # 0x3C1260
    'c_left_behind': (COVERS, {}),                  # 0x3C7BA0
    'c_loaded': (COVERS, {}),                       # 0x3C8210
    'c_sphere': (COVERS, {}),                       # 0x3A97F0
    'c_grows': (COVERS, {}),                        # 0x3C8D80
    'c_late': (COVERS, {}),                         # 0x3DEAF0
    'c_big_burst': (COVERS, {'BdCA': ADDS}),        # 0x3A9210
    'c_whip': (COVERS, {}),                         # 0x3CE9B0
    'c_first': (COVERS, {'HdAA': ADDS}),            # 0x3BFF30
    'c_lengthens': (ADDS, {}),                      # 0x3C98A0
    'c_returns': (ADDS, {}),                        # 0x21E320, 0x201B80
    'c_spat': (COVERS, {}),                         # 0x3DD350
    'c_barrier': (COVERS, {'HdAA': ADDS}),          # 0x220F90
    'c_outburst': (ADDS, {'HdAB': COVERS}),         # 0x3AF740
    'c_shout': (COVERS, {}),                        # 0x3D8880
    'c_breath': (TAKES, {}),                        # 0x3A3F70
    'c_gale': (COVERS, {}),                         # 0x3DF730
    'c_mine': (TAKES, {'HdAA': ADDS}),              # 0x3A4F30
    'c_set_off': (TAKES, {'HdAA': ADDS}),           # 0x3A68C0
    'c_shouted': (TAKES, {}),                       # 0x3AE0B0
    'c_charged': (TAKES, {}),                       # 0x3BB180
    'c_drill': (ADDS, {'HdAA': TAKES, 'BdAB': TAKES}),      # 0x3B4FB0
    'c_called': (ADDS, {'BlAA': TAKES}),            # 0x3C1780
    'c_flash_down': (COVERS, {'HdAA': ADDS, 'HdAB': TAKES}),    # 0x3AAE40
    'c_crater': (ADDS, {'HdBB': TAKES}),            # 0x3ABCE0
    'c_spit': (COVERS, {'HdAA': TAKES}),            # 0x3B90D0, 0x3B9CF0
    'c_bursts': (COVERS, {'BDAB': TAKES, 'BLAA': ADDS}),    # 0x3DE460
    'c_scatters': (COVERS, {'HdAA': ADDS}),         # 0x3BE160
    'c_blown': (COVERS, {}),                        # 0x3D36F0
    # These hide what is behind them as well.
    'c_corner': (SOLID, {}),                        # 0x3B8150
    'c_rises': (SOLID, {}),                         # 0x3B88B0
    'c_bomb': (SOLID, {}),                          # 0x3D3B10
    'c_shell': (SOLID, {}),                         # 0x3D4230
    'c_strewn': (SOLID, {}),                        # 0x3D47A0
    'c_ring': (SOLID, {}),                          # 0x3DB590
    'c_splits': (SOLID, {'Hdaa': ADDS, 'BdBE': ADDS}),      # 0x3D4480
    'c_splinter': (COVERS, {
        'BdAB': SOLID, 'Hdaa': ADDS, 'BdBE': ADDS})}        # 0x3D6CB0


# Colors that a class gives to parts, and how strong they are (0x19D690).
RED = 1.0, 0.0, 0.1255, 1.0
COLORS = {
    'c_drill': {'HdAB': RED, 'BdAA': RED, 'BdBA': RED},     # 0x3B4FB0
    'c_comet': {None: (0.251, 0.5804, 1.0, 0.502)},         # 0x3D1F30
    'c_ring': {None: (0.9725, 0.5804, 0.5412, 1.0)},        # 0x4B1E50
    'c_bursts': {None: (1.0, 0.5882, 0.3922, 1.0)},         # 0x4B2210
    'c_first': {'HdAA': (1.0, 1.0, 1.0, 0.5)},              # 0x3BFF30
    'c_lengthens': {}, 'c_returns': {}, 'c_spat': {},
    'c_beamlet': {None: (1.0, 1.0, 1.0, 0.5)},              # 0x3BAB20
    'c_charged': {None: (1.0, 1.0, 1.0, 0.5)}}              # 0x3BB180
PLAIN = 1.0, 1.0, 1.0, 1.0


def color(shot, name):
    """Of the part `name`: red, green, blue and how strong."""
    if hasattr(shot, 'hue'):                        # it changes
        return shot.hue()
    if hasattr(shot, 'tint'):
        return (*shot.tint(name), 1.0)
    for kind in type(shot).__mro__:
        if kind.__name__ in COLORS:
            parts = COLORS[kind.__name__]
            return parts.get(name[-4:], parts.get(None, PLAIN))
    return PLAIN


def way_of(kind, name):
    all_of_it, parts = WAYS[kind]
    return parts.get(name[-4:], all_of_it)


def way(shot, name):
    """How the part `name` of its model is drawn."""
    for kind in type(shot).__mro__:
        if kind.__name__ in WAYS:
            return way_of(kind.__name__, name)
    return getattr(shot, 'm_how', ADDS)


def layers(shot, name):
    """All that is drawn of a part: what `seen` has, its color and its way."""
    if hasattr(shot, 'layers'):
        return shot.layers(name)
    return [(*one, color(shot, name), way(shot, name))
            for one in shot.seen(name)]
