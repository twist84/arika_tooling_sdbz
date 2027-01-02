"""PS2 memory card icon reader (ICN format, little endian)."""
import struct
from dataclasses import dataclass


@dataclass
class Icon:
    shapes: int
    texture_type: int
    vertices: list
    normals: list
    uv: list
    colors: list
    length: int
    speed: float
    tracks: list
    texture: bytes


def parse_icon(data):
    offset = 0

    def take(fmt):
        nonlocal offset
        size = struct.calcsize(fmt)
        if offset + size > len(data):
            raise ValueError('Truncated PS2 icon')
        result = struct.unpack_from(fmt, data, offset)
        offset += size
        return result

    magic, shapes, kind, reserved, count = take('<5I')
    if magic != 0x10000 or not 1 <= shapes <= 256 or count % 3 or not count:
        raise ValueError('Invalid PS2 icon header')
    if count * (8 * shapes + 16) > len(data) - offset:
        raise ValueError('Truncated icon geometry')
    vertices, normals, uv, colors = [], [], [], []
    for _ in range(count):
        vertices.append([tuple(v / 4096 for v in take('<4h')[:3])
                         for _ in range(shapes)])
        normals.append(tuple(v / 4096 for v in take('<4h')[:3]))
        uv.append(tuple(v / 4096 for v in take('<2h')))
        colors.append(take('<4B'))
    tag, length, speed, play, frames = take('<IIfII')
    if tag != 1 or frames > (len(data) - offset) // 8:
        raise ValueError('Invalid icon animation')
    tracks = []
    for _ in range(frames):
        shape, keys = take('<2I')
        if shape >= shapes or keys > (len(data) - offset) // 8:
            raise ValueError('Invalid icon track')
        tracks.append((shape, [take('<2f') for _ in range(keys)]))
    return Icon(shapes, kind, vertices, normals, uv, colors,
                length, speed, tracks, data[offset:])


def pose(icon, time):
    weights = [0.] * icon.shapes
    for shape, keys in icon.tracks:
        if not keys:
            continue
        weight = keys[0][1]
        for (a, x), (b, y) in zip(keys, keys[1:]):
            if time < a:
                break
            if time <= b and b > a:
                weight = x + (y - x) * (time - a) / (b - a)
                break
            weight = y
        weights[shape] = weight
    if not any(weights):
        weights[0] = 1.
    return [tuple(sum(w * p[i] for w, p in zip(weights, vertex))
                  for i in range(3)) for vertex in icon.vertices]


def texture_rgba(icon):
    """Decode the uncompressed 128x128 PS2 RGB555 texture (type 7)."""
    if icon.texture_type != 7 or len(icon.texture) != 32768:
        raise ValueError('Unsupported icon texture format')
    rgba = bytearray()
    for (pixel,) in struct.iter_unpack('<H', icon.texture):
        rgba.extend(((pixel & 31) * 255 // 31,
                     ((pixel >> 5) & 31) * 255 // 31,
                     ((pixel >> 10) & 31) * 255 // 31, 255))
    return bytes(rgba)
