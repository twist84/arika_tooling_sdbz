"""The camera of a match, which keeps both fighters in the picture.

How it goes around them is in Rust: see `arika_rules::camera` and
`research/NATIVE_FIGHT_MOVEMENT.md`.
"""
from arika.rules import c_camera


class c_fight_camera(c_camera):
    """`m_left` and `m_right` are the fighters as they are in the picture."""
