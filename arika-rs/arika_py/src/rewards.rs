//! What a match gives to a card: the rules are in `arika_rules::rewards`; here
//! cards, records and stakes of Python are read, and what changed is written
//! back to them.
use std::cell::Cell;

use arika_rules::rewards::{self, Card, Luck, Record, Reward, Stake};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

/// A chooser of Python, like `random`. What went wrong first is raised at the
/// end.
struct Chooser<'py> {
    it: Bound<'py, PyAny>,
    error: Cell<Option<PyErr>>,
}

impl<'py> Chooser<'py> {
    fn new(it: Bound<'py, PyAny>) -> Self {
        Chooser {
            it,
            error: Cell::new(None),
        }
    }

    fn done(&self, what: impl FnOnce() -> PyResult<i64>) -> i64 {
        let before = self.error.take();
        if before.is_some() {
            self.error.set(before);
            return 0;
        }
        what().unwrap_or_else(|error| {
            self.error.set(Some(error));
            0
        })
    }

    fn check(self) -> PyResult<()> {
        self.error.take().map_or(Ok(()), Err)
    }
}

impl Luck for Chooser<'_> {
    fn below(&mut self, count: i64) -> i64 {
        self.done(|| self.it.call_method1("randrange", (count,))?.extract())
    }

    fn pick(&mut self, values: &[i64]) -> i64 {
        self.done(|| {
            self.it
                .call_method1("choice", (values.to_vec(),))?
                .extract()
        })
    }
}

fn number(of: &Bound<'_, PyAny>, name: &str) -> PyResult<i64> {
    of.getattr(name)?.extract()
}

/// What a match needs to know of a card. Only one's own learns, and needs
/// its ranks.
fn card(of: &Bound<'_, PyAny>, learns: bool) -> PyResult<Card> {
    let py = of.py();
    let data = py.import("arika.screens.native_card_data")?;
    let level = number(of, "level")?;
    let young = level < data.getattr("YOUNG_LEVEL")?.extract::<i64>()?;
    let (places, needs) = if !learns {
        (0, [0; 7])
    } else if young {
        let places = py
            .import("arika.fight.rewards")?
            .call_method1("_places", (of,))?;
        let needs = data
            .getattr("YOUNG_POINTS")?
            .get_item(of.getattr("fighter")?)?;
        (places.extract()?, needs.extract()?)
    } else {
        (0, [data.getattr("RANK_POINTS")?.extract()?; 7])
    };
    Ok(Card {
        level,
        wins: number(of, "wins")?,
        losses: number(of, "losses")?,
        power: number(of, "power")?,
        points: number(of, "points")?,
        rank: number(of, "rank")?,
        extra: number(of, "extra")?,
        balls: number(of, "balls")?,
        young,
        places,
        needs,
    })
}

fn other(of: Option<&Bound<'_, PyAny>>) -> PyResult<Option<Card>> {
    of.map(|one| card(one, false)).transpose()
}

/// What may have changed.
fn write_card(to: &Bound<'_, PyAny>, card: &Card) -> PyResult<()> {
    for (name, value) in [
        ("wins", card.wins),
        ("losses", card.losses),
        ("power", card.power),
        ("points", card.points),
        ("rank", card.rank),
        ("balls", card.balls),
    ] {
        to.setattr(name, value)?;
    }
    Ok(())
}

fn record(of: &Bound<'_, PyAny>) -> PyResult<Record> {
    Ok(Record {
        row: number(of, "row")?,
        against: number(of, "against")?,
        perfect: number(of, "perfect")?,
        first: number(of, "first")?,
        narrow: number(of, "narrow")?,
        combo: number(of, "combo")?,
    })
}

fn write_record(to: &Bound<'_, PyAny>, record: &Record) -> PyResult<()> {
    to.setattr("row", record.row)?;
    to.setattr("against", record.against)
}

fn stake(of: &Bound<'_, PyAny>) -> PyResult<Stake> {
    Ok(Stake {
        points: number(of, "points")?,
        rank: number(of, "rank")?,
        power: number(of, "power")?,
        balls: number(of, "balls")?,
        learned: number(of, "learned")?,
    })
}

/// For a `c_reward`, in the order of its fields.
fn fields(got: &Reward) -> [i64; 12] {
    [
        got.points,
        got.rank,
        got.power,
        got.prize,
        got.fought,
        got.in_a_row,
        got.special,
        got.prize_points,
        got.prize_power,
        got.gained_power,
        got.balls,
        got.prize_balls,
    ]
}

/// 0x1EE6C0: the points turn into ranks.
#[pyfunction]
fn learn(of: &Bound<'_, PyAny>, points: i64) -> PyResult<()> {
    let mut one = card(of, true)?;
    rewards::learn(&mut one, points);
    write_card(of, &one)
}

/// 0x1EF2A0: the bonus that is drawn, by the place on the way.
#[pyfunction]
fn draw_prize(
    of: &Bound<'_, PyAny>,
    against: Option<Bound<'_, PyAny>>,
    place: Option<i64>,
    chooser: Bound<'_, PyAny>,
) -> PyResult<i64> {
    let (one, against) = (card(of, false)?, other(against.as_ref())?);
    let mut luck = Chooser::new(chooser);
    let prize = rewards::draw_prize(&one, against.as_ref(), place, &mut luck);
    luck.check().map(|_| prize)
}

