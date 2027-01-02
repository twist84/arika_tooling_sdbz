"""Reads and runs the `.spt` scripts of the EU beta's scenes.

A file has one or more scripts of five-byte tokens: numbers, strings,
functions, variables and signs. What was compiled looks like C;
`c_program` of `arika_rules::scene_script` turns it back into statements, and
`c_machine` runs them. See `research/NATIVE_SCENES.md`.
"""
import struct

from arika.rules import SCRIPT_WORDS, c_machine, c_program  # noqa: F401

# The kinds of tokens, and the functions that belong to the language
# (0x2F9CF0 makes them in this order).
NUMBER, STRING, FUNCTION, VARIABLE, SIGN = (SCRIPT_WORDS[name] for name in (
    'NUMBER', 'STRING', 'FUNCTION', 'VARIABLE', 'SIGN'))
FLOAT, TEXT, ONCE, BEGIN, UPDATE, END, RETURN = (
    SCRIPT_WORDS[name] for name in (
        'FLOAT', 'TEXT', 'ONCE', 'BEGIN', 'UPDATE', 'END', 'RETURN'))
IF, ELSE, ELSE_IF, END_IF, TRUE, FALSE = (SCRIPT_WORDS[name] for name in (
    'IF', 'ELSE', 'ELSE_IF', 'END_IF', 'TRUE', 'FALSE'))


def scripts(data):
    """The scripts of a file, as bytes."""
    count, = struct.unpack_from('<I', data)
    if not 0 < count < 64:
        raise ValueError('not a scene script')
    sizes, at, out = struct.unpack_from('<%dI' % count, data, 4), (
        4 + 4 * count), []
    for size in sizes:
        out.append(data[at:at + size])
        at += size
    if at > len(data):
        raise ValueError('the scene script ends too early')
    return out
