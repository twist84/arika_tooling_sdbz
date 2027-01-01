"""Plays the sounds that the menu screens ask for.

The screens return pairs of a sound bank and a number, as the original passes
them to `0x2FC680` and `0x2FC840`. `c_menu_mixer` finds the samples in the
opened archive and mixes them into 48 kHz stereo; `c_menu_sound` sends that to
the computer's speakers. Nothing here ships game sounds.
"""
import numpy as np

from arika.formats import builds
from arika.formats.audio import ase_samples, ams_channels, decode_adpcm

RATE = 48000
# Files of the sound banks (0x2FBCC0); the voices follow the chosen narrator.
BANKS = {0: 'snd/stdeff', 2: 'snd/comeff', 3: 'snd/comvoi', 4: 'snd/selchr',
         7: 'snd/etceff', 8: 'snd/etcvoi'}
SPOKEN = 'snd/etcvoi', 'snd/mmuvoi', 'snd/comvoi'
NARRATORS = '', '_vg', '_pd', '_gk', '_b1', '_vd'       # 0x4A3E80
# What bank 8 holds in the main menu and in the options.
MENU_VOICES, OPTION_VOICES = 'snd/mmuvoi', 'snd/optvoi'
VOICE_BANKS = 3, 8
# Start, loop and volume (0x49A6A0).
MUSIC = {'menu': ('sqm/menu_in', 'sqm/menu_lp', 0.46),
         'select': ('sqm/sel_in', 'sqm/sel_lp', 0.70),
         'new wish': ('sqm/me01', None, 0.70),
         'granted': ('sqm/s_ngai', None, 0.90),
         # Those of matches, by their number; some are all loop.
         1: ('sqm/st01a_in', 'sqm/st01a_lp', 0.60),
         2: ('sqm/st01a_in', 'sqm/st01a_lp', 0.39),
         3: ('sqm/st02a_in', 'sqm/st02a_lp', 0.36),
         4: ('sqm/st03a_in', 'sqm/st03a_lp', 0.45),
         7: ('sqm/st04b_in', 'sqm/st04b_lp', 0.55),
         8: ('sqm/st05a_in', 'sqm/st05a_lp', 0.65),
         10: ('sqm/st06a', 'sqm/st06a', 0.51),
         11: ('sqm/st07a_in', 'sqm/st07a_lp', 0.55),
         12: ('sqm/st08a', 'sqm/st08a', 0.55),
         13: ('sqm/st09a_in', 'sqm/st09a_lp', 0.58),
         14: ('sqm/st10a_in', 'sqm/st10a_lp', 0.58),
         15: ('sqm/st01a_in', 'sqm/st01a_lp', 0.58),
         16: ('sqm/st12a_in', 'sqm/st12a_lp', 0.58),
         21: ('sqm/knrn_in', 'sqm/knrn_lp', 0.60),
         22: ('sqm/boss_in', 'sqm/boss_lp', 0.56),
         23: ('sqm/end', None, 0.65), 24: ('sqm/roll', None, 0.54),
         28: ('sqm/gameover', None, 0.55), 29: ('sqm/cont', None, 0.49),
         17: ('sqm/svival_in', 'sqm/svival_lp', 0.59),
         18: ('sqm/ren_in', 'sqm/ren_lp', 0.59),
         19: ('sqm/song_in', 'sqm/song_lp', 0.50),
         20: ('sqm/shou_in', 'sqm/shou_lp', 0.54),
         26: ('sqm/shouri', None, 0.50),
         27: ('sqm/rannyuu', None, 0.67),      # somebody joins
         36: ('sqm/me01', None, 0.70)}         # a Dragon Ball
# Two special matches have another tune in Europe and the USA (0x49A170 of the
# European release); Japan kept those of the beta.
WESTERN_MUSIC = {name: ('sqm/ren_lp', 'sqm/ren_lp', 0.50) for name in (18, 20)}
# The banks of the wish scene (0x402820).
WISH_BANKS = {7: 'snd/srnse', 8: 'snd/srnvoi', 15: 'snd/srngal'}
SIDE = 0.5                          # a centred sound on each side (0x1BA990)
EFFECT_PLACES = 4                   # the fifth effect ends the first
CHUNK = 0x1000                      # ADPCM bytes of music decoded at a time


