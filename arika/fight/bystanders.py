"""Those who live on a stage and watch the match.

They have models of their own, `stg/sgmk..`, next to those of the stages. Some
wait until a thing of the stage breaks. What some of them do is in
`arika_rules::bystanders`. See `research/NATIVE_BYSTANDERS.md`.
"""
import random

import numpy as np

from arika.rules import BYSTANDERS, c_bystander_rules


class c_looks:
    """What is drawn of one."""
    FILE, AREA = None, 0                # of the stage, when it has two
    SUFFIX, SIZE = '', 1.0               # another model with the same motions
    m_within = None                     # what carries it


class c_satan(c_bystander_rules, c_looks):
    """0x298CD0, 0x298F70: beside the ring of stage 7. He laughs, and cowers
    while a fighter is near him, and runs once the plane beside him breaks.
    """
    FILE = 'stg/sgmk31/sgmk31'
    PLACE, PLANE, HAVENS, LAUGHS, BOASTS, OTHER, CHOICES = (
        BYSTANDERS['satan'][key] for key in (
            'PLACE', 'PLANE', 'HAVENS', 'LAUGHS', 'BOASTS', 'OTHER',
            'CHOICES'))

    def __init__(self, chooser=random):
        self.rules('satan', chooser)


class c_chiaotzu(c_bystander_rules, c_looks):
    """0x2A30F0, 0x2A3390: flies around the palace of stage 4, and watches."""
    FILE = 'stg/sgmk33/sgmk33'
    WAY, CHEERS = BYSTANDERS['chiaotzu']['WAY'], BYSTANDERS['chiaotzu'][
        'CHEERS']

    def __init__(self, chooser=random):
        self.rules('chiaotzu', chooser)


class c_announcer(c_bystander_rules, c_looks):
    """0x266DA0, 0x267000: the announcer of the tournament, stage 6.

    He walks up and down a little, and steps aside from who comes near.
    """
    FILE = 'stg/sgmk20/sgmk20'
    FAR, AWAY, STROLLS = (BYSTANDERS['announcer'][key] for key in (
        'FAR', 'AWAY', 'STROLLS'))

    def __init__(self, chooser=random):
        self.rules('announcer', chooser)


class c_namekian(c_bystander_rules, c_looks):
    """0x297C80, 0x297F50: a Namekian of stage 5, who walks between four
    places, and is startled by who comes near.
    """
    FILE = 'stg/sgmk30/sgmk30'
    WAY, STANDS, LOOKS_ON, WALKS, STARTLED, CHOICES = (
        BYSTANDERS['namekian'][key] for key in (
            'WAY', 'STANDS', 'LOOKS_ON', 'WALKS', 'STARTLED', 'CHOICES'))

    def __init__(self, chooser=random):
        self.rules('namekian', chooser)


class c_popo(c_bystander_rules, c_looks):
    """0x27BC90, 0x27BED0: Mr. Popo flies around the lookout on a carpet."""
    FILE = 'stg/sgmk13/sgmk13'
    FAR, HIGH = BYSTANDERS['popo']['FAR'], BYSTANDERS['popo']['HIGH']

    def __init__(self, chooser=random):
        self.rules('popo', chooser)


class c_upa(c_bystander_rules, c_looks):
    """0x27A690, 0x27A990: Upa runs in a circle below the lookout of
    stage 3, and watches from there.
    """
    FILE, AREA, SIZE = 'stg/sgmk10/sgmk10', 1, 0.33
    MIDDLE, FAR = BYSTANDERS['upa']['MIDDLE'], BYSTANDERS['upa']['FAR']

    def __init__(self, chooser=random):
        self.rules('upa', chooser)


class c_bubbles(c_bystander_rules, c_looks):
    """0x2AB230, 0x2AB4D0: the monkey on the small planet of stage 12.

    He hops as soon as the fighters are in the air, and runs around the
    planet from who comes near.
    """
    FILE = 'stg/sgmk41/sgmk41'

    def __init__(self, chooser=random):
        self.rules('bubbles', chooser)

    def carry(self, ball):
        """`ball` is how far the planet is from where the file puts it."""
        self.carry_rows(np.asarray(ball, float).tolist())

    @property
    def m_within(self):
        return np.array(self.within())

    def place(self):
        """Where he is in the world."""
        return np.array(self.place_of())


class c_suppaman(c_bystander_rules, c_looks):
    """0x28FDB0, 0x290150: Suppaman, who comes out when the
    telephone box of stage 2 breaks, and flies away on his skateboard.
    """
    FILE = 'stg/sgmk27/sgmk27'
    PLACE, BOX = BYSTANDERS['suppaman']['PLACE'], BYSTANDERS['suppaman'][
        'BOX']

    def __init__(self, chooser=random, suffix=''):
        self.rules('suppaman', chooser)
        self.SUFFIX = suffix


class c_oolong(c_bystander_rules, c_looks):
    """0x2A5AE0, 0x2A5D40: Oolong drives the taxi of stage 2. When a car
    there breaks for the first time, he gets up and runs away.
    """
    FILE = 'stg/sgmk35/sgmk35'
    PLACE, DOES = BYSTANDERS['oolong']['PLACE'], BYSTANDERS['oolong']['DOES']

    def __init__(self, chooser=random, suffix=''):
        self.rules('oolong', chooser)
        self.SUFFIX = suffix


ON_STAGE = {2: (c_suppaman, c_oolong), 3: (c_popo, c_upa),
            4: (c_chiaotzu,), 5: (c_namekian,), 6: (c_announcer,),
            7: (c_satan,), 12: (c_bubbles,)}
EVENING, LIKE, SUFFIX = 9, 2, 'b'       # the same with other models


def bystanders(stage, chooser=random):
    if stage == EVENING:
        return [kind(chooser, SUFFIX) for kind in ON_STAGE[LIKE]]
    return [kind(chooser) for kind in ON_STAGE.get(stage, ())]
