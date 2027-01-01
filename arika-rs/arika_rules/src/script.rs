//! Moves as scripts that stop once in a frame.
//!
//! A script is an `async` function. Nothing else runs meanwhile: `frame` only
//! gives back what plays it, which goes on in the next frame.
use std::future::{poll_fn, Future};
use std::pin::Pin;
use std::task::{Context, Poll, Waker};

/// Go on in the next frame.
pub fn frame() -> impl Future<Output = ()> + Send {
    let mut is_next = false;
    poll_fn(move |_| {
        if is_next {
            return Poll::Ready(());
        }
        is_next = true;
        Poll::Pending
    })
}

pub struct Script(Pin<Box<dyn Future<Output = ()> + Send>>);

impl Script {
    pub fn new(steps: impl Future<Output = ()> + Send + 'static) -> Self {
        Self(Box::pin(steps))
    }

    /// Up to the next frame; true when there is none.
    pub fn step(&mut self) -> bool {
        let mut context = Context::from_waker(Waker::noop());
        self.0.as_mut().poll(&mut context).is_ready()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::{Arc, Mutex};

    async fn twice(seen: &Mutex<Vec<i32>>, what: i32) {
        for _ in 0..2 {
            seen.lock().unwrap().push(what);
            frame().await;
        }
    }

    #[test]
    fn a_script_stops_in_each_frame_also_within_another() {
        let seen = Arc::new(Mutex::new(Vec::new()));
        let writes = seen.clone();
        let mut script = Script::new(async move {
            twice(&writes, 1).await;
            twice(&writes, 2).await;
            writes.lock().unwrap().push(3);
        });
        let mut lengths = Vec::new();
        while !script.step() {
            lengths.push(seen.lock().unwrap().len());
        }
        assert_eq!(lengths, [1, 2, 3, 4]);
        assert_eq!(*seen.lock().unwrap(), [1, 1, 2, 2, 3]);
    }
}