class c_music:
    """A stream that is decoded while it plays and then repeats its loop."""

    def __init__(self, start, loop, volume):
        self.m_parts = [ams_channels(data) for data in (start, loop) if data]
        self.m_volume = volume
        self.m_part, self.m_at = 0, 0
        self.m_history = [(0, 0), (0, 0)]
        self.m_loop = []                # the decoded loop, for the next round
        self.m_round = 0                # how often the loop has begun
        self.m_ready = np.zeros((0, 2), np.float32)

    def _decode(self):
        """The next stretch of both channels."""
        if self.m_round > 1:
            self.m_at %= len(self.m_loop)
            self.m_at += 1
            return self.m_loop[self.m_at - 1]
        _rate, *sides = self.m_parts[self.m_part]
        if self.m_at >= len(sides[0]) and len(self.m_parts) == 1:
            return np.zeros((RATE, 2), np.float32)      # it plays only once
        if self.m_at >= len(sides[0]):
            self.m_part, self.m_at = 1, 0
            self.m_round += 1
            self.m_history = [(0, 0), (0, 0)]
            return self._decode()
        decoded = []
        for index, side in enumerate(sides):
            samples, self.m_history[index] = decode_adpcm(
                side[self.m_at:self.m_at + CHUNK], self.m_history[index])
            decoded.append(np.frombuffer(samples, np.int16))
        self.m_at += CHUNK
        chunk = np.stack(decoded, 1).astype(np.float32)
        if self.m_part:
            self.m_loop.append(chunk)
        return chunk

    def read(self, frames):
        while len(self.m_ready) < frames:
            self.m_ready = np.concatenate((self.m_ready, self._decode()))
        out, self.m_ready = self.m_ready[:frames], self.m_ready[frames:]
        return out


