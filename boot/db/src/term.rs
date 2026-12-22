use crate::builtin::Builtin;
use crate::function::FunctionId;
use crate::hash::ContentHash;
use crate::span::Spanned;
use crate::span::update_span_hash;
use crate::value::Value;
use blake3::Hasher;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Term {
  Literal(Value),
  Word(String),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ResolvedWord {
  Builtin(Builtin),
  Function(FunctionId),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ResolvedTerm {
  Literal(Value),
  Word(ResolvedWord),
}

pub type SpannedTerm = Spanned<Term>;
pub type SpannedResolvedTerm = Spanned<ResolvedTerm>;

pub fn hash_terms(terms: &[SpannedTerm]) -> ContentHash {
  let mut hasher = Hasher::new();
  for t in terms {
    update_span_hash(&t.span, &mut hasher);
    update_term_hash(&t.value, &mut hasher);
  }
  hasher.finalize().into()
}

fn update_value_hash(value: &Value, hasher: &mut Hasher) {
  match value {
    Value::Integer(i) => {
      hasher.update(&[0]);
      hasher.update(&i.to_le_bytes());
    }
    Value::String(s) => {
      hasher.update(&[1]);
      hasher.update(&s.len().to_le_bytes());
      hasher.update(s.as_bytes());
    }
    Value::Boolean(b) => {
      hasher.update(&[2, u8::from(*b)]);
    }
  }
}

fn update_term_hash(term: &Term, hasher: &mut Hasher) {
  match term {
    Term::Literal(v) => {
      hasher.update(b"lit");
      update_value_hash(v, hasher);
    }
    Term::Word(w) => {
      hasher.update(b"word");
      hasher.update(&w.len().to_le_bytes());
      hasher.update(w.as_bytes());
    }
  }
}

pub fn hash_resolved_terms(terms: &[SpannedResolvedTerm]) -> ContentHash {
  let mut hasher = Hasher::new();
  for t in terms {
    update_span_hash(&t.span, &mut hasher);
    update_resolved_term_hash(&t.value, &mut hasher);
  }
  hasher.finalize().into()
}

fn update_resolved_term_hash(term: &ResolvedTerm, hasher: &mut Hasher) {
  match term {
    ResolvedTerm::Literal(v) => {
      hasher.update(b"lit");
      update_value_hash(v, hasher);
    }
    ResolvedTerm::Word(w) => {
      hasher.update(b"word");
      match w {
        ResolvedWord::Builtin(b) => {
          hasher.update(b"builtin");
          let b_byte = match b {
            Builtin::Add => 1,
            Builtin::Eq => 2,
            Builtin::Say => 3,
            Builtin::Assert => 4,
          };
          hasher.update(&[b_byte]);
        }
        ResolvedWord::Function(id) => {
          hasher.update(b"func");
          hasher.update(&id.0.len().to_le_bytes());
          hasher.update(id.0.as_bytes());
        }
      }
    }
  }
}

#[cfg(test)]
#[path = "term_test.rs"]
mod term_test;
