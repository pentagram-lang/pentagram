use std::fmt;

#[derive(Clone, PartialEq, Eq, Hash, Debug)]
pub enum Value {
  Integer(i64),
  String(String),
  Boolean(bool),
}

impl fmt::Display for Value {
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    match self {
      Self::Integer(i) => write!(f, "{i}"),
      Self::String(s) => write!(f, "{s}"),
      Self::Boolean(b) => write!(f, "{b}"),
    }
  }
}

#[cfg(test)]
#[path = "value_test.rs"]
mod value_test;