/// 0x3E9B10 after a match with the computer; changes the card and the record.
#[pyfunction]
fn reward(
    of: &Bound<'_, PyAny>,
    against: Option<Bound<'_, PyAny>>,
    with: &Bound<'_, PyAny>,
    won: bool,
    place: Option<i64>,
    chooser: Bound<'_, PyAny>,
) -> PyResult<[i64; 12]> {
    let (mut one, against, mut kept) = (card(of, true)?, other(against.as_ref())?, record(with)?);
    let mut luck = Chooser::new(chooser);
    let got = rewards::reward(&mut one, against.as_ref(), &mut kept, won, place, &mut luck);
    luck.check()?;
    write_card(of, &one)?;
    write_record(with, &kept)?;
    Ok(fields(&got))
}

/// 0x3E9B10 in Z Survivor; changes the card, the record and the stake.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn reward_survivor(
    of: &Bound<'_, PyAny>,
    against: Option<Bound<'_, PyAny>>,
    with: &Bound<'_, PyAny>,
    won: bool,
    staked: &Bound<'_, PyAny>,
    last: bool,
    chooser: Bound<'_, PyAny>,
) -> PyResult<[i64; 12]> {
    let (mut one, against, mut kept) = (card(of, true)?, other(against.as_ref())?, record(with)?);
    let mut stakes = stake(staked)?;
    let mut luck = Chooser::new(chooser);
    let got = rewards::reward_survivor(
        &mut one,
        against.as_ref(),
        &mut kept,
        won,
        &mut stakes,
        last,
        &mut luck,
    );
    luck.check()?;
    write_card(of, &one)?;
    write_record(with, &kept)?;
    staked.setattr("learned", stakes.learned)?;
    Ok(fields(&got))
}

/// 0x22D1B0: what the wheel of Z Survivor gives to a card.
#[pyfunction]
fn take_prize(
    of: &Bound<'_, PyAny>,
    prize: i64,
    staked: &Bound<'_, PyAny>,
    chooser: Bound<'_, PyAny>,
) -> PyResult<()> {
    let (mut one, mut stakes) = (card(of, true)?, stake(staked)?);
    let mut luck = Chooser::new(chooser);
    rewards::take_prize(&mut one, prize, &mut stakes, &mut luck);
    luck.check()?;
    write_card(of, &one)?;
    staked.setattr("learned", stakes.learned)
}

/// After a match of two players; no balls change hands. Either card may be
/// None, and its record.
#[pyfunction]
fn reward_both(
    of: [Option<Bound<'_, PyAny>>; 2],
    with: [Option<Bound<'_, PyAny>>; 2],
    winner: i64,
    chooser: Bound<'_, PyAny>,
) -> PyResult<[Option<[i64; 12]>; 2]> {
    let mut cards = [0, 1].map(|index| of[index].as_ref().map(|one| card(one, true)));
    let mut cards = [cards[0].take().transpose()?, cards[1].take().transpose()?];
    let mut kept = [0, 1].map(|index| with[index].as_ref().map(record));
    let mut kept = [kept[0].take().transpose()?, kept[1].take().transpose()?];
    let mut luck = Chooser::new(chooser);
    let got = rewards::reward_both(&mut cards, &mut kept, winner, &mut luck);
    luck.check()?;
    for index in 0..2 {
        if let (Some(to), Some(one)) = (&of[index], &cards[index]) {
            write_card(to, one)?;
        }
        if let (Some(to), Some(one)) = (&with[index], &kept[index]) {
            write_record(to, one)?;
        }
    }
    Ok(got.map(|one| one.as_ref().map(fields)))
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let py = module.py();
    let power = rewards::POWER
        .map(|row| PyTuple::new(py, row))
        .into_iter()
        .collect::<PyResult<Vec<_>>>()?;
    module.add("POWER", PyTuple::new(py, power)?)?;
    module.add("NO_PRIZE", rewards::NO_PRIZE)?;
    module.add("MOST_POWER", rewards::MOST_POWER)?;
    module.add("MOST_COUNT", rewards::MOST_COUNT)?;
    for (name, table) in [
        ("EXPERIENCE", &rewards::EXPERIENCE[..]),
        ("MORE_POWER", &rewards::MORE_POWER),
    ] {
        let dict = PyDict::new(py);
        for (key, value) in table {
            dict.set_item(key, value)?;
        }
        module.add(name, dict)?;
    }
    for (name, table) in [
        ("BALLS", &rewards::BALLS[..]),
        ("WHEEL_BALLS", &rewards::WHEEL_BALLS),
        ("WHEEL_POINTS", &rewards::WHEEL_POINTS),
        ("WHEEL_POWER", &rewards::WHEEL_POWER),
    ] {
        let dict = PyDict::new(py);
        for (key, value) in table {
            dict.set_item(key, value)?;
        }
        module.add(name, dict)?;
    }
    module.add_function(wrap_pyfunction!(learn, module)?)?;
    module.add_function(wrap_pyfunction!(draw_prize, module)?)?;
    module.add_function(wrap_pyfunction!(reward, module)?)?;
    module.add_function(wrap_pyfunction!(reward_survivor, module)?)?;
    module.add_function(wrap_pyfunction!(take_prize, module)?)?;
    module.add_function(wrap_pyfunction!(reward_both, module)?)
}
