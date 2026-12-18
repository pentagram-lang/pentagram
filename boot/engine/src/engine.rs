use crate::analyze::analyze_dependencies;
use crate::execute::run_main;
use crate::execute::run_statements;
use crate::execute::run_statements_on_vm;
use crate::generation::commit_engine_generation;
use crate::generation::rollback_engine_generation;
use crate::resolve::resolve_module;
use crate::shred::shred_file;
use crate::shred::shred_repl;
use crate::tst::get_engine_functions_map;
use crate::tst::run_engine_tests_incrementally;
use boot_db::Database;
use boot_db::DiagnosticResult;
use boot_db::ResolvedDiagnostic;
use boot_db::Value;
use boot_db::resolve_diagnostic;
use boot_eval::EvalError;
use boot_eval::VM;
use boot_eval::take_vm_stack;
use std::error::Error;
use std::fmt::Display;
use std::fmt::Formatter;
use std::fmt::Result as FormatResult;
use std::io::Error as IoError;
use std::io::Write;
use std::time::Duration;

#[derive(Debug)]
pub enum ExecuteFileError {
  Diagnostic(Box<ResolvedDiagnostic>),
  Io(IoError),
}

impl Display for ExecuteFileError {
  fn fmt(&self, f: &mut Formatter<'_>) -> FormatResult {
    match self {
      Self::Diagnostic(diag) => write!(f, "{diag}"),
      Self::Io(err) => write!(f, "{err}"),
    }
  }
}

impl Error for ExecuteFileError {
  fn source(&self) -> Option<&(dyn Error + 'static)> {
    match self {
      Self::Diagnostic(diag) => Some(diag.as_ref()),
      Self::Io(err) => Some(err),
    }
  }
}

#[derive(Debug)]
pub enum ExecuteReplError {
  Diagnostic(Box<ResolvedDiagnostic>),
  Io(IoError),
}

impl Display for ExecuteReplError {
  fn fmt(&self, f: &mut Formatter<'_>) -> FormatResult {
    match self {
      Self::Diagnostic(diag) => write!(f, "{diag}"),
      Self::Io(err) => write!(f, "{err}"),
    }
  }
}

impl Error for ExecuteReplError {
  fn source(&self) -> Option<&(dyn Error + 'static)> {
    match self {
      Self::Diagnostic(diag) => Some(diag.as_ref()),
      Self::Io(err) => Some(err),
    }
  }
}

#[derive(Debug)]
pub enum ExecuteTestsError {
  Diagnostic(Box<ResolvedDiagnostic>),
  TestsFailed { failed: usize, total: usize },
  Io(IoError),
}

impl Display for ExecuteTestsError {
  fn fmt(&self, f: &mut Formatter<'_>) -> FormatResult {
    match self {
      Self::Diagnostic(diag) => write!(f, "{diag}"),
      Self::TestsFailed { failed, total } => {
        let noun = if *total == 1 { "test" } else { "tests" };
        write!(f, "{failed} of {total} {noun} failed")
      }
      Self::Io(err) => write!(f, "{err}"),
    }
  }
}

impl Error for ExecuteTestsError {
  fn source(&self) -> Option<&(dyn Error + 'static)> {
    match self {
      Self::Diagnostic(diag) => Some(diag.as_ref()),
      Self::TestsFailed { .. } => None,
      Self::Io(err) => Some(err),
    }
  }
}

fn format_duration(duration: Duration) -> String {
  if duration >= Duration::from_secs(1) {
    format!("{:.2}s", duration.as_secs_f64())
  } else {
    format!("{:.2}ms", duration.as_secs_f64() * 1000.0)
  }
}

fn write_repl_stack(
  output: &mut (dyn Write + Send),
  stack: &[Value],
) -> Result<(), IoError> {
  if !stack.is_empty() {
    write!(output, "[")?;
    for v in stack {
      write!(output, " {v}")?;
    }
    writeln!(output, " ]")?;
  }
  Ok(())
}

