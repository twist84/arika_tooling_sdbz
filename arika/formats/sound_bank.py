"""The sounds in a file of the game, as something that can be played."""
import io
import sys
import wave
from array import array

from arika.formats.audio import ams_channels, ase_samples
from arika.backend import decode_adpcm

SAMPLES = 28                                # of a block of 16 bytes


class c_sound:
    def __init__(self, name, rate, channels):
        self.m_name, self.m_rate, self.m_channels = name, rate, channels
        self.m_frames = len(channels[0]) // 16 * SAMPLES

    @property
    def m_seconds(self):
        return self.m_frames / self.m_rate if self.m_rate else 0.0

    def wave(self):
        """It is only decoded when somebody wants to hear it."""
        channels = [array('h', decode_adpcm(channel)['pcm'])
                    for channel in self.m_channels]
        samples = array('h', bytes(2 * len(channels) * len(channels[0])))
        for index, channel in enumerate(channels):
            samples[index::len(channels)] = channel
        if sys.byteorder != 'little':
            samples.byteswap()
        out = io.BytesIO()
        with wave.open(out, 'wb') as target:
            target.setparams((
                len(channels), 2, self.m_rate, 0, 'NONE', 'not compressed'))
            target.writeframes(samples.tobytes())
        return out.getvalue()


def sounds(data, name):
    """A bank (.ase) has many, a piece of music (.ams) is one."""
    if name.lower().endswith('.ams'):
        rate, left, right = ams_channels(data)
        return [c_sound('Music', rate, (left, right))]
    return [c_sound('Sound %d' % index, rate, (payload,))
            for index, rate, payload in ase_samples(data)]
