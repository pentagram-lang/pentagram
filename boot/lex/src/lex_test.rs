use super::*;
use boot_db::IdentifierToken;
use boot_db::KeywordToken;
use boot_db::LiteralToken;
use boot_db::PunctuationToken;

const TEST_HASH: ContentHash = ContentHash([7; 32]);

#[track_caller]
fn check(input: &str, expected: &[SpannedToken]) {
  let record = lex_source("test.penta", input, TEST_HASH)
    .expect("Failed to lex source");

  let expected_record = TokenStreamRecord {
    file_id: FileId("test.penta".to_string()),
    tokens: expected.to_vec(),
    content_hash: TEST_HASH,
    generation: Generation::NewOnly,
  };

  assert_eq!(record, expected_record, "Failed for input: '{input}'");
}

fn tok(value: Token, start: usize, end: usize) -> SpannedToken {
  SpannedToken::new(value, Span { start, end })
}

fn ident(s: &str) -> Token {
  Token::Identifier(IdentifierToken::Word(s.to_string()))
}

fn integer(i: i64) -> Token {
  Token::Literal(LiteralToken::Integer(i))
}

fn string(s: &str) -> Token {
  Token::Literal(LiteralToken::String(s.to_string()))
}

fn invalid_term() -> Token {
  Token::Trivia(TriviaToken::InvalidTermination)
}

fn unknown(s: &str) -> Token {
  Token::Unknown(s.to_string())
}

fn whitespace() -> Token {
  Token::Trivia(TriviaToken::Whitespace)
}

fn comma() -> Token {
  Token::Punctuation(PunctuationToken::Comma)
}

fn keyword(k: KeywordToken) -> Token {
  Token::Keyword(k)
}

#[test]
fn test_lex_basic_sequence() {
  check(
    "123 'hello' world",
    &[
      tok(integer(123), 0, 3),
      tok(whitespace(), 3, 4),
      tok(string("hello"), 4, 11),
      tok(whitespace(), 11, 12),
      tok(ident("world"), 12, 17),
    ],
  );
}

#[test]
fn test_lex_function_def() {
  check(
    "def foo fn end-fn",
    &[
      tok(keyword(KeywordToken::Def), 0, 3),
      tok(whitespace(), 3, 4),
      tok(ident("foo"), 4, 7),
      tok(whitespace(), 7, 8),
      tok(keyword(KeywordToken::Fn), 8, 10),
      tok(whitespace(), 10, 11),
      tok(keyword(KeywordToken::EndFn), 11, 17),
    ],
  );
}

#[test]
fn test_lex_mixed_values() {
  check(
    "a, 1, 'b'",
    &[
      tok(ident("a"), 0, 1),
      tok(comma(), 1, 2),
      tok(whitespace(), 2, 3),
      tok(integer(1), 3, 4),
      tok(comma(), 4, 5),
      tok(whitespace(), 5, 6),
      tok(string("b"), 6, 9),
    ],
  );
}

#[test]
fn test_lex_termination_word_invalid() {
  check(
    "foo[bar]",
    &[
      tok(ident("foo"), 0, 3),
      tok(invalid_term(), 0, 3),
      tok(unknown("["), 3, 4),
      tok(invalid_term(), 3, 4),
      tok(ident("bar"), 4, 7),
      tok(invalid_term(), 4, 7),
      tok(unknown("]"), 7, 8),
    ],
  );
}

#[test]
fn test_lex_termination_integer_invalid() {
  check(
    "123a",
    &[
      tok(integer(123), 0, 3),
      tok(invalid_term(), 0, 3),
      tok(ident("a"), 3, 4),
    ],
  );
}

#[test]
fn test_lex_termination_string_invalid() {
  check(
    "'foo'bar",
    &[
      tok(string("foo"), 0, 5),
      tok(invalid_term(), 0, 5),
      tok(ident("bar"), 5, 8),
    ],
  );
}

#[test]
fn test_lex_termination_valid_whitespace() {
  check(
    "foo bar",
    &[
      tok(ident("foo"), 0, 3),
      tok(whitespace(), 3, 4),
      tok(ident("bar"), 4, 7),
    ],
  );
}

#[test]
fn test_lex_termination_valid_comma() {
  check(
    "foo,bar",
    &[
      tok(ident("foo"), 0, 3),
      tok(comma(), 3, 4),
      tok(ident("bar"), 4, 7),
    ],
  );
}

#[test]
fn test_lex_termination_valid_eof() {
  check("foo", &[tok(ident("foo"), 0, 3)]);
}

#[test]
fn test_lex_termination_plus_invalid() {
  check(
    "+[",
    &[
      tok(ident("+"), 0, 1),
      tok(invalid_term(), 0, 1),
      tok(unknown("["), 1, 2),
    ],
  );
}

#[test]
fn test_lex_termination_hyphen_invalid() {
  check(
    "-[",
    &[
      tok(ident("-"), 0, 1),
      tok(invalid_term(), 0, 1),
      tok(unknown("["), 1, 2),
    ],
  );
}

#[test]
fn test_lex_termination_comment_invalid() {
  check(
    "-- foo --bar",
    &[
      tok(Token::Trivia(TriviaToken::Comment), 0, 9),
      tok(invalid_term(), 0, 9),
      tok(ident("bar"), 9, 12),
    ],
  );
}