class c_menu_mixer:
    """Samples of an archive, and what sounds at the moment."""

    def __init__(self):
        self.load({})

    def load(self, virtual_files):
        """Use the sounds of an archive; everything stops."""
        self.m_files = {
            name.replace('\\', '/').lower().lstrip('/'): data
            for name, data in virtual_files.items()
            if name.lower().endswith(('.ase', '.ams'))}
        self.m_packed, self.m_samples = {}, {}
        self.m_effects, self.m_voice, self.m_hums = [], None, {}
        self.m_channels = {}            # of a match: [wave, at, sides, kind]
        self.m_music = self.m_music_name = None
        self.m_narrator = 0
        self.m_volumes = {'bgm': 1.0, 'se': 1.0, 'voice': 1.0}

    def ready(self):
        return bool(self.m_files)

    def settings(self, values):
        """Take the volumes and the narrator from the options menu."""
        self.m_volumes = {name: values[name + '_volume'] / 10.0
                          for name in ('bgm', 'se', 'voice')}
        self.m_narrator = values['narration']

    def sample(self, bank, number, voices=None):
        """One sample at 48 kHz, or None when the archive has none."""
        banks = voices if isinstance(voices, dict) else (
            {8: voices} if voices else {})
        name = banks.get(bank, BANKS.get(bank, ''))
        if name in SPOKEN:
            name += NARRATORS[self.m_narrator]
        return self.wave(name, number)

    def wave(self, name, number):
        """One sample of a file."""
        if name not in self.m_packed:
            data = self.m_files.get(name + '.ase')
            self.m_packed[name] = {} if data is None else {
                index: (rate, payload)
                for index, rate, payload in ase_samples(data)}
        if number not in self.m_packed[name]:
            return None
        if (name, number) not in self.m_samples:
            rate, payload = self.m_packed[name][number]
            wave = np.frombuffer(decode_adpcm(payload)[0], np.int16)
            count = len(wave) * RATE // rate
            self.m_samples[name, number] = np.interp(
                np.arange(count) * (rate / RATE), np.arange(len(wave)),
                wave).astype(np.float32)
        return self.m_samples[name, number]

    def play(self, sounds, voices=None):
        """Start the sounds of one frame; a voice ends the one before it."""
        for bank, number in sounds:
            wave = self.sample(bank, number, voices)
            if wave is None:
                continue
            if bank in VOICE_BANKS:
                self.m_voice = [wave, 0]
            else:
                self.m_effects = self.m_effects[1 - EFFECT_PLACES:] + [
                    [wave, 0]]

    def play_at(self, channel, places, name, number, volume, side, voice):
        """0x1E5D10: into the next of the places of a channel.

        `side` is -1 on the left and 1 on the right (0x1BA990).
        """
        wave = self.wave(name, number)
        if wave is None:
            return
        playing = self.m_channels.setdefault(channel, [])
        if len(playing) >= places:
            playing.pop(0)
        playing.append([wave, 0, np.array(
            (1 - side, 1 + side), np.float32) * (SIDE * volume),
            'voice' if voice else 'se'])

    def silence(self):
        """Everything but the music."""
        self.m_effects, self.m_voice, self.m_hums = [], None, {}
        self.m_channels = {}

    def hum(self, changes, voices=None):
        """Start, fade and end the sounds that repeat by themselves.

        `changes` are (channel, bank, number, volume), (channel, seconds) and
        (None, 0.0), which silences everything but the music.
        """
        for channel, *change in changes:
            if channel is None:
                self.m_effects, self.m_voice, self.m_hums = [], None, {}
            elif len(change) == 3:
                bank, number, volume = change
                wave = self.sample(bank, number, voices)
                if wave is not None:
                    self.m_hums[channel] = dict(
                        wave=wave, at=0, volume=volume, step=0.0, level=1.0)
            elif change[0] <= 0:
                self.m_hums.pop(channel, None)
            elif channel in self.m_hums:
                self.m_hums[channel]['step'] = 1 / (change[0] * RATE)

    def _mix_hums(self, out):
        for channel, hum in list(self.m_hums.items()):
            frames, wave = len(out), hum['wave']
            part = np.take(wave, np.arange(hum['at'], hum['at'] + frames),
                           mode='wrap')
            levels = np.maximum(
                hum['level'] - hum['step'] * np.arange(frames), 0.0)
            out += (part * levels)[:, None] * (
                SIDE * hum['volume'] * self.m_volumes['se'])
            hum['at'] = (hum['at'] + frames) % len(wave)
            hum['level'] -= hum['step'] * frames
            if hum['level'] <= 0:
                del self.m_hums[channel]

    def say(self, name, line=0):
        """A line of a file, in the middle, as loud as it gets."""
        wave = self.wave(name, line)
        if wave is not None:
            self.m_voice = [wave, 0]

    def hush(self):
        """Stop the voice (0x2FCB30)."""
        self.m_voice = None

    def speaking(self):
        return self.m_voice is not None

    def music(self, name):
        """Let this music play; None for silence."""
        if name == self.m_music_name:
            return
        self.m_music, self.m_music_name = None, name
        if name:
            *files, volume = (MUSIC | (WESTERN_MUSIC if builds.current() in (
                builds.EUROPE, builds.USA) else {}))[name]
            data = [self.m_files.get(file + '.ams') if file else b''
                    for file in files]
            if None not in data:
                self.m_music = c_music(*data, volume)

    def stop(self):
        self.silence()
        self.music(None)

    def mix(self, frames):
        """The next frames as interleaved 16-bit stereo."""
        out = np.zeros((frames, 2), np.float32)
        if self.m_music is not None:
            out += self.m_music.read(frames) * (
                self.m_music.m_volume * self.m_volumes['bgm'])
        self._mix_hums(out)
        for kind, playing in (('se', self.m_effects),
                              ('voice', [self.m_voice] if self.m_voice
                               else [])):
            for entry in playing:
                wave, at = entry
                part = wave[at:at + frames]
                out[:len(part)] += part[:, None] * (
                    SIDE * self.m_volumes[kind])
                entry[1] = at + frames
        for channel, playing in self.m_channels.items():
            for entry in playing:
                wave, at, sides, kind = entry
                part = wave[at:at + frames]
                out[:len(part)] += part[:, None] * (
                    sides * self.m_volumes[kind])
                entry[1] = at + frames
            self.m_channels[channel] = [entry for entry in playing
                                        if entry[1] < len(entry[0])]
        self.m_effects = [entry for entry in self.m_effects
                          if entry[1] < len(entry[0])]
        if self.m_voice and self.m_voice[1] >= len(self.m_voice[0]):
            self.m_voice = None
        return np.clip(out, -32768, 32767).astype('<i2').tobytes()


