use crate::file::FileId;
use crate::generation::Generation;
use crate::hash::ContentHash;
use crate::span::Spanned;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Token {
  Keyword(KeywordToken),
  Punctuation(PunctuationToken),
  Literal(LiteralToken),
  Identifier(IdentifierToken),
  Trivia(TriviaToken),
  Unknown(String),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum KeywordToken {
  Def,
  Fn,
  EndFn,
  Test,
  EndTest,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PunctuationToken {
  Comma,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum LiteralToken {
  Integer(i64),
  String(String),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum IdentifierToken {
  Word(String),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TriviaToken {
  Whitespace,
  Comment,
  InvalidTermination,
}

pub type SpannedToken = Spanned<Token>;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TokenStreamRecord {
  pub file_id: FileId,
  pub tokens: Vec<SpannedToken>,
  pub content_hash: ContentHash,
  pub generation: Generation,
}
