"""Records of shots of special moves, from the EU-beta ELF, by their place.

The numbers are explained in `arika_shots.py`; `test_arika_specials.py`
compares them.
"""
import math

from arika_shots import c_shot_kind

R = math.radians
RECORDS = {
    0x4ADAC0: c_shot_kind(
        0x9C0, 1.5, 2.0, 2.0, 4.0, R(45), 1.0, R(0.25),
        R(45), 0.0, 1, 4.0, 140.0, 0x4ADAC0),
    0x4ADB08: c_shot_kind(
        0x9C0, 2.0, 2.0, 2.0, 4.0, R(45), 1.0, R(0.25),
        R(45), 0.0, 1, 4.0, 110.0, 0x4ADB08),
    0x4ADB50: c_shot_kind(
        0x9C0, 1.5, 4.0, 4.0, 4.0, R(45), 2.0, R(0.25),
        R(45), 0.0, 2, 4.0, 140.0, 0x4ADB50),
    0x4ADB98: c_shot_kind(
        0x9C0, 2.0, 4.0, 4.0, 4.0, R(45), 2.0, R(0.25),
        R(45), 0.0, 2, 4.0, 110.0, 0x4ADB98),
    0x4ADBE0: c_shot_kind(
        0x9C0, 2.5, 4.0, 4.0, 4.0, R(45), 2.0, R(0.25),
        R(45), 0.0, 2, 4.0, 140.0, 0x4ADBE0),
    0x4ADC28: c_shot_kind(
        0x9C0, 4.0, 4.0, 4.0, 4.0, R(45), 2.0, R(0.25),
        R(45), 0.0, 2, 4.0, 110.0, 0x4ADC28),
    0x4ADC70: c_shot_kind(
        0x1C0, 2.8, 4.0, 4.0, 4.0, R(45), 1.0, R(0.25),
        R(45), 0.0, 1, 4.0, 140.0, 0x4ADC70),
    0x4ADCB8: c_shot_kind(
        0x1C0, 3.2, 4.0, 4.0, 4.0, R(45), 1.0, R(0.25),
        R(45), 0.0, 1, 4.0, 110.0, 0x4ADCB8),
    0x4ADD00: c_shot_kind(
        0x1C0, 2.8, 8.0, 8.0, 4.0, R(45), 2.0, R(0.25),
        R(45), 0.0, 2, 4.0, 140.0, 0x4ADD00),
    0x4ADD48: c_shot_kind(
        0x1C0, 3.2, 8.0, 8.0, 4.0, R(45), 2.0, R(0.25),
        R(45), 0.0, 2, 4.0, 110.0, 0x4ADD48),
    0x4AD370: c_shot_kind(
        0x9C0, 3.0, 4.0, 4.0, 4.0, R(45), 1.0, R(0.25),
        R(45), R(0.5), 1, 4.0, 80.0, 0x4AD370),
    0x4AD3B8: c_shot_kind(
        0x9C0, 3.0, 6.0, 6.0, 4.0, R(45), 1.5, R(0.25),
        R(45), R(1), 1, 4.0, 80.0, 0x4AD3B8),
    0x4AE8D0: c_shot_kind(
        0x21C0, 3.2, 4.0, 4.0, 4.0, R(45), 1.0, R(0.25),
        R(45), 0.0, 1, 4.0, 60.0, 0x4AE8D0),
    0x4AE918: c_shot_kind(
        0x21C0, 3.2, 4.0, 4.0, 4.0, R(45), 1.0, R(0.25),
        R(45), 0.0, 1, 4.0, 60.0, 0x4AE918),
    0x4B04B0: c_shot_kind(
        0x21C0, 3.2, 4.0, 4.0, 4.0, R(45), 1.0, R(0.25),
        R(45), 0.0, 1, 4.0, 60.0, 0x4B04B0),
}