pub fn execute_file(
  db: &mut Database,
  path: &str,
  content: &str,
  output: &mut (dyn Write + Send),
) -> Result<(), ExecuteFileError> {
  let result: Result<(), EvalError> = (|| {
    shred_file(db, path, content)?;
    resolve_module(db)?;
    run_statements(db, path, output)?;
    run_main(db, output)?;
    Ok(())
  })();

  match result {
    Ok(()) => {
      commit_engine_generation(db);
      Ok(())
    }
    Err(EvalError::Diagnostic(diagnostic)) => {
      let resolved = resolve_diagnostic(&diagnostic, db);
      rollback_engine_generation(db);
      Err(ExecuteFileError::Diagnostic(Box::new(resolved)))
    }
    Err(EvalError::Io(err)) => {
      rollback_engine_generation(db);
      Err(ExecuteFileError::Io(err))
    }
  }
}

pub fn execute_repl(
  db: &mut Database,
  line: &str,
  output: &mut (dyn Write + Send),
) -> Result<(), ExecuteReplError> {
  let eval_result: Result<Vec<Value>, EvalError> = (|| {
    let module = shred_repl(db, line)?;

    resolve_module(db)?;

    let functions_map = get_engine_functions_map(db);
    let mut vm = VM::new(&functions_map, Box::new(&mut *output));

    if let Some(first_stmt) = module.statements.first() {
      run_statements_on_vm(db, &first_stmt.file_id.0, &mut vm)?;
    }

    Ok(take_vm_stack(&mut vm))
  })();

  let stack = match eval_result {
    Ok(stack) => stack,
    Err(EvalError::Diagnostic(diagnostic)) => {
      let resolved = resolve_diagnostic(&diagnostic, db);
      rollback_engine_generation(db);
      return Err(ExecuteReplError::Diagnostic(Box::new(resolved)));
    }
    Err(EvalError::Io(err)) => {
      rollback_engine_generation(db);
      return Err(ExecuteReplError::Io(err));
    }
  };

  if let Err(err) = write_repl_stack(output, &stack) {
    rollback_engine_generation(db);
    return Err(ExecuteReplError::Io(err));
  }

  commit_engine_generation(db);
  Ok(())
}

pub fn execute_tests(
  db: &mut Database,
  files: &[(&str, &str)],
  output: &mut (dyn Write + Send),
) -> Result<(), ExecuteTestsError> {
  let compile_result: DiagnosticResult<()> = (|| {
    for (path, content) in files {
      shred_file(db, path, content)?;
    }
    resolve_module(db)?;
    analyze_dependencies(db);
    run_engine_tests_incrementally(db);
    Ok(())
  })();

  if let Err(diagnostic) = compile_result {
    let resolved = resolve_diagnostic(&diagnostic, db);
    rollback_engine_generation(db);
    return Err(ExecuteTestsError::Diagnostic(Box::new(resolved)));
  }

  let mut results: Vec<_> = db
    .test_results
    .iter()
    .filter(|r| r.generation.is_new())
    .collect();

  results.sort_by(|a, b| a.id.0.cmp(&b.id.0));

  let total = results.len();
  let mut failed = 0;

  for res in results {
    let status = if res.passed {
      "PASS"
    } else {
      failed += 1;
      "FAIL"
    };
    let duration = format_duration(res.duration);
    let write_result =
      writeln!(output, "{status} {} ({duration})", res.id.0).and_then(
        |()| {
          if res.passed {
            Ok(())
          } else {
            write!(output, "{}", res.output)
          }
        },
      );
    if let Err(err) = write_result {
      rollback_engine_generation(db);
      return Err(ExecuteTestsError::Io(err));
    }
  }

  commit_engine_generation(db);
  if failed > 0 {
    Err(ExecuteTestsError::TestsFailed { failed, total })
  } else {
    Ok(())
  }
}

#[cfg(test)]
#[path = "engine_test.rs"]
mod engine_test;
