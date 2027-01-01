"""Tables of the EU-beta options menu (`CAppOptionModeMain`, app 46).

Texts come from the string blocks that 0x3A3750 returns, page rows from the
16-byte records each page class hands out, and layout numbers from the drawing
code. No game artwork is included: textures are named by archive path.
"""

# Texture slot -> (archive file, image index).
TEXTURES = {
    'background': ('dis/d03/d03t0606.pix', 0),
    'window': ('dis/d01/d01t1001.pix', 0),
    'buttons': ('dis/d00/d00t0401.pix', 0),
    'icons': ('dis/option.pix', 0),
    'titles_a': ('dis/option.pix', 1),
    'titles_b': ('dis/option.pix', 2),
}
FONT_FILE = 'font/5-24-2.fon'

# Page title: texture and top row of a 256x48 strip (0x4AB580, 0x3A2360).
TITLES = {
    'options': ('titles_a', 192), 'game': ('titles_b', 0),
    'keys': ('titles_b', 48), 'sound': ('titles_b', 96),
    'monitor': ('titles_b', 144), 'memory_card': ('titles_b', 192),
}

OPTIONS_LABELS = (  # text 0x13B
    'Game Options', 'Key Config', 'Sound Options', 'Monitor Options',
    'Ranking', 'Save/Load', 'Back to Main Menu')
OPTIONS_MESSAGES = (  # text 0x13C
    'Difficulty, # of rounds, and other game settings.',
    'Customize the controls.', 'Stereo/mono and volume controls.',
    'Set the position and layout of the screen.',
    'Display all the various rankings.',
    'Save/Load data from the Memory Card (PS2).', 'Return to Main Menu')

WALLPAPERS = (  # text 0x146
    'Default', 'Title Logo', 'Chichi', 'Vegeta', 'Android #16', 'Frieza',
    'Androids', 'Old Enemy', 'Z Fighters', 'Random')
# 0x4A4DE0 lists the characters; 0x2D1AF0 supplies their names.
NARRATORS = (
    'Default', 'VEGETA', 'KING PICCOLO', 'GOKU', 'MAJIN BUU', 'VIDEL')
KEY_ACTIONS = (  # text 0x14C, in the order of the button masks at 0x4A4770
    'Light Attack', 'Strong Attack', 'Homing Attack(L)', 'Homing Attack(H)',
    'Throw', 'Inherited Skill', 'Guard', 'Jump/Flight', 'Dash', '------')
# Default action per button row, from the masks at 0x483900.
KEY_DEFAULTS = (0, 1, 6, 7, 4, 8, 2, 3)
# Top-left corner and height of each row's 16-pixel button picture (0x4A4840).
KEY_ICONS = (
    (16, 0, 15), (32, 0, 15), (0, 0, 15), (48, 0, 15),
    (32, 16, 16), (48, 16, 16), (0, 32, 16), (16, 32, 16))


def _choice(key, label, choices, default, message=''):
    return {'kind': 'choice', 'key': key, 'label': label,
            'choices': tuple(choices), 'default': default, 'message': message}


def _number(key, label, limits, default, message=''):
    low, high, step = limits
    return {'kind': 'number', 'key': key, 'label': label, 'low': low,
            'high': high, 'step': step, 'default': default, 'message': message}


def _action(label, action, message=''):
    return {'kind': 'action', 'action': action, 'label': label,
            'message': message}


def _back(label, message='', action=None):
    return {'kind': 'back', 'action': action, 'label': label,
            'message': message}


VOLUME = (0, 10, 1)  # 0x4A4D20

