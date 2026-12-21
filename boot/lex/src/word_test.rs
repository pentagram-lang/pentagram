use super::*;
use boot_db::IdentifierToken;
use boot_db::KeywordToken;

fn ident(s: &str) -> Token {
  Token::Identifier(IdentifierToken::Word(s.to_string()))
}

fn unknown(s: &str) -> Token {
  Token::Unknown(s.to_string())
}

#[track_caller]
fn check_word(
  input: &str,
  expected: &Token,
  expected_offset: usize,
  expected_head: Option<char>,
) {
  let mut cursor = CharCursor::new(input);
  let head = cursor.head.unwrap();
  let token = lex_word(&mut cursor, 0, head);
  assert_eq!(&token, expected, "Failed for input: '{input}'");
  assert_eq!(
    (cursor.offset, cursor.head),
    (expected_offset, expected_head),
    "Unexpected cursor state for input: '{input}'"
  );
}

#[track_caller]
fn check_hyphen_prefix(
  input: &str,
  expected: &Token,
  expected_offset: usize,
  expected_head: Option<char>,
) {
  let mut cursor = CharCursor::new(input);
  advance_char_cursor(&mut cursor);
  let token = lex_word_hyphen_prefix(&mut cursor, 0);
  assert_eq!(&token, expected, "Failed for input: '{input}'");
  assert_eq!(
    (cursor.offset, cursor.head),
    (expected_offset, expected_head),
    "Unexpected cursor state for input: '{input}'"
  );
}

#[test]
fn test_lex_keyword_def() {
  check_word("def", &Token::Keyword(KeywordToken::Def), 3, None);
}

#[test]
fn test_lex_identifier() {
  check_word("hello-world", &ident("hello-world"), 11, None);
}

#[test]
fn test_lex_minus_word() {
  check_hyphen_prefix("-", &ident("-"), 1, None);
}

#[test]
fn test_lex_invalid_minus_word() {
  check_hyphen_prefix("-abc", &unknown("-abc"), 4, None);
}

#[test]
fn test_lex_plus_word() {
  check_word("+", &ident("+"), 1, None);
}

#[test]
fn test_lex_invalid_plus_word() {
  check_word("+abc", &unknown("+abc"), 4, None);
}

#[test]
fn test_lex_double_hyphen_invalid() {
  check_word("foo--bar", &unknown("foo--bar"), 8, None);
}

#[test]
fn test_lex_start_with_underscore_valid() {
  check_word("_foo", &ident("_foo"), 4, None);
}

#[test]
fn test_lex_word_with_underscore() {
  check_word("foo_bar", &ident("foo_bar"), 7, None);
}

#[test]
fn test_lex_unicode_word() {
  check_word("π", &ident("π"), 2, None);
}

#[test]
fn test_lex_word_stops_at_unknown() {
  check_word("foo[bar]", &ident("foo"), 3, Some('['));
}
