//! What the scripts of a fighter need of it.
use crate::mover::Mover;
use crate::space::Point;

/// Where a sound comes from: the common ones, those of a fighter, its voice,
/// or one of several cries of it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Channel {
    Common,
    Own,
    Voice,
    Cry,
}

/// What is asked of a sword.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Sword {
    Sheathed = 1,
    Drawn = 2,
    /// Thrown up, and called back.
    Rises = 4,
    Called = 16,
    Glows = 0x40,
    Fades = 0x80,
}

/// What one shouts: as a ki blast begins, in a dash, out of a fall, and when
/// it bats a blast back.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Shout {
    Shoots = 0,
    Dashes = 1,
    Escapes = 2,
    Bats = 3,
}

/// A state that follows, and what it is begun with.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Next {
    State(i64),
    With(i64, i64),
    /// A reaction: its kind, what follows or how hard it is, and the damage.
    Hit(i64, Option<i64>, f64),
}

/// Where a light is from its bone: so far along it, or at a place.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Out {
    Far(f64),
    At(Point),
}

/// A light or something like that on a fighter.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Glow {
    pub effect: &'static str,
    pub bone: &'static str,
    pub out: Out,
    /// Which of its motions.
    pub group: i64,
}

/// What happens when a hand or a blow reaches the opponent.
pub type Happens<A> = Box<dyn Fn(&A) + Send + Sync>;

/// One hit of a motion: its frames, and what it does.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Blow {
    /// Which one of all it is.
    pub id: usize,
    pub first: i64,
    pub last: i64,
    /// By the table of the fighter who strikes.
    pub damage: i64,
    pub flags: i64,
    pub spark: i64,
    /// For the super gauge.
    pub reward: i64,
    /// Where it hits, and how that sounds.
    pub kind: i64,
    pub sound: i64,
    /// What a guard can do against it, and how whoever strikes then stops.
    pub breaks: i64,
    pub stop: i64,
    /// It has balls, with which it meets a body.
    pub has_balls: bool,
}

/// The state of who was hit.
pub const HURT_STATE: i64 = 36;

/// What else a shot of some kinds is begun with.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum With {
    Whole(i64),
    Part(f64),
    Is(bool),
    /// Three numbers: a turn about each axis, or a place.
    Turns(Point),
    /// What it is like later: another record of the game.
    Record(i64),
    Records([i64; 2]),
    Name(&'static str),
}

/// A beam, which one steers while the move goes on.
#[derive(Clone, Copy, Debug)]
pub struct Beam {
    /// Of which move, light or heavy, and as a Super Saiyan: what it is like.
    pub move_kind: i64,
    pub heavy: bool,
    pub golden: bool,
    /// How long it is.
    pub pieces: i64,
    pub bone: i64,
    pub offset: Point,
    pub level: i64,
}

/// A shot of a special move.
#[derive(Clone, Debug)]
pub struct Shot<H> {
    pub kind: &'static str,
    /// Where the game has its numbers.
    pub record: i64,
    /// From which bone it starts, and how far from that.
    pub bone: i64,
    pub offset: Point,
    /// Which hit of the motion it has.
    pub level: i64,
    pub look: &'static str,
    /// Those of another motion than the one that plays.
    pub hits: Option<H>,
    pub with: Vec<(&'static str, With)>,
}

impl<H: Clone> Shot<H> {
    pub fn new(kind: &'static str, record: i64, bone: i64) -> Self {
        Self {
            kind,
            record,
            bone,
            offset: [0.0; 3],
            level: 1,
            look: "",
            hits: None,
            with: Vec::new(),
        }
    }

    pub fn at(self, offset: Point) -> Self {
        Self { offset, ..self }
    }

    pub fn level(self, level: i64) -> Self {
        Self { level, ..self }
    }

    pub fn look(self, look: &'static str) -> Self {
        Self { look, ..self }
    }

    pub fn hits(self, hits: &Option<H>) -> Self {
        Self {
            hits: hits.clone(),
            ..self
        }
    }