def mixer_source(mixer):
    """The mixer as the endless file that Qt reads from."""
    from PySide6 import QtCore as C

    class c_source(C.QIODevice):
        def readData(self, size):
            return mixer.mix(min(size, 4 * 4096) // 4)

        def writeData(self, _data):
            return -1

        def bytesAvailable(self):
            return 4 * 4096

        def isSequential(self):
            return True
    return c_source()


class c_menu_sound:
    """Sends the mixer to the speakers while the menu can be seen.

    Without speakers, or with the sound off, nothing is mixed, and nobody
    waits for a voice to end.
    """

    def __init__(self):
        self.m_mixer = c_menu_mixer()
        self.m_enabled = self.m_with_music = True
        self.m_wanted = None            # the music of the screen shown
        self.m_sink = self.m_source = None
        self.m_mute = False             # no speakers were found

    def load(self, virtual_files):
        self.stop()
        self.m_mixer.load(virtual_files)

    def start(self):
        """Open the speakers; false when there are none."""
        if self.m_sink is not None:
            return True
        if self.m_mute or not self.m_enabled or not self.m_mixer.ready():
            return False
        self.m_mute = True
        try:
            from PySide6 import QtCore as C, QtMultimedia as M
        except ImportError:
            return False
        device = M.QMediaDevices.defaultAudioOutput()
        style = M.QAudioFormat()
        style.setSampleRate(RATE)
        style.setChannelCount(2)
        style.setSampleFormat(M.QAudioFormat.SampleFormat.Int16)
        if device.isNull() or not device.isFormatSupported(style):
            return False
        self.m_mute = False
        self.m_source = mixer_source(self.m_mixer)
        self.m_source.open(C.QIODevice.OpenModeFlag.ReadOnly)
        self.m_sink = M.QAudioSink(device, style)
        self.m_sink.setBufferSize(4 * RATE // 15)
        self.m_sink.start(self.m_source)
        self._follow()
        return True

    def stop(self):
        if self.m_sink is not None:
            self.m_sink.stop()
            self.m_source.close()
            self.m_sink = self.m_source = None
        self.m_mute = False             # look again the next time
        self.m_mixer.stop()

    def enable(self, value):
        self.m_enabled = value
        if not value:
            self.stop()

    def enable_music(self, value):
        self.m_with_music = value
        self._follow()

    def music(self, name):
        self.m_wanted = name
        self._follow()

    def _follow(self):
        if self.m_sink is not None:
            self.m_mixer.music(self.m_wanted if self.m_with_music else None)

    def play(self, sounds, voices=None):
        if sounds and self.m_sink is not None:
            self.m_mixer.play(sounds, voices)

    def hum(self, changes, voices=None):
        if self.m_sink is not None:
            self.m_mixer.hum(changes, voices)

    def play_at(self, *what):
        if self.m_sink is not None:
            self.m_mixer.play_at(*what)

    def silence(self):
        self.m_mixer.silence()

    def say(self, name, line=0):
        if self.m_sink is not None:
            self.m_mixer.say(name, line)

    def hush(self):
        self.m_mixer.hush()

    def speaking(self):
        return self.m_mixer.speaking()

    def settings(self, values):
        self.m_mixer.settings(values)
