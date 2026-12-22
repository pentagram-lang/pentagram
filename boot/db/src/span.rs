use blake3::Hasher;
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct Span {
  pub start: usize,
  pub end: usize,
}

pub(crate) fn update_span_hash(span: &Span, hasher: &mut Hasher) {
  hasher.update(&span.start.to_le_bytes());
  hasher.update(&span.end.to_le_bytes());
}

impl fmt::Display for Span {
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    write!(f, "{}..{}", self.start, self.end)
  }
}

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct Spanned<T> {
  pub value: T,
  pub span: Span,
}

impl<T> Spanned<T> {
  #[must_use]
  pub fn new(value: T, span: Span) -> Self {
    Self { value, span }
  }
}

#[cfg(test)]
#[path = "span_test.rs"]
mod span_test;
