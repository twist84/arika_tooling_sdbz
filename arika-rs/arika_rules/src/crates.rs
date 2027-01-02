//! The things that stand in the training room, stage 10 (0x297030): its file
//! has all of them over each other, three shapes, each as strong as one of
//! four names tells. Only those that the pause menu asks for are there.

/// How they stand: not at all, one in the middle, or spread out.
pub const NONE: i64 = 0;
pub const CENTRAL: i64 = 1;
/// The letters of the shapes and strengths, as in the names of the nodes.
const SHAPES: [char; 3] = ['a', 'b', 'c'];
const STRENGTHS: [char; 4] = ['t', 'm', 'h', 'g'];
/// The places of each shape when there are several of it: the first, and the
/// one after the last. The first place of all is the middle of the room.
const PLACES: [(usize, usize); 3] = [(0, 9), (0, 5), (1, 4)];

/// The names of the nodes that are there.
pub fn crates(spread: i64, shape: usize, strength: usize) -> Vec<String> {
    if spread == NONE {
        return Vec::new();
    }
    let (first, end) = if spread == CENTRAL {
        (0, 1)
    } else {
        PLACES[shape]
    };
    (first..end)
        .map(|index| format!("{}{}00_In{}", SHAPES[shape], STRENGTHS[strength], index + 1))
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn as_the_pause_menu_asks() {
        assert!(crates(NONE, 0, 0).is_empty());
        assert_eq!(crates(CENTRAL, 1, 2), ["bh00_In1"]);
        assert_eq!(crates(2, 2, 3), ["cg00_In2", "cg00_In3", "cg00_In4"]);
    }
}
