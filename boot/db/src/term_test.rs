use super::*;
use crate::span::Span;
use pretty_assertions::assert_ne;

fn s<T>(value: T) -> Spanned<T> {
  Spanned::new(value, Span { start: 0, end: 1 })
}

#[test]
fn test_hash_terms_distinguishes_tagged_value_variants() {
  let bool_true = [s(Term::Literal(Value::Boolean(true)))];
  let str_one = [s(Term::Literal(Value::String("\x01".to_string())))];
  assert_ne!(hash_terms(&bool_true), hash_terms(&str_one));

  let bool_false = [s(Term::Literal(Value::Boolean(false)))];
  let str_zero = [s(Term::Literal(Value::String("\x00".to_string())))];
  assert_ne!(hash_terms(&bool_false), hash_terms(&str_zero));

  let int_one = [s(Term::Literal(Value::Integer(1)))];
  let str_int_bytes = [s(Term::Literal(Value::String(
    String::from_utf8(1_i64.to_le_bytes().to_vec()).unwrap(),
  )))];
  assert_ne!(hash_terms(&int_one), hash_terms(&str_int_bytes));

  let split_left = [
    s(Term::Literal(Value::String("ab".to_string()))),
    s(Term::Literal(Value::String("c".to_string()))),
  ];
  let split_right = [
    s(Term::Literal(Value::String("a".to_string()))),
    s(Term::Literal(Value::String("bc".to_string()))),
  ];
  assert_ne!(hash_terms(&split_left), hash_terms(&split_right));
}

#[test]
fn test_hash_resolved_terms_distinguishes_tagged_value_variants() {
  let bool_true = [s(ResolvedTerm::Literal(Value::Boolean(true)))];
  let str_one =
    [s(ResolvedTerm::Literal(Value::String("\x01".to_string())))];
  assert_ne!(
    hash_resolved_terms(&bool_true),
    hash_resolved_terms(&str_one)
  );

  let bool_false = [s(ResolvedTerm::Literal(Value::Boolean(false)))];
  let str_zero =
    [s(ResolvedTerm::Literal(Value::String("\x00".to_string())))];
  assert_ne!(
    hash_resolved_terms(&bool_false),
    hash_resolved_terms(&str_zero)
  );

  let int_one = [s(ResolvedTerm::Literal(Value::Integer(1)))];
  let str_int_bytes = [s(ResolvedTerm::Literal(Value::String(
    String::from_utf8(1_i64.to_le_bytes().to_vec()).unwrap(),
  )))];
  assert_ne!(
    hash_resolved_terms(&int_one),
    hash_resolved_terms(&str_int_bytes)
  );
}
