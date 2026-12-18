use boot_db::Builtin;
use boot_db::Diagnostic;
use boot_db::DiagnosticResult;
use boot_db::FileId;
use boot_db::FunctionId;
use boot_db::ResolvedTerm;
use boot_db::ResolvedWord;
use boot_db::Span;
use boot_db::SpannedResolvedTerm;
use boot_db::Value;
use std::collections::HashMap;
use std::collections::hash_map::RandomState;
use std::error::Error;
use std::fmt;
use std::fmt::Display;
use std::fmt::Formatter;
use std::hash::BuildHasher;
use std::io::Error as IoError;
use std::io::Write;
use std::mem;

const MAX_CALL_DEPTH: usize = 256;

#[derive(Debug)]
pub enum EvalError {
  Diagnostic(Box<Diagnostic>),
  Io(IoError),
}

impl Display for EvalError {
  fn fmt(&self, f: &mut Formatter<'_>) -> fmt::Result {
    match self {
      Self::Diagnostic(diag) => write!(f, "{diag}"),
      Self::Io(err) => write!(f, "{err}"),
    }
  }
}

impl Error for EvalError {
  fn source(&self) -> Option<&(dyn Error + 'static)> {
    match self {
      Self::Diagnostic(diag) => Some(diag.as_ref()),
      Self::Io(err) => Some(err),
    }
  }
}

impl From<Diagnostic> for EvalError {
  fn from(diag: Diagnostic) -> Self {
    Self::Diagnostic(Box::new(diag))
  }
}

impl From<IoError> for EvalError {
  fn from(err: IoError) -> Self {
    Self::Io(err)
  }
}

pub struct VM<'a, S = RandomState> {
  stack: Vec<Value>,
  functions:
    &'a HashMap<FunctionId, (FileId, Vec<SpannedResolvedTerm>), S>,
  stdout: Box<dyn Write + Send + 'a>,
}

impl<S: BuildHasher> fmt::Debug for VM<'_, S> {
  fn fmt(&self, f: &mut Formatter<'_>) -> fmt::Result {
    fmt_vm(self, f)
  }
}

fn fmt_vm<S: BuildHasher>(
  vm: &VM<'_, S>,
  f: &mut Formatter<'_>,
) -> fmt::Result {
  f.debug_struct("VM")
    .field("stack", &vm.stack)
    .field("functions", &vm.functions)
    .field("stdout", &"<stdout>")
    .finish()
}

impl<'a, S: BuildHasher> VM<'a, S> {
  pub fn new(
    functions: &'a HashMap<
      FunctionId,
      (FileId, Vec<SpannedResolvedTerm>),
      S,
    >,
    stdout: Box<dyn Write + Send + 'a>,
  ) -> Self {
    Self {
      stack: Vec::new(),
      functions,
      stdout,
    }
  }
}

pub fn eval_vm<S: BuildHasher>(
  vm: &mut VM<'_, S>,
  file_id: &FileId,
  terms: &[SpannedResolvedTerm],
) -> Result<(), EvalError> {
  let functions = vm.functions;
  let mut frames: Vec<(&FileId, &[SpannedResolvedTerm], usize)> =
    vec![(file_id, terms, 0)];

  while let Some((cur_file_id, cur_terms, ip)) = frames.last_mut() {
    let cur_file_id = *cur_file_id;
    let Some(term) = cur_terms.get(*ip) else {
      frames.pop();
      continue;
    };
    *ip += 1;

    let span = term.span;
    match &term.value {
      ResolvedTerm::Literal(v) => vm.stack.push(v.clone()),
      ResolvedTerm::Word(ResolvedWord::Builtin(b)) => {
        exec_vm_builtin(vm, cur_file_id, span, *b)?;
      }
      ResolvedTerm::Word(ResolvedWord::Function(id)) => {
        let Some((func_file_id, body)) = functions.get(id) else {
          return Err(
            Diagnostic {
              file_id: cur_file_id.clone(),
              span,
              error_message: format!(
                "Runtime Error: Function not found: {}",
                id.0
              ),
            }
            .into(),
          );
        };
        if frames.len() > MAX_CALL_DEPTH {
          return Err(
            Diagnostic {
              file_id: cur_file_id.clone(),
              span,
              error_message: format!(
                "Runtime Error: Maximum call depth ({MAX_CALL_DEPTH}) exceeded"
              ),
            }
            .into(),
          );
        }
        frames.push((func_file_id, body, 0));
      }
    }
  }

  Ok(())
}

fn exec_vm_builtin<S: BuildHasher>(
  vm: &mut VM<'_, S>,
  file_id: &FileId,
  span: Span,
  b: Builtin,
) -> Result<(), EvalError> {
  match b {
    Builtin::Add => {
      let b = pop_vm_int(vm, file_id, span)?;
      let a = pop_vm_int(vm, file_id, span)?;
      let sum = a.checked_add(b).ok_or_else(|| Diagnostic {
        file_id: file_id.clone(),
        span,
        error_message: format!(
          "Runtime Error: Integer overflow: {a} + {b}"
        ),
      })?;
      vm.stack.push(Value::Integer(sum));
    }
    Builtin::Eq => {
      let b = pop_vm(vm, file_id, span)?;
      let a = pop_vm(vm, file_id, span)?;
      vm.stack.push(Value::Boolean(a == b));
    }
    Builtin::Say => {
      let v = pop_vm(vm, file_id, span)?;
      writeln!(vm.stdout, "{v}")?;
    }
    Builtin::Assert => {
      let v = pop_vm(vm, file_id, span)?;
      match v {
        Value::Boolean(true) => {}
        Value::Boolean(false) => {
          return Err(
            Diagnostic {
              file_id: file_id.clone(),
              span,
              error_message: "Assertion failed".to_string(),
            }
            .into(),
          );
        }
        _ => {
          return Err(
            Diagnostic {
              file_id: file_id.clone(),
              span,
              error_message: format!(
                "Expected boolean for assert, got {v:?}"
              ),
            }
            .into(),
          );
        }
      }
    }
  }
  Ok(())
}

fn pop_vm<S: BuildHasher>(
  vm: &mut VM<'_, S>,
  file_id: &FileId,
  span: Span,
) -> DiagnosticResult<Value> {
  vm.stack.pop().ok_or_else(|| Diagnostic {
    file_id: file_id.clone(),
    span,
    error_message: "Stack underflow".to_string(),
  })
}

fn pop_vm_int<S: BuildHasher>(
  vm: &mut VM<'_, S>,
  file_id: &FileId,
  span: Span,
) -> DiagnosticResult<i64> {
  let v = pop_vm(vm, file_id, span)?;
  match v {
    Value::Integer(i) => Ok(i),
    _ => Err(Diagnostic {
      file_id: file_id.clone(),
      span,
      error_message: format!("Expected integer, got {v:?}"),
    }),
  }
}

pub fn take_vm_stack<S: BuildHasher>(vm: &mut VM<'_, S>) -> Vec<Value> {
  mem::take(&mut vm.stack)
}

#[cfg(test)]
#[path = "eval_test.rs"]
mod eval_test;
