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
use boot_db::ResolvedDiagnosticResult;
use boot_db::resolve_diagnostic;
use boot_eval::VM;
use boot_eval::take_vm_stack;
use std::error::Error;
use std::fmt::Display;
use std::fmt::Formatter;
use std::fmt::Result as FormatResult;
use std::io::Write;
use std::time::Duration;

#[derive(Debug, PartialEq, Eq, Clone)]
pub enum ExecuteTestsError {
  Diagnostic(Box<ResolvedDiagnostic>),
  TestsFailed { failed: usize, total: usize },
}

impl Display for ExecuteTestsError {
  fn fmt(&self, f: &mut Formatter<'_>) -> FormatResult {
    match self {
      Self::Diagnostic(diag) => write!(f, "{diag}"),
      Self::TestsFailed { failed, total } => {
        let noun = if *total == 1 { "test" } else { "tests" };
        write!(f, "{failed} of {total} {noun} failed")
      }
    }
  }
}

impl Error for ExecuteTestsError {}

fn format_duration(duration: Duration) -> String {
  if duration >= Duration::from_secs(1) {
    format!("{:.2}s", duration.as_secs_f64())
  } else {
    format!("{:.2}ms", duration.as_secs_f64() * 1000.0)
  }
}

pub fn execute_file(
  db: &mut Database,
  path: &str,
  content: &str,
  output: &mut (dyn Write + Send),
) -> ResolvedDiagnosticResult<()> {
  let result: DiagnosticResult<()> = (|| {
    shred_file(db, path, content)?;
    resolve_module(db)?;
    analyze_dependencies(db);
    run_statements(db, path, output)?;
    run_main(db, output)?;
    Ok(())
  })();

  if let Err(diagnostic) = result {
    let resolved = resolve_diagnostic(&diagnostic, db);
    rollback_engine_generation(db);
    Err(resolved)
  } else {
    commit_engine_generation(db);
    Ok(())
  }
}

pub fn execute_repl(
  db: &mut Database,
  line: &str,
  output: &mut (dyn Write + Send),
) -> ResolvedDiagnosticResult<()> {
  let result: DiagnosticResult<()> = (|| {
    let module = shred_repl(db, line)?;

    resolve_module(db)?;
    analyze_dependencies(db);

    let functions_map = get_engine_functions_map(db);
    let mut vm = VM::new(&functions_map, Box::new(output));

    if !module.statements.is_empty() {
      let file_id = db
        .files
        .iter()
        .rfind(|f| f.id.0.starts_with("repl:"))
        .map(|f| f.id.clone())
        .expect("REPL file not found after shredding");

      run_statements_on_vm(db, &file_id.0, &mut vm)?;
    }

    let stack = take_vm_stack(&mut vm);

    if !stack.is_empty() {
      write!(vm.stdout_mut(), "[").expect("REPL IO failure");
      for v in stack {
        write!(vm.stdout_mut(), " {v}").expect("REPL IO failure");
      }
      writeln!(vm.stdout_mut(), " ]").expect("REPL IO failure");
    }
    Ok(())
  })();

  if let Err(diagnostic) = result {
    let resolved = resolve_diagnostic(&diagnostic, db);
    rollback_engine_generation(db);
    Err(resolved)
  } else {
    commit_engine_generation(db);
    Ok(())
  }
}

pub fn execute_tests(
  db: &mut Database,
  files: &[(&str, &str)],
  output: &mut (dyn Write + Send),
) -> Result<(), ExecuteTestsError> {
  let result: DiagnosticResult<(usize, usize)> = (|| {
    for (path, content) in files {
      shred_file(db, path, content)?;
    }
    resolve_module(db)?;
    analyze_dependencies(db);
    run_engine_tests_incrementally(db);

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
      writeln!(output, "{status} {} ({duration})", res.id.0)
        .expect("Test output failure");
      if !res.passed {
        write!(output, "{}", res.output).expect("Test output failure");
      }
    }

    Ok((failed, total))
  })();

  match result {
    Err(diagnostic) => {
      let resolved = resolve_diagnostic(&diagnostic, db);
      rollback_engine_generation(db);
      Err(ExecuteTestsError::Diagnostic(Box::new(resolved)))
    }
    Ok((failed, total)) => {
      commit_engine_generation(db);
      if failed > 0 {
        Err(ExecuteTestsError::TestsFailed { failed, total })
      } else {
        Ok(())
      }
    }
  }
}

#[cfg(test)]
#[path = "engine_test.rs"]
mod engine_test;
