"""The camera and movement paths of the wish scene, `stg/s11/shen.pas`.

The file holds 59 records of 32 bytes from 0x10: a count, a list and a length in
frames, then four offsets. 0x3A1A70 gives a record to the camera as eye, target,
roll and field of view; 0x3A1A80 gives the first three to an object as position,
rotation in degrees and scale. Every path is a list of keys: a frame number and
its values, ended by frame -100. Between two keys the values move in a straight
line (0x29AE60); before the first and after the last they stay. The camera's
eye and target have a key for nearly every frame, and bend through the gaps
(0x1C1030).
"""
import bisect
import struct

FIRST, SIZE, END = 0x10, 32, -100
CAMERAS = 14            # the first records are camera paths


class c_path:
    """The keys of one path."""

    def __init__(self, data, offset, width):
        self.m_times, self.m_values = [], []
        while True:
            frame, = struct.unpack_from('<i', data, offset)
            if frame == END:
                break
            self.m_times.append(frame)
            self.m_values.append(
                struct.unpack_from('<%df' % width, data, offset + 4))
            offset += 4 + 4 * width
        if not self.m_times or self.m_times != sorted(self.m_times):
            raise ValueError('a path needs keys in the order of time')

    @classmethod
    def of(cls, keys):
        """From rows of a frame and its values."""
        path = cls.__new__(cls)
        path.m_times = [key[0] for key in keys]
        path.m_values = [tuple(key[1:]) for key in keys]
        return path

    def at(self, frame):
        times, values = self.m_times, self.m_values
        if frame <= times[0]:
            return values[0]
        if frame >= times[-1]:
            return values[-1]
        index = bisect.bisect_right(times, frame)
        before, after = times[index - 1], times[index]
        part = (frame - before) / (after - before)
        return tuple(a + part * (b - a) for a, b in zip(
            values[index - 1], values[index]))

    def bend(self, frame):
        """The same along a natural cubic through four keys."""
        times = self.m_times
        if (len(times) < 4 or frame in times or
                not times[0] < frame < times[-1]):
            return self.at(frame)
        first = 0
        while times[first + 2] < frame and first + 4 < len(times):
            first += 1
        window = times[first:first + 4]
        steps = [b - a for a, b in zip(window, window[1:])]
        place = max(index for index in range(3) if window[index] <= frame)
        result = []
        for y in zip(*self.m_values[first:first + 4]):
            rises = [(b - a) / step for a, b, step in zip(y, y[1:], steps)]
            # Half the bend at the two inner keys; none at the outer ones.
            one, two = 2 * (steps[0] + steps[1]), 2 * (steps[1] + steps[2])
            right = [3 * (rises[1] - rises[0]), 3 * (rises[2] - rises[1])]
            whole = one * two - steps[1] ** 2
            bends = (0.0, (right[0] * two - steps[1] * right[1]) / whole,
                     (one * right[1] - steps[1] * right[0]) / whole, 0.0)
            step, low, high = steps[place], bends[place], bends[place + 1]
            x = frame - window[place]
            result.append(
                y[place] + x * (rises[place] - step * (2 * low + high) / 3 +
                                x * (low + x * (high - low) / (3 * step))))
        return tuple(result)


OPEN = 0.2                                  # seconds that a jaw move takes
WIDTHS = 0.7, 0.1, 0.3, 0.5, 1.0, 0.001     # 0x48E110, how wide by cue
WIDEST, LAST = 0.2356195, 0x1000


class c_jaw:
    """How a jaw moves to a line, from `stg/s11/shen.ani`.

    Track 1 is Shenron's, track 2 Oolong's. Each holds a list of cues for
    every line: a time, how wide, and a flag at the end. 0x29B840 opens the jaw
    at a cue and closes it again before the next one; without the time for that
    it stays open.
    """

    def __init__(self, data, track=1):
        count, start = struct.unpack_from('<2I', data, 0x10 + 8 * track)
        self.m_lines = []
        for line in range(count):
            offset, = struct.unpack_from('<I', data, start + 4 * line)
            cues = []
            while True:
                seconds, _zero, wide, flags = struct.unpack_from(
                    '<fBBH', data, offset)
                cues.append((seconds, 0.0 if flags & LAST else WIDTHS[wide]))
                offset += 8
                if flags & LAST:
                    break
            self.m_lines.append(cues)

    def at(self, line, seconds):
        """The angle in radians at a time of a line."""
        cues, angle = self.m_lines[line], 0.0
        for (start, wide), (end, _wide) in zip(cues, cues[1:]):
            if seconds < start:
                break
            goal, age = WIDEST * wide, min(seconds, end) - start
            hold = end - start - 2 * OPEN
            if age < OPEN:
                angle += (goal - angle) * age / OPEN
            elif hold < 0 or age < OPEN + hold:
                angle = goal
            else:
                angle = goal * max(0.0, 1 - (age - OPEN - hold) / OPEN)
        return angle if seconds < cues[-1][0] else 0.0


class c_paths:
    """All records of the file."""

    def __init__(self, data):
        count, = struct.unpack_from('<I', data, 0)
        self.m_records = []
        for index in range(count):
            _one, _list, _first, length, *offsets = struct.unpack_from(
                '<8I', data, FIRST + SIZE * index)
            widths = (3, 3, 1, 1) if index < CAMERAS else (3, 3, 3, 1)
            self.m_records.append((length, [
                c_path(data, offset, width) if offset else None
                for offset, width in zip(offsets, widths)]))

    def length(self, index):
        return self.m_records[index][0]

    def camera(self, index, frame):
        """(eye, target, roll, field of view), the angles in degrees."""
        length, (eye, target, roll, view) = self.m_records[index]
        frame = min(frame, length)
        return (eye.bend(frame), target.bend(frame),
                roll.at(frame)[0] if roll else 0.0,
                view.at(frame)[0] if view else 45.0)

    def object(self, index, frame):
        """[position, rotation, scale]; None for what the path leaves alone."""
        return [path.at(frame) if path else None
                for path in self.m_records[index][1][:3]]