# Rows of each settings page, in screen order. `columns` and `rows` size the
# window (0x337B20); `bar_x` is where volume-style bars start.
PAGES = {
    'game': {  # CMenuGameOption: init 0x33A220, records 0x4A4C60
        'title': 'game', 'columns': 0x1E, 'bar_x': 193.0, 'rows': (
            _choice('difficulty', 'Difficulty',
                    ('Easy', 'Normal', 'Hard', 'Very Hard'), 1,
                    'Set the difficulty level.'),
            _number('damage', 'Damage', (1, 8, 1), 3,
                    'Set the level of damage.'),
            _number('rounds', 'Rounds', (1, 5, 2), 3,
                    'Set the number of rounds per match.'),
            _choice('time', 'Time',
                    ('45 sec', '60 sec', '80 sec', '99 sec', '\u221e'), 2,
                    'Set the amount of time per match.'),
            _choice('stage_select', 'Stage Select', ('On', 'Off'), 0,
                    'Set the Stage Select indicator.'),
            _choice('wallpaper', 'Wallpaper', WALLPAPERS, 0,
                    'Set the wallpaper for Customize Mode.'),
            _action('Default', 'defaults',
                    'Return the settings to the defaults.'),
            _back('Back', 'Return to the Options Menu'))},
    'sound': {  # CMenuSoundSetting: init 0x33AE50, records 0x4A4D30
        'title': 'sound', 'columns': 0x21, 'bar_x': 206.0, 'rows': (
            _choice('speakers', 'Speakers', ('Stereo', 'Mono'), 0,
                    'Select stereo or mono.'),
            _choice('narration', 'Narration', NARRATORS, 0,
                    'Set narration voice.'),
            _number('bgm_volume', 'BGM Volume', VOLUME, 10,
                    'Adjust the volume of the background music.'),
            _number('se_volume', 'SE Volume', VOLUME, 10,
                    'Adjust the volume of the sound effects.'),
            _number('voice_volume', 'Voice Volume', VOLUME, 10,
                    'Adjust the volume of the voices.'),
            _action('Default', 'defaults',
                    'Return the settings to the defaults.'),
            _back('Back', 'Return to the Options Menu'))},
    'monitor': {  # CMenuDisplaySetting: init 0x34A720, records 0x4A63B0
        'title': 'monitor', 'columns': 0x14, 'rows': (
            _action('Screen Position', 'position',
                    'Adjust the positioning of the screen.'),
            _action('Layout', 'layout', 'Configure the layout.'),
            _back('Return', 'Return to the Options Menu'))},
    'memory_card': {  # CMenuMemoryCard: init 0x358810, records 0x4A67A0
        'title': 'memory_card', 'columns': 0x1C, 'rows': (
            _back('Save', 'Your progress is saved to the memory card (PS2).',
                  'save'),
            _back('Load', 'Reading save data.', 'load'),
            _choice('auto_save', 'Auto-Save', ('On', 'Off'), 1,
                    'Setting Auto-Save.'),
            _back('Back', 'Return to Options.'))},
    'keys': {  # CMenuKeyConfig: init 0x3340E0, records 0x4A4790
        'title': 'keys', 'columns': 0x1B, 'rows': tuple(
            _choice('button_%d' % index, None, KEY_ACTIONS, default)
            for index, default in enumerate(KEY_DEFAULTS)) + (
            _choice('vibration', 'Vibration', ('On', 'Off'), 1),
            _action('Default', 'defaults'), _back('Back'))},
}

POSITION_TEXT = (  # text 0x149
    'directional buttons left/right X Axis',
    'directional buttons up/down Y Axis', 'Select button: Default')
LAYOUT_TEXT = (  # text 0x14A
    'Upper Indicator', 'Lower Indicator', 'Y coordinates',
    'Select button: Default', '\uff0b')

WHITE = (1.0, 1.0, 1.0, 1.0)      # labels and default values (0x5E7AD0)
CHANGED = (1.0, 0.5, 0.4, 1.0)    # a value that is not the default (0x4A4880)
DISABLED = (0.6, 0.6, 0.6, 1.0)   # a row with nothing to choose (0x4A4890)
BAR_DEFAULT = (0.7098039, 0.8980392, 0.09803922, 1.0)  # 0x4A4CF0
BAR_CHANGED = (1.0, 0.8941177, 0.0, 1.0)               # 0x4A4D00
