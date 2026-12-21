use super::*;
use blake3::Hasher;
use pretty_assertions::assert_eq;

#[test]
fn test_span_display() {
  let span = Span { start: 10, end: 25 };
  assert_eq!(span.to_string(), "10..25");
}

#[test]
fn test_span_hash_update() {
  let span = Span { start: 10, end: 20 };
  let mut hasher = Hasher::new();
  update_span_hash(&span, &mut hasher);
  let hash1 = hasher.finalize();

  let mut hasher_expected = Hasher::new();
  hasher_expected.update(&10usize.to_le_bytes());
  hasher_expected.update(&20usize.to_le_bytes());
  let hash2 = hasher_expected.finalize();

  assert_eq!(hash1, hash2);
}

#[test]
fn test_spanned_new() {
  let span = Span { start: 1, end: 5 };
  let spanned = Spanned::new("hello", span);
  assert_eq!(
    spanned,
    Spanned {
      value: "hello",
      span: Span { start: 1, end: 5 }
    }
  );
}
