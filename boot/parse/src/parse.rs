use crate::shred::ParsedModule;
use crate::shred::shred_items;
use crate::token_cursor::TokenCursor;
use crate::top_level::parse_top_level_item;
use boot_db::Diagnostic;
use boot_db::DiagnosticResult;
use boot_db::SpannedToken;
use boot_db::Token;
use boot_db::TokenStreamRecord;
use boot_db::TriviaToken;

const INVALID_TERMINATION_ERROR: &str = "Invalid token termination";

pub fn parse_source(
  path: &str,
  source: &str,
  token_stream: &TokenStreamRecord,
) -> DiagnosticResult<ParsedModule> {
  let mut tokens: Vec<&SpannedToken> =
    Vec::with_capacity(token_stream.tokens.len());
  for token in &token_stream.tokens {
    match token.value {
      Token::Trivia(TriviaToken::Whitespace | TriviaToken::Comment) => {}
      Token::Trivia(TriviaToken::InvalidTermination) => {
        let preceded_by_unknown = tokens.last().is_some_and(|prev| {
          prev.span == token.span
            && matches!(prev.value, Token::Unknown(_))
        });
        if !preceded_by_unknown {
          return Err(Diagnostic {
            file_id: token_stream.file_id.clone(),
            span: token.span,
            error_message: INVALID_TERMINATION_ERROR.to_string(),
          });
        }
      }
      Token::Keyword(_)
      | Token::Punctuation(_)
      | Token::Literal(_)
      | Token::Identifier(_)
      | Token::Unknown(_) => tokens.push(token),
    }
  }

  let mut cursor =
    TokenCursor::new(token_stream.file_id.clone(), source.len(), &tokens);
  let mut items = Vec::new();

  while cursor.head.is_some() {
    items.push(parse_top_level_item(&mut cursor)?);
  }

  Ok(shred_items(path, items))
}

#[cfg(test)]
#[path = "parse_test.rs"]
mod parse_test;
