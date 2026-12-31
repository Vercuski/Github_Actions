//! A tiny stack.

pub mod errors;

/// A stack of integers. See [`errors::Empty`].
#[derive(Default)]
pub struct Stack {
    items: Vec<i32>,
}

impl Stack {
    /// Push a value.
    ///
    /// # Examples
    ///
    /// ```
    /// let mut s = sample_stack::Stack::default();
    /// assert_eq!(s.push(1), 1);
    /// ```
    pub fn push(&mut self, value: i32) -> usize {
        self.items.push(value);
        self.items.len()
    }
}
