use boot_db::FileId;
use boot_db::FunctionId;
use boot_db::SpannedResolvedTerm;
use boot_db::TestId;
use boot_eval::EvalError;
use boot_eval::VM;
use boot_eval::eval_vm;
use std::collections::HashMap;
use std::fmt::Write;
use std::time::Duration;
use std::time::Instant;

#[derive(Debug, PartialEq, Eq, Clone)]
pub struct TestRunResult {
  pub test_id: TestId,
  pub passed: bool,
  pub output: String,
  pub duration: Duration,
}

#[derive(Debug)]
pub struct TestInput<'a> {
  pub tests_to_run: &'a [(TestId, FileId, Vec<SpannedResolvedTerm>)],
  pub functions:
    &'a HashMap<FunctionId, (FileId, Vec<SpannedResolvedTerm>)>,
}

pub fn run_tests(input: &TestInput<'_>) -> Vec<TestRunResult> {
  let mut results = Vec::with_capacity(input.tests_to_run.len());

  for (id, file_id, body) in input.tests_to_run {
    let mut output = Vec::new();
    let started = Instant::now();

    let res = {
      let mut vm = VM::new(input.functions, Box::new(&mut output));

      eval_vm(&mut vm, file_id, body)
    };

    let duration = started.elapsed();
    let test_passed = res.is_ok();
    let mut output_str = String::from_utf8_lossy(&output).into_owned();

    match &res {
      Ok(()) => {}
      Err(EvalError::Diagnostic(diag)) => {
        writeln!(output_str, "{diag}")
          .expect("Formatting diagnostic into String is infallible");
      }
      Err(EvalError::Io(err)) => {
        unreachable!(
          "Writing to in-memory Vec<u8> buffer is infallible: {err}"
        );
      }
    }

    results.push(TestRunResult {
      test_id: id.clone(),
      passed: test_passed,
      output: output_str,
      duration,
    });
  }

  results
}

#[cfg(test)]
#[path = "tst_test.rs"]
mod tst_test;
