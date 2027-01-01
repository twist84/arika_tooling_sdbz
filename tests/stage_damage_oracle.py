"""Execute actual EU-beta kind-6 stage code against the Python stage model.

Uses the existing test-only scalar R5900 interpreter. Nodes are laid out in
synthetic memory with the original classes' vtables, then the original damage,
update-pass, stage-reset and restore functions run beside the model with the
same inputs. The ELF and any STG files are supplied locally.

Not covered: break-handler objects (left null), camera clip and LOD nodes
(treated as active), and three engine helpers listed in ENGINE_STUBS.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random

import folders  # noqa: F401, finds the tools
from arika.stage.native_stage_controls import (
    ELF_BIAS, ELF_SHA256, INITIAL_MASK)
from arika.stage.native_stage_damage import (
    DAMAGE_FUNCTION, STAGE_RESET_FUNCTION)
from arika.stage.native_stage_state_runtime import (
    HIT_NODE_KIND, UPDATE_PASS_FUNCTION, c_native_stage_state_runtime,
)
from arika.stage.native_stage_state_switch import RESTORE_FUNCTION
from arika.formats.stages import parse_stg
from menu_strip_oracle import c_strip_oracle, signed

GP = 0x4FF370
CODE_START, CODE_END = 0x100000, 0x4FC900
HEAP = 0x800000
STACK = 0x1FF0000
RETURN = 0xF00000
MASK64 = 0xFFFFFFFFFFFFFFFF
CONSTRUCTOR = 0x240C20
SET_TARGETS, SET_HIT_POINTS, SET_HANDLER = 0x240290, 0x240320, 0x2403C0
JOIN_NODE_VTABLE, HIT_NODE_VTABLE, SCENE_NODE_VTABLE = 0x4E3ED0, 0x4E39F0, 0x4E3F00
# 0x23FB80 is called on another stage object after a switch; 0x1BE6E0 and
# 0x1C3C30 are a later, separate step of the scene update.
ENGINE_STUBS = (0x23FB80, 0x1BE6E0, 0x1C3C30)


class c_stage_damage_oracle(c_strip_oracle):
    def __init__(self, elf):
        if type(elf) is not bytes or hashlib.sha256(elf).hexdigest() != ELF_SHA256:
            raise ValueError('exact EU-beta ELF SHA-256 required')
        self.m_ram = bytearray(0x2000000)
        self.m_ram[CODE_START:CODE_END] = elf[
            CODE_START - ELF_BIAS:CODE_END - ELF_BIAS]
        super().__init__(
            {'draw_address': 0, 'draw_words': [],
             'clock_address': 0, 'clock_words': []},
            [0, 0, 1, 1], 0, 0, 1, 1, 0, [0, 0])
        self.m_heap = HEAP
        self.m_steps = 0

    def write(self, address, data):
        self.m_ram[address:address + len(data)] = data

    def read(self, address, size):
        return bytes(self.m_ram[address:address + size])

    def word(self, address):
        return self.read_int(address, 4)

    def allocate(self, size):
        address = self.m_heap
        self.m_heap += (size + 15) & ~15
        return address

    def scalar(self, word):
        """Add the integer operations the strip helpers never needed."""
        r = self.m_registers
        op, fn = word >> 26, word & 63
        rs, rt, rd = word >> 21 & 31, word >> 16 & 31, word >> 11 & 31
        if op == 0 and word and fn in (0x24, 0x25, 0x26, 0x27, 0x2B, 0x3E):
            a, b = r[rs], r[rt]
            r[rd] = {
                0x24: a & b, 0x25: a | b, 0x26: a ^ b, 0x27: ~(a | b),
                0x2B: int((a & MASK64) < (b & MASK64)),
                0x3E: (b & MASK64) >> (32 + (word >> 6 & 31)),
            }[fn]
        elif op == 0x19:
            r[rt] = signed(r[rs] + signed(word & 0xFFFF, 16))
        elif op == 0x0E:
            r[rt] = r[rs] ^ (word & 0xFFFF)
        elif op in (0x1E, 0x1F):  # lq/sq ignore the low four address bits
            address = (r[rs] + signed(word & 0xFFFF, 16)) & 0xFFFFFFF0
            if op == 0x1E:
                r[rt] = signed(self.read_int(address, 16), 128)
            else:
                self.write_int(address, r[rt], 16)
        else:
            super().scalar(word)
        r[0] = 0

    def call(self, function, *arguments):
        r = self.m_registers = [0] * 32
        r[28], r[29], r[31] = GP, STACK, RETURN
        r[4:4 + len(arguments)] = arguments
        pc = function
        for _ in range(4000000):
            if pc == RETURN:
                return r[2]
            if pc in ENGINE_STUBS:
                r[2] = 0
                pc = r[31] & 0xFFFFFFFF
                continue
            self.m_steps += 1
            word = self.word(pc)
            op, fn = word >> 26, word & 63
            a, b = r[word >> 21 & 31], r[word >> 16 & 31]
            condition = {4: a == b, 5: a != b, 6: a <= 0, 7: a > 0}.get(op)
            if condition is not None:
                target = pc + 4 + signed(word & 0xFFFF, 16) * 4
                self.scalar(self.word(pc + 4))
                pc = target if condition else pc + 8
            elif op in (2, 3) or op == 0 and fn in (8, 9):
                target = ((word & 0x3FFFFFF) << 2 if op else a) & 0xFFFFFFFF
                if op == 3:
                    r[31] = pc + 8
                elif op == 0 and fn == 9:
                    r[word >> 11 & 31] = pc + 8
                self.scalar(self.word(pc + 4))
                pc = target
            else:
                self.scalar(word)
                pc += 4
        raise AssertionError('stage oracle instruction bound exceeded')


class c_native_stage:
    """Original objects for the live roots of one parsed stage."""

    def __init__(self, elf, scene):
        self.m_ee = c_stage_damage_oracle(elf)
        self.m_nodes = scene['nodes']
        self.m_address = {}
        self.m_vector = self.m_ee.allocate(0x20)
        self.m_ee.write_int(GP - 0xE70, self.m_ee.allocate(0x80), 4)
        roots = [self._node(scene['effect_root']), self._node(scene['stage_root'])]
        base = self._object(JOIN_NODE_VTABLE, 0)
        self._link(base, roots)
        self.m_root = self._object(SCENE_NODE_VTABLE, 1)
        self._link(self.m_root, [base])

    def _object(self, vtable, type_word):
        address = self.m_ee.allocate(0x1C0)
        self.m_ee.write_int(address, vtable, 4)
        self.m_ee.write_int(address + 0x24, type_word, 4)
        self.m_ee.write_int(address + 0x28, 7, 4)
        return address

    def _link(self, parent, children):
        if children:
            self.m_ee.write_int(parent + 0x10, children[0], 4)
        for previous, following in zip(children, children[1:]):
            self.m_ee.write_int(previous + 8, following, 4)

    def _node(self, index):
        ee, node = self.m_ee, self.m_nodes[index]
        control = node.get('state_control')
        if control is not None:
            address = ee.allocate(0x80)
            ee.call(CONSTRUCTOR, address)
        elif node['kind'] == HIT_NODE_KIND:
            address = self._object(HIT_NODE_VTABLE, 0x22)
            block = ee.allocate(0xD0)
            ee.write_int(address + 0x1B8, block, 4)
            ee.write_int(block + 0xC8, 0x10001, 4)
        else:
            address = self._object(JOIN_NODE_VTABLE, 0)
        self.m_address[index] = address
        self._link(address, [self._node(child) for child in node['children']])
        if control is not None:
            ee.call(SET_TARGETS, address, *(
                self.m_address.get(control[role + '_node'], 0)
                for role in ('primary', 'secondary')))
            ee.call(SET_HIT_POINTS, address, control['parameter_index'])
            ee.call(SET_HANDLER, address, control['handler_index'])
        return address

    def state(self, model):
        ee, address = self.m_ee, self.m_address
        return {
            'controllers': {
                key: tuple(signed(ee.word(address[key] + offset), 32)
                           for offset in (0x54, 0x60, 0x5C))
                for key in model['controllers']},
            'target_flags': {
                key: ee.word(address[key] + 0x28) & INITIAL_MASK
                for key in model['target_flags']},
            'hit_disabled_nodes': sorted(
                key for key, value in address.items()
                if self.m_nodes[key]['kind'] == HIT_NODE_KIND and
                ee.word(ee.word(value + 0x1B8) + 0xC8) & 0x10),
        }


def _model_state(model):
    return {
        'controllers': {
            key: (value['phase'], value['hit_points'], value['max_hit_points'])
            for key, value in model['controllers'].items()},
        'target_flags': {
            key: value & INITIAL_MASK
            for key, value in model['target_flags'].items()},
        'hit_disabled_nodes': model['hit_disabled_nodes'],
    }


def compare_stage(elf, scene, steps=200, seed=0):
    """Run a random operation sequence on both sides; raise on any difference."""
    native = c_native_stage(elf, scene)
    runtime = c_native_stage_state_runtime(scene)
    chooser = random.Random(seed)
    keys = sorted(runtime.m_controllers)
    counts = {}

    def check(name):
        model = runtime.snapshot()
        expected, actual = native.state(model), _model_state(model)
        if expected != actual:
            raise AssertionError('ELF divergence after %s: %r' % (name, {
                'native': expected, 'model': actual}))
        counts[name] = counts.get(name, 0) + 1

    check('load')
    for _ in range(steps):
        operation = chooser.choices(
            ('damage', 'update_pass', 'stage_reset', 'restore'),
            (60, 33, 4, 3))[0]
        if operation == 'update_pass':
            runtime.advance()
            native.m_ee.call(UPDATE_PASS_FUNCTION, native.m_root)
        elif operation == 'stage_reset':
            runtime.stage_reset()
            native.m_ee.call(STAGE_RESET_FUNCTION, native.m_root)
        elif not keys:
            continue
        elif operation == 'restore':
            key = chooser.choice(keys)
            runtime.restore(key)
            native.m_ee.call(RESTORE_FUNCTION, native.m_address[key])
        else:
            key = chooser.choice(keys)
            amount = chooser.choice((0, 1, 5, 12, 20, 50, 100, 165000))
            result = runtime.apply_damage(key, amount)
            returned = native.m_ee.call(
                DAMAGE_FUNCTION, native.m_address[key], amount,
                native.m_vector, native.m_vector + 0x10)
            if returned != int(result['outcome'] != 'survived'):
                raise AssertionError('ELF return value divergence: %r' % result)
        check(operation)
    return {'controls': len(keys), 'states_compared': counts,
            'instructions_executed': native.m_ee.m_steps}


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', type=Path)
    parser.add_argument('stages', type=Path, nargs='+', help='extracted .stg files')
    parser.add_argument('--steps', type=int, default=200)
    args = parser.parse_args()
    elf = args.elf.read_bytes()
    for path in args.stages:
        result = compare_stage(elf, parse_stg(path.read_bytes()), args.steps)
        print(json.dumps(dict(stage=path.name, **result)), flush=True)


if __name__ == '__main__':
    main()
