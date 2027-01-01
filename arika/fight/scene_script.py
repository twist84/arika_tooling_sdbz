"""Reads and runs the `.spt` scripts of the EU beta's scenes.

A file has one or more scripts of five-byte tokens: numbers, strings,
functions, variables and signs. What was compiled looks like C, and
`c_program` turns it back into statements. See `research/NATIVE_SCENES.md`.
"""
import struct

NUMBER, STRING, FUNCTION, VARIABLE, SIGN = range(5)
# Functions that belong to the language (0x2F9CF0 makes them in this order).
FLOAT, TEXT, ONCE, BEGIN, UPDATE, END, RETURN = 0, 2, 6, 7, 8, 9, 10
IF, ELSE, ELSE_IF, END_IF, TRUE, FALSE = 12, 13, 14, 15, 18, 19
SECTIONS = {ONCE: 'once', BEGIN: 'begin', UPDATE: 'update', END: 'end'}
COMPARES = {
    '==': lambda a, b: a == b, '!=': lambda a, b: a != b,
    '<=': lambda a, b: a <= b, '>=': lambda a, b: a >= b,
    '<': lambda a, b: a < b, '>': lambda a, b: a > b}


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


def tokens(script):
    """(kind, value) of everything after the header of 28 bytes."""
    at, out = 28, []
    while at < len(script):
        kind, (value,) = script[at], struct.unpack_from('<I', script, at + 1)
        at += 5
        if kind == NUMBER:
            value, = struct.unpack_from('<f', script, at - 4)
        elif kind == STRING:
            at, value = at + value + 1, script[at:at + value].decode('latin1')
        elif kind == FUNCTION:              # where to go on follows it
            at, value = at + (value >> 16), value & 0xFFFF
        elif kind == SIGN:
            value = struct.pack('<I', value).rstrip(b'\0').decode('latin1')
            value = value[::-1] if value[:1] == '=' and value != '==' else (
                value)
        elif kind != VARIABLE:
            raise ValueError('unknown token %d in a scene script' % kind)
        out.append((kind, value))
    return out