    pub fn with(mut self, name: &'static str, what: With) -> Self {
        self.with.push((name, what));
        self
    }
}

/// What the camera and the gauges hear of.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum News {
    Film(i64),
    /// The film is over.
    Cut,
    /// So many hits in a row are over; nobody holds or hits it any more.
    Combo(i64),
    /// The first attack of a round, and what it gives.
    First(i64),
    /// How many hits in a row; health before one, with its flags.
    Hits(i64),
    Hurt(i64, i64),
    Free,
    /// All is slow for so many frames.
    Slow(i64),
}

/// The faces that moves make.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Face {
    Rests = 1,
    Hurts = 2,
    Angry = 4,
    Teases = 16,
}

/// Asked when a fighter chooses what to do next, before its script goes on.
pub type Question<A> = Box<dyn Fn(&A) -> Option<Next> + Send + Sync>;

/// A fighter that plays a script, and its opponent, which it may also move.
pub trait Actor: Clone + Send + Sync + Sized + 'static {
    /// A shot, or the hits of a motion, which only the fighter looks into.
    type Held: Clone + Send + Sync;

    /// The game of the EU beta, not one that was sold.
    fn is_beta(&self) -> bool;
    /// Somebody else than a player has its buttons.
    fn is_computer(&self) -> bool;
    fn number(&self) -> i64;
    fn state(&self) -> i64;
    /// The last frame of a kind of blows.
    fn ends(&self, kind: usize) -> i64;
    fn size(&self) -> f64;
    /// How fast it falls.
    fn fall(&self) -> f64;
    fn has_opponent(&self) -> bool;
    /// The one that it looks at, to move that as well.
    fn other(&self) -> Self;
    /// Where the opponent is, and its state.
    fn opponent(&self) -> (Mover, i64);
    fn opponent_height(&self) -> f64;
    fn mover(&self) -> Mover;

    // Its motion: the frame, the place in the action, whether that is over.
    fn frame(&self) -> i64;
    fn part(&self) -> i64;
    fn is_finished(&self) -> bool;
    /// All frames of it.
    fn length(&self) -> i64;
    /// Since this frame another part plays.
    fn has_changed(&self) -> bool;
    fn play(&self, slot: i64, index: usize, blend: f64);
    /// Play a motion that belongs to the opponent.
    fn follow(&self, slot: i64, index: usize, blend: f64);
    /// Or to somebody else.
    fn follow_of(&self, who: &Self, slot: i64, index: usize, blend: f64);
    /// How far the motion went in this frame.
    fn moved(&self) -> Point;
    fn advance(&self) {
        self.advance_by(1.0);
    }
    fn advance_by(&self, speed: f64);

    // How it moves.
    fn drift(&self);
    /// Without looking for the floor.
    fn drift_over(&self);
    /// Look for walls and the floor; true if there was a wall.
    fn settle(&self) -> bool;
    fn set_position(&self, position: Point);
    /// With a wall behind: the opponent goes back in its place.
    fn drift_against(&self);
    fn halt(&self);
    fn face(&self);
    fn turn(&self, most: f64);
    fn turn_by(&self, angle: f64);
    fn turn_round(&self);
    fn spin(&self);
    fn angle(&self) -> f64;
    fn set_angle(&self, angle: f64);
    fn ahead(&self) -> Point;
    fn aside(&self) -> f64;
    /// How steep it was up to the opponent, down is more, and the angle there.
    fn above(&self) -> f64;
    fn aim(&self) -> (f64, f64);
    fn toward_opponent(&self, widest: Option<f64>) -> Point;
    fn jump_ahead(&self, far: f64);
    fn follow_motion(&self, part: f64, angle: f64);
    fn lands(&self, hovered: bool) -> bool;
    fn stance(&self) -> i64;
    fn set_stance(&self, stance: i64);
    fn is_grounded(&self) -> bool;
    fn speed(&self) -> Point;
    fn set_speed(&self, speed: Point);
    fn drag(&self) -> Point;
    fn set_drag(&self, drag: Point);
    fn pull(&self) -> Point;
    fn set_pull(&self, pull: Point);
    /// It leaves the floor, and does not look for one.
    fn set_rising(&self, rising: bool);
    fn set_still(&self, still: bool);
    fn set_careful(&self, careful: bool);
    fn tumble(&self) -> f64;
    fn set_tumble(&self, angle: f64);
    /// Whether a wall stopped it, and which way that faces, with its flags.
    fn is_walled(&self) -> bool;
    fn wall(&self) -> Option<(Point, i64)>;
    /// Does it hit the wall, or the floor, hard enough to be thrown back?
    fn slams_on_wall(&self) -> bool;
    fn slams_on_floor(&self) -> bool;
    fn forget_wall_slam(&self);

    // What it does next.
    fn come_to_rest(&self);
    fn come_to_rest_in(&self, state: i64);
    fn enter(&self, state: i64);
    /// A reaction, as of `Next::Hit`.
    fn enter_hit(&self, kind: i64, then: Option<i64>, damage: f64);
    /// Once all hits of this frame were dealt.
    fn set_next(&self, next: Next);
    /// For how many frames nobody grabs it then.
    fn set_after(&self, frames: i64);
    fn on_choose(&self, question: Question<Self>);
    fn forget_question(&self);
    fn goes_on_with(&self, kind: i64) -> bool;
    /// Any special move may follow this one.
    fn set_open(&self);
    /// Take whom the hand reaches, also out of these reactions.
    fn on_catch(&self, reactions: &[i64], takes: Happens<Self>);
    fn forget_hand(&self);
    fn forget_touch(&self);
    /// When its blow hits.
    fn on_touch(&self, strikes: Happens<Self>);
    /// Which of the commands of its move was given.
    fn which_command(&self) -> usize;
    fn reset_commands(&self);

    // Its blow.
    /// The next blow moves by its motion again.
    fn set_forgets(&self, forgets: bool);
    /// Strings whistle before each hit.
    fn set_whistling(&self, whistling: bool);
    /// It may break off the blow.
    fn set_free(&self, free: bool);
    /// It goes on only if it hits.
    fn lock(&self);
    fn has_landed(&self) -> bool;
    fn forget_landing(&self);
    /// Which hit of the motion counts first.
    fn set_level(&self, level: i64);
    /// Its first hit counts once more.
    fn strike_again(&self);
    /// The first frames of the first hit of the motion, and of the next one.
    fn first_hit(&self) -> Option<i64>;
    fn next_hit(&self) -> Option<i64>;
    fn shoot(&self, heavy: bool);
    /// A blast that belongs to a throw.
    fn shoot_own(&self, kind: &str);
    /// All hits of the motion, and those that count since it went on once.
    fn motion_hits(&self) -> Vec<Blow>;
    fn hits(&self) -> Vec<Blow>;
    fn held_hits(&self) -> Self::Held;

    // Its shots.
    fn throw(&self, shot: Shot<Self::Held>) -> Self::Held;
    fn no_hits(&self) -> Self::Held;
    fn fire(&self, beam: Beam) -> Self::Held;
    fn is_gone(&self, shot: &Self::Held) -> bool;
    fn shot_number(&self, shot: &Self::Held, name: &str) -> f64;
    /// Do something; did that work?
    fn shot_does(&self, shot: &Self::Held, what: &str) -> bool;
    /// Where it is and what it goes for, once it flies.
    fn shot_goes(&self, shot: &Self::Held) -> Option<(Point, Point)>;
    fn throw_globe(&self, shot: &Self::Held, record: i64, pitch: f64, power: f64);
    /// Turn it to the opponent; the angle of that, if it is still there.
    fn aim_spirit(&self, shot: &Self::Held) -> Option<f64>;
    /// How far up and down turn who fires that record, in a frame.
    fn steers_by(&self, record: i64) -> f64;
    /// The ball that it may call back.
    fn ball(&self) -> Option<Self::Held>;
    fn set_ball(&self, ball: &Self::Held);
    /// The wind that stays, in place of the one before.
    fn set_eye(&self, shot: Shot<Self::Held>);
    /// The wind in the air becomes a tall one.
    fn wave_to_wind(&self);
    fn set_house(&self, shot: Shot<Self::Held>);
    /// The buttons of the hands that may have another wave.
    fn free_hands(&self) -> Vec<u32>;
    fn set_shot(&self, shot: &Self::Held, name: &str, value: With);
    fn shot_is(&self, shot: &Self::Held, name: &str) -> bool;
    fn tell_shot(&self, shot: &Self::Held, what: &str);
    /// Up or down and to the side, from a shot that is held to the opponent,
    /// as far as a record lets it.
    fn aim_shot(&self, shot: &Self::Held, record: i64) -> (f64, f64);
    fn send_shot(&self, shot: &Self::Held, record: i64, aimed: (f64, f64));
    /// What grew in the hand goes off, if it is still there.
    fn let_fly(&self, shot: &Self::Held);
    fn let_go_whip(&self, whip: &Self::Held, long: f64);
    /// The fist of 23 is this shot.
    fn carry_fist(&self, shot: &Self::Held);
    /// Shots that it has to wait for before the next ones.
    fn has_shots(&self) -> bool;
    fn wait_for(&self, shot: &Self::Held);
    fn forget_shots(&self);
    fn forget_gone_shots(&self);
    fn tell_shots(&self);
    /// The frame that it saw last, for the cuts of Trunks.
    fn seen_frame(&self) -> i64;
    fn set_seen_frame(&self, frame: i64);
    /// Which of its two throws.
    fn is_backward(&self) -> bool;
    fn set_backward(&self, backward: bool);
    fn tell_throw(&self);

    // The buttons.
    fn holds(&self, button: u32) -> bool;
    /// Is guard held, wherever the opponent is?
    fn guards(&self) -> bool;
    fn pressed(&self, buttons: u32) -> u32;
    /// Look for a command while the move goes on; was it given?
    fn looks_for(&self, command: &[u32]);
    fn was_given(&self) -> bool;
    /// All that is held, with up and down as seen from far.
    fn held_from_far(&self) -> u32;
    fn held_from_near(&self) -> u32;
    /// As seen from far, by where the opponent is.
    fn held_from_behind(&self) -> u32;
    /// The same by where the opponent is, seen from near.
    fn held_near(&self) -> u32;
    /// Those that ended the command of its move.
    fn used_buttons(&self) -> u32;
    /// For how many frames only ahead was held.
    fn forward(&self) -> i64;
    /// Count these buttons in their order from the next frame on. Of the lists
    /// in `far` directions count as seen from far.
    fn expect(&self, lists: &[&[u32]], far: &[usize]);
    fn expects(&self) -> bool;
    fn count(&self, list: usize) -> usize;
    fn set_count(&self, list: usize, count: usize);
    fn forget_presses(&self);
    /// How many were pressed, to get free.
    fn mashed(&self) -> i64;
    fn set_mashed(&self, mashed: i64);
    /// Who is played by a computer: how many frames until it gets free.
    fn struggles(&self) -> Option<i64>;
    /// How good its computer is, and how good who plays it is thought to be.
    fn skill(&self) -> Option<i64>;
    fn rated(&self) -> i64;

    // Its gauges.
    fn health(&self) -> i64;
    fn set_health(&self, health: i64);
    fn lose(&self, damage: f64);
    /// Of its own will.
    fn give_health(&self, amount: i64);
    /// What a hit takes that is part of a throw.
    fn thrown_damage(&self, blow: &Blow) -> f64;
    fn ki(&self) -> f64;
    fn pay(&self, ki: f64, wait: i64);
    fn super_gauge(&self) -> i64;
    fn gain(&self, amount: f64);
    fn spend(&self, amount: i64);
    fn combo(&self) -> i64;
    fn weight(&self) -> i64;
    /// Of a beam that hit it.
    fn lean(&self) -> f64;
    fn add_ki(&self, ki: f64);
    /// As exact as the original has it.
    fn round_ki(&self);
    /// For so many frames more power (0), or more speed (1).
    fn boost(&self, which: usize, frames: i64);
    /// What its card gives for the next blast in a row that it caught.
    fn drains(&self, count: usize) -> i64;
    fn revives(&self) -> bool;
    fn eat_bean(&self);

    // What others may do to it.
    fn keep_safe(&self) {
        self.keep_safe_for(1);
    }
    fn keep_safe_for(&self, frames: i64);
    /// Nobody pushes it away in this frame.
    fn set_unpushed(&self);
    /// No wall stops it.
    fn set_unwalled(&self, unwalled: bool);
    /// How many of the three throws of 16 follow the next time.
    fn drivers(&self) -> i64;
    fn set_drivers(&self, drivers: i64);
    /// How much larger it is than it was.
    fn grown(&self) -> f64;
    fn set_grown(&self, grown: f64);
    fn set_ungrabbed(&self, frames: i64);
    fn set_slammed(&self);
    fn has_caught(&self) -> bool;
    fn has_parried(&self) -> bool;
    fn forget_parry(&self);
    /// A blow met it in this frame.
    fn was_met(&self) -> bool;
    /// For so many frames it is quick, or bears blows.
    fn set_changed(&self, quick: i64, bears: i64);
    /// Against shots (1), blows (2), or nothing.
    fn set_armour(&self, kinds: i64);
    fn forget_catch(&self);
    fn set_reaction(&self, kind: i64);
    fn set_no_way_out(&self, none: bool);

    // What is heard and seen.
    fn sound(&self, number: i64, channel: Channel);
    fn tell(&self, news: News);
    /// It is on the other side for the camera, which may stay there.
    fn is_mirrored(&self) -> bool;
    fn set_keeps_view(&self, keeps: bool);
    fn sound_of_opponent(&self, number: i64);
    fn shout(&self, what: Shout);
    /// What everybody shouts in a move of these, or `other` in the rest.
    fn shouts(&self, which: usize, other: Option<i64>);
    /// One of the shouts that only some have.
    fn says(&self, which: usize);
    /// 0x2D4C30: all stand still for a super.
    fn stop_time(&self, bone: &str);
    fn is_golden(&self) -> bool;
    fn turn_golden(&self);
    /// A face that comes, stays and goes in so many seconds.
    /// With less than nought it stays until the next one.
    fn looks(&self, face: Face, comes: f64, stays: f64, goes: f64);
    /// It is not to be seen.
    fn set_unseen(&self, unseen: bool);
    /// The flesh in the hand of 26.
    fn set_flesh(&self, shown: bool);
    /// Who is beaten is silent.
    fn cry(&self, kind: i64);
    /// The sound and the shake of a hit, and its flash.
    fn struck(&self, number: i64);
    fn shaken_by(&self, blow: &Blow);
    fn spark(&self, kind: i64, place: Point);
    /// Where a bone of somebody is, or a place beside it.
    fn reach(&self, of: &Self, bone: &str, offset: Point) -> Point;
    fn shake(&self, kind: i64, strength: f64);
    fn effect(&self, kind: i64, bone: &str, size: f64, group: i64);
    fn set_glow(&self, glow: Option<Glow>);
    /// An effect that stays where a bone is now.
    fn flare(&self, effect: &str, bone: &str, offset: Point, motion: i64);
    /// The same, but not turned like the fighter.
    fn flare_upright(&self, effect: &str, bone: &str, offset: Point, size: f64);
    /// An effect where the fighter is now.
    fn flash(&self, effect: &str);
    fn flare_at(&self, effect: &str, place: Point, motion: Option<i64>);
    fn tell_dazed(&self, effect: i64);
    fn set_trails(&self, trails: bool);
    fn has_sword(&self) -> bool;
    /// The second one of 27.
    fn has_other_sword(&self) -> bool;
    fn take_both_swords(&self);
    /// Once the motion is that far.
    fn sword(&self, what: Sword, frame: i64);
    /// A light around it while it dashes.
    fn wear(&self, light: Option<&str>);
    fn step_worn(&self);
    /// The light of a fist that flies.
    fn wear_fist(&self, light: &str);
    /// What a turning staff looks like, and how wide that is.
    fn wear_wheel(&self, light: &str);
    fn turn_wheel(&self, size: f64);
    /// A ball over it, which closes around the opponent.
    fn wear_cage(&self, look: &str) -> Self::Held;
    fn close_cage(&self, ball: &Self::Held);
    fn look_caged(&self, comes: f64);
    fn change_sword(&self);
    fn set_fan(&self, open: bool);
    /// How long the staff in her hand is.
    fn set_staff(&self, long: Option<f64>);
    /// A bone, and how far it is raised, for this frame.
    fn set_arm(&self, bone: &str, angle: f64);
    fn set_stretch(&self, long: f64);
    /// It is known where the bones are.
    fn has_bones(&self) -> bool;
    /// The colour of who is charged up: comes, stays, goes.
    fn look_charged(&self, comes: f64, stays: f64, goes: f64);
    /// Until it ends; `part` of it is gone already.
    fn look_still_charged(&self, part: f64);
    fn look_plain(&self);
    /// The tail of 22: how long, bent and raised it is, and its light.
    fn set_tail(&self, tail: [f64; 4]);
    /// Done in this round already.
    fn was_once(&self) -> bool;
    fn set_once(&self);
    /// It glides, and any special move may follow.
    fn set_gliding(&self, glides: bool);
    /// The hand of 23 that flies: L or R, or none.
    fn set_hands_off(&self, which: &str);
    /// From 0 up to 1.
    fn random(&self) -> f64;
    fn random_below(&self, end: usize) -> usize;

    /// For how long it is in its state, or how long that still lasts.
    fn timer(&self) -> i64;
    fn set_timer(&self, frames: i64);
    /// Begin a state once it does not stand still any more after a hit.
    fn enter_later(&self, state: i64);
    /// What `on_choose` or a reaction answers now, and what begins with that.
    fn answer(&self) -> Option<(i64, Option<Self::Held>)>;
    fn enter_with(&self, state: i64, with: Option<Self::Held>);
    /// One more frame of the script of its state.
    fn go_on(&self);
    /// It stands still after a hit.
    fn is_stopped(&self) -> bool;
    /// It is the first frame of a blow; asked only once.
    fn takes_fresh(&self) -> bool;
    /// It may break off its blow.
    fn is_free(&self) -> bool;
    /// Its blow came out of a jump, or has to hit before it goes on.
    fn is_bound(&self) -> bool;
    fn began_in_dash(&self) -> bool;
    /// Frames of its swing.
    fn since(&self) -> i64;
    fn set_since(&self, frames: i64);
    /// Its back is to the opponent; the angle to that one.
    fn is_behind(&self) -> bool;
    fn bearing(&self) -> f64;
    /// While it turns: to where, how far that still is, and which way.
    fn turning(&self) -> (f64, f64, f64);
    fn set_turning(&self, target: f64, left: f64, way: f64);
    /// How it breathes while it hovers: in which frame, and how high it is.
    fn phase(&self) -> i64;
    fn set_bob(&self, height: f64, phase: i64);
    /// Around where the opponent is, by so much a frame.
    fn begin_circle(&self, step: f64);
    fn circle(&self);
    /// Its numbers: how fast it walks, and up, along and the pull of a jump.
    fn walk_speed(&self, which: usize) -> f64;
    fn jump(&self, which: usize) -> (f64, f64, f64);
    fn is_quick(&self) -> bool;
    fn is_boosted(&self, which: usize) -> bool;
    /// How much faster its card makes it.
    fn walks_faster(&self, hovers: bool) -> f64;
    /// Its card lets it guard.
    fn may_guard(&self) -> bool;
    /// Both pressed, at most a frame apart.
    fn both(&self, buttons: u32) -> bool;
    fn forget_taps(&self);
    /// The states of a dash, a jump and a walk that the buttons ask for.
    fn asked_dash(&self) -> Option<i64>;
    fn asked_jump(&self) -> Option<i64>;
    fn asked_walk(&self, far: bool) -> Option<i64>;
    /// How its computer gets up, or is on its feet at once.
    fn computer_rises(&self) -> i64;
    fn computer_escapes(&self) -> Option<i64>;
    fn effect_turned(&self, kind: i64, size: f64, turn: f64);
    fn hover_flash(&self);

    /// No blow moves it now.
    fn bears_blows(&self) -> bool;
    /// The same for so many blows, or for all.
    fn set_armour_for(&self, kinds: i64, blows: i64);
    /// What its card gives it.
    fn card_knows(&self, skill: &str) -> bool;
    /// Moves that came out of others do not count any more.
    fn forget_cancels(&self);
    /// For so long it may escape out of its guard.
    fn set_escapes(&self, frames: i64);
    /// With little health some of its skills begin, once.
    fn card_wakes(&self) -> bool;
    /// What can be read then.
    fn tell_waking(&self);
    /// Who plays it did well.
    fn rate(&self, points: i64);
    /// Its computer guards more.
    fn make_careful(&self, frames: i64);
    fn set_combo(&self, hits: i64);
    fn set_locked(&self, locked: bool);
    /// Its motion does not move it; whether that ends with a blow.
    fn is_still(&self) -> bool;
    fn forgets(&self) -> bool;
    /// No button is counted any more.
    fn drop_presses(&self);
    /// Up and down do not turn its ball any more.
    fn unsteer_ball(&self);
    fn forget_open(&self);
    /// Its head turns to the opponent, or ahead again.
    fn gaze(&self, at_opponent: bool, seconds: f64);
    fn forget_later(&self);
    fn set_state(&self, state: i64);
    /// It was up again just now.
    fn set_reversal(&self, reversal: bool);
    /// The cloud of 10 comes.
    fn mount(&self);
    /// It does not stand still after a hit any more.
    fn go_on_moving(&self);
    fn forget_tail(&self);
    /// She holds no fan, and does not wave it.
    fn forget_fan(&self);
    /// It may be thrown up, dazed and slammed once more.
    fn recovers(&self);
    /// A wall and the floor may throw it back.
    fn set_slams(&self, may: bool);
    /// The script of a state, up to its first frame.
    fn begin_script(&self, state: i64, with: Option<Self::Held>, escapes: bool);
    /// A blow, maybe out of a dash, or else of a jump.
    fn begin_blow(&self, dashed: bool, flies: bool);

    /// Which hit of its motion counts now, and whether that met somebody.
    fn hit_now(&self) -> usize;
    fn set_hit_now(&self, hit: usize);
    /// Which one counts first.
    fn level(&self) -> usize;
    fn has_struck(&self) -> bool;
    /// The next hit may meet somebody, and things of the stage.
    fn forget_struck(&self);
    /// Its hand takes somebody in this move.
    fn has_hand(&self) -> bool;
    /// It also takes somebody out of that reaction.
    fn reaches_out(&self, reaction: i64) -> bool;
    /// Which reaction it is in, or -1.
    fn reaction(&self) -> i64;
    /// What the hand does to the opponent.
    fn holds_other(&self);
    /// The first attack of the round is over.
    fn had_first(&self) -> bool;
    fn set_had_first(&self);
    /// Nobody hits it now.
    fn is_safe(&self) -> bool;
    /// What hurts it counts.
    fn counts(&self) -> bool;
    /// Out of how many moves this one came.
    fn cancels(&self) -> i64;
    /// More power that was won, and how tough it is.
    fn won_power(&self) -> f64;
    fn toughness(&self) -> f64;
    /// How much more of something its card gives.
    fn card_part(&self, name: &str) -> f64;
    /// What is left of its hits after moves out of others.
    fn card_hurts(&self) -> f64;
    /// Its armour bears that.
    fn card_stands(&self, kind: i64, shot: bool) -> bool;
    /// Another move may come out of this one.
    fn open_card(&self, open: bool);
    /// How much a hit of it takes away.
    fn hurts(&self, blow: &Blow) -> i64;
    /// See `gauges::damage`; also less for hits in a row.
    fn hit_by(&self, hurts: i64, attack: (f64, f64, f64, f64, f64), tough: f64, guard: f64) -> i64;
    /// It loses health, and cries if that was all.
    fn suffers(&self, damage: i64);
    /// Its computer is lucky.
    fn computer_guards(&self) -> bool;
    /// It stops after a hit, by that row of frames.
    fn stand_still(&self, number: i64);
    fn flash_of(&self, kind: i64, place: Point, size: f64);
    /// The flash of a hit.
    fn spark_of(&self, kind: i64, place: Point, size: f64);
    fn set_lean(&self, pitch: f64);
    /// It guards that hit, or is thrown by it.
    fn enter_guarded(&self, hit: &Self::Held, angle: f64);
    fn enter_struck(&self, kind: i64, hit: &Self::Held, angle: f64);
    fn struck_by(&self, sound: i64, guarded: bool);
    fn set_landed(&self, landed: bool);
    fn is_locked(&self) -> bool;
    fn enter_later_with(&self, state: i64, with: i64);
    /// It was dazed, or thrown high up, since it last stood.
    fn was_dazed(&self) -> bool;
    fn set_dazed(&self);
    fn was_blown(&self) -> bool;
    fn set_blown(&self);
    /// Its armour takes a hit, which is seen.
    fn bears_it(&self);
    /// That hit sends it to another area.
    fn goes_away(&self, hit: &Self::Held, by: &Self) -> bool;
    fn set_sent(&self, sent: bool);
    /// A wall (0) or the floor (1) may throw it back; one did.
    fn may_slam(&self, side: usize) -> bool;
    fn was_slammed(&self) -> bool;
    /// It threw nothing and played nothing in this frame.
    fn begins_frame(&self);
    /// For how long it still stands after a hit.
    fn stop(&self) -> i64;
    fn set_stop(&self, frames: i64);
    /// The next of its stops, if there is one.
    fn stops_again(&self);
    /// A state waits until it does not stand any more.
    fn has_later(&self) -> bool;
    fn enter_kept(&self);
    /// Its buttons do nothing.
    fn is_held(&self) -> bool;
    fn read(&self, buttons: u32);
    /// The special move whose command is complete.
    fn commanded(&self) -> Option<i64>;
    fn computer_rests(&self);
    /// The buttons that its computer holds.
    fn computer_holds(&self) -> u32;
    /// The special move that its computer wants.
    fn computer_orders(&self) -> Option<i64>;
    /// One frame less to escape out of a guard.
    fn count_escapes(&self);
    /// It touches nothing, and is not too far from the opponent.
    fn forget_touched(&self);
    /// Back, then ahead, with guard held by then.
    fn asks_to_catch(&self) -> bool;
    /// One frame less of what makes it stronger, quick or heavy.
    fn count_changes(&self);
    fn recover(&self, more: f64);
    /// So high it stood last.
    fn stands_here(&self);
    /// The state that `set_next` asked for.
    fn wanted(&self) -> Option<(i64, Option<Self::Held>)>;
    /// For how long nobody grabs it then.
    fn take_after(&self) -> i64;
    /// One frame less in which nobody hits, grabs or pushes it.
    fn count_safe(&self);
    /// Where it is, and how it is turned, for the next frame.
    fn remembers_place(&self);
    /// The opponent is behind it, for the camera.
    fn set_away(&self, away: bool);
}