class c_program:
    """The statements of each section.

    ('set', variable, value), ('call', function, values), ('if', ((condition,
    statements), ...)) and ('return',); values are ('number', n), ('string',
    s), ('variable', v), ('call', f, values) or (sign, left, right).
    """

    def __init__(self, script):
        self.m_tokens, self.m_at = tokens(script), 0
        self.m_sections = {name: [] for name in SECTIONS.values()}
        self.m_variables = []
        while self._peek() in ((FUNCTION, FLOAT), (FUNCTION, TEXT)):
            self.m_at += 1
            self.m_variables.append(self._take(VARIABLE))
        while self.m_at < len(self.m_tokens):
            name = SECTIONS.get(self._take(FUNCTION))
            if name is None:
                raise ValueError('a scene script begins no section')
            self._sign(':')
            self.m_sections[name] = self._statements()

    def _peek(self, ahead=0):
        at = self.m_at + ahead
        return self.m_tokens[at] if at < len(self.m_tokens) else (None, None)

    def _take(self, kind):
        found, value = self._peek()
        if found != kind:
            raise ValueError('unexpected %r at token %d' % (value, self.m_at))
        self.m_at += 1
        return value

    def _sign(self, wanted):
        if self._take(SIGN) != wanted:
            raise ValueError('expected %s before token %d' % (
                wanted, self.m_at))

    def _is(self, *signs):
        kind, value = self._peek()
        return kind == SIGN and value in signs

    def _statements(self):
        """Up to a brace or the next section."""
        out = []
        while True:
            kind, value = self._peek()
            if kind is None or self._is('}') or (
                    kind == FUNCTION and value in SECTIONS):
                return out
            if kind == VARIABLE:
                self.m_at += 1
                self._sign('=')
                out.append(('set', value, self._sum()))
            elif value == RETURN:
                self.m_at += 1
                out.append(('return',))
            elif value == IF:
                out.append(self._choice())
            else:
                out.append(self._call())

    def _choice(self):
        branches = []
        while True:
            how = self._take(FUNCTION)
            if how == END_IF:
                return 'if', tuple(branches)
            condition = None
            if how != ELSE:
                self._sign('(')
                condition = self._condition()
                self._sign(')')
            self._sign('{')
            branches.append((condition, self._statements()))
            self._sign('}')

    def _call(self):
        function, values = self._take(FUNCTION), []
        self._sign('(')
        while not self._is(')'):
            values.append(self._sum())
            if self._is(','):
                self.m_at += 1
        self._sign(')')
        return 'call', function, tuple(values)

    def _condition(self):
        out = self._compared()
        while self._is('&', '|'):
            sign = self._take(SIGN)
            out = sign, out, self._compared()
        return out

    def _compared(self):
        out = self._sum()
        if self._is(*COMPARES):
            sign = self._take(SIGN)
            out = sign, out, self._sum()
        return out

    def _sum(self):
        out = self._product()
        while self._is('+', '-'):
            sign = self._take(SIGN)
            out = sign, out, self._product()
        return out

    def _product(self):
        out = self._value()
        while self._is('*', '/'):
            sign = self._take(SIGN)
            out = sign, out, self._value()
        return out

    def _value(self):
        kind, value = self._peek()
        if self._is('-'):
            self.m_at += 1
            return '*', ('number', -1.0), self._value()
        if self._is('('):
            self.m_at += 1
            out = self._sum()
            self._sign(')')
            return out
        if kind == FUNCTION and value in (TRUE, FALSE):
            self.m_at += 1
            return 'number', float(value == TRUE)
        if kind == FUNCTION:
            return self._call()
        if kind not in (NUMBER, STRING, VARIABLE):
            raise ValueError('no value at token %d' % self.m_at)
        self.m_at += 1
        return {NUMBER: 'number', STRING: 'string',
                VARIABLE: 'variable'}[kind], value


class c_machine:
    """Runs a program; `call(function, values)` does what is outside of it."""

    def __init__(self, program, call):
        self.m_program, self.m_call = program, call
        self.m_values = dict.fromkeys(program.m_variables, 0.0)
        self.m_phase = 0                # begins, goes on, is over

    def step(self):
        """One frame; true once it is over (0x2DF2D0).

        The update goes on as long as it returns; reaching its end ends it.
        """
        sections = self.m_program.m_sections
        if self.m_phase == 0:
            self._run(sections['once'])
            self._run(sections['begin'])
            self.m_phase = 1
        if self.m_phase == 1 and not self._run(sections['update']):
            self._run(sections['end'])
            self.m_phase = 2
        return self.m_phase == 2

    def stop(self):
        """End it at once, with what it does then."""
        if self.m_phase == 1:
            self._run(self.m_program.m_sections['end'])
        self.m_phase = 2

    def _run(self, statements):
        """True when it returned."""
        for what, *rest in statements:
            if what == 'return':
                return True
            if what == 'set':
                self.m_values[rest[0]] = self._value(rest[1])
            elif what == 'call':
                self._value((what, *rest))
            else:
                body = next((body for condition, body in rest[0] if (
                    condition is None or self._value(condition))), ())
                if self._run(body):
                    return True
        return False

    def _value(self, value):
        kind = value[0]
        if kind in ('number', 'string'):
            return value[1]
        if kind == 'variable':
            return self.m_values[value[1]]
        if kind == 'call':
            return self.m_call(value[1], [
                self._value(one) for one in value[2]])
        a, b = (self._value(one) for one in value[1:])
        if kind in COMPARES:
            return COMPARES[kind](a, b)
        return {'&': lambda: bool(a) and bool(b),
                '|': lambda: bool(a) or bool(b), '+': lambda: a + b,
                '-': lambda: a - b, '*': lambda: a * b,
                '/': lambda: a / b if b else a}[kind]()
