use super::*;
use boot_db::FileId;
use boot_db::FunctionId;
use boot_db::FunctionRecord;
use boot_db::Generation;
use boot_db::Span;
use boot_db::Spanned;
use boot_db::Term;
use boot_db::TestId;
use boot_db::TestResultRecord;
use boot_db::Value;
use boot_db::hash_terms;
use boot_db::hash_test_result;
use pretty_assertions::assert_eq;
use std::io::ErrorKind;
use std::time::Duration;

fn s<T>(val: T, start: usize, end: usize) -> Spanned<T> {
  Spanned::new(val, Span { start, end })
}

struct FailingWriter {
  remaining_bytes: usize,
  written: Vec<u8>,
}

impl FailingWriter {
  fn new(remaining_bytes: usize) -> Self {
    Self {
      remaining_bytes,
      written: Vec::new(),
    }
  }
}

impl Write for FailingWriter {
  fn write(&mut self, buf: &[u8]) -> Result<usize, IoError> {
    if buf.is_empty() {
      return Ok(0);
    }
    if self.remaining_bytes == 0 {
      return Err(IoError::new(
        ErrorKind::BrokenPipe,
        "simulated pipe break",
      ));
    }
    let allowed = buf.len().min(self.remaining_bytes);
    self.written.extend_from_slice(&buf[.. allowed]);
    self.remaining_bytes -= allowed;
    Ok(allowed)
  }

  fn flush(&mut self) -> Result<(), IoError> {
    if self.remaining_bytes == 0 {
      return Err(IoError::new(
        ErrorKind::BrokenPipe,
        "simulated pipe break",
      ));
    }
    Ok(())
  }
}

#[track_caller]
fn expect_file_diagnostic(err: ExecuteFileError) -> ResolvedDiagnostic {
  match err {
    ExecuteFileError::Diagnostic(diag) => *diag,
    ExecuteFileError::Io(io_err) => {
      panic!("Expected Diagnostic error, got Io({io_err:?})");
    }
  }
}

#[track_caller]
fn expect_file_io_error(err: ExecuteFileError) -> IoError {
  match err {
    ExecuteFileError::Io(io_err) => io_err,
    ExecuteFileError::Diagnostic(diag) => {
      panic!("Expected Io error, got Diagnostic({diag:?})");
    }
  }
}

#[track_caller]
fn expect_repl_diagnostic(err: ExecuteReplError) -> ResolvedDiagnostic {
  match err {
    ExecuteReplError::Diagnostic(diag) => *diag,
    ExecuteReplError::Io(io_err) => {
      panic!("Expected Diagnostic error, got Io({io_err:?})");
    }
  }
}

#[track_caller]
fn expect_repl_io_error(err: ExecuteReplError) -> IoError {
  match err {
    ExecuteReplError::Io(io_err) => io_err,
    ExecuteReplError::Diagnostic(diag) => {
      panic!("Expected Io error, got Diagnostic({diag:?})");
    }
  }
}

#[track_caller]
fn expect_tests_diagnostic(err: ExecuteTestsError) -> ResolvedDiagnostic {
  match err {
    ExecuteTestsError::Diagnostic(diag) => *diag,
    ExecuteTestsError::TestsFailed { .. } | ExecuteTestsError::Io(_) => {
      panic!("Expected Diagnostic error, got {err:?}");
    }
  }
}

#[track_caller]
fn expect_tests_io_error(err: ExecuteTestsError) -> IoError {
  match err {
    ExecuteTestsError::Io(io_err) => io_err,
    ExecuteTestsError::Diagnostic(_)
    | ExecuteTestsError::TestsFailed { .. } => {
      panic!("Expected Io error, got {err:?}");
    }
  }
}

#[track_caller]
fn assert_tests_failed(
  err: &ExecuteTestsError,
  expected_failed: usize,
  expected_total: usize,
) {
  match err {
    ExecuteTestsError::TestsFailed { failed, total } => {
      assert_eq!((*failed, *total), (expected_failed, expected_total));
    }
    ExecuteTestsError::Diagnostic(diag) => {
      panic!("Expected TestsFailed, got Diagnostic({diag:?})");
    }
    ExecuteTestsError::Io(io_err) => {
      panic!("Expected TestsFailed, got Io({io_err:?})");
    }
  }
}

#[test]
fn test_format_duration() {
  assert_eq!(format_duration(Duration::from_micros(0)), "0.00ms");
  assert_eq!(format_duration(Duration::from_micros(120)), "0.12ms");
  assert_eq!(format_duration(Duration::from_millis(999)), "999.00ms");
  assert_eq!(format_duration(Duration::from_secs(1)), "1.00s");
  assert_eq!(format_duration(Duration::from_millis(1250)), "1.25s");
}

#[test]
fn test_engine_basic_flow() {
  let mut db = Database::default();

  let script = "
    def main fn 'Hello' say end-fn,
    test 'Hello' say end-test,
  ";

  let mut output = Vec::new();

  execute_tests(&mut db, &[("test.penta", script)], &mut output)
    .expect("Run failed");

  let duration = db.test_results[0].duration;
  assert_eq!(
    String::from_utf8(output).unwrap(),
    format!("PASS test.penta.1 ({})\n", format_duration(duration))
  );

  let main_body = vec![
    s(Term::Literal(Value::String("Hello".to_string())), 17, 24),
    s(Term::Word("say".to_string()), 25, 28),
  ];

  let expected_functions = vec![FunctionRecord {
    id: FunctionId("main".to_string()),
    name: "main".to_string(),
    file_id: FileId("test.penta".to_string()),
    body: main_body.clone(),
    content_hash: hash_terms(&main_body),
    generation: Generation::OldOnly,
    index: 0,
  }];

  assert_eq!(db.functions, expected_functions);

  let expected_results = vec![TestResultRecord {
    id: TestId("test.penta.1".to_string()),
    passed: true,
    output: "Hello\n".to_string(),
    duration,
    content_hash: hash_test_result(true, "Hello\n"),
    generation: Generation::OldOnly,
  }];

  assert_eq!(db.test_results, expected_results);
}

#[test]
fn test_engine_incremental_no_change() {
  let mut db = Database::default();

  let script = "
    def inc fn 1 + end-fn,
    test 1 inc 2 eq assert end-test,
  ";

  let mut output = Vec::new();

  execute_tests(&mut db, &[("test.penta", script)], &mut output)
    .expect("Run 1 failed");

  let run1_duration = db.test_results[0].duration;
  assert_eq!(
    String::from_utf8(output.clone()).unwrap(),
    format!("PASS test.penta.1 ({})\n", format_duration(run1_duration))
  );

  let cached_duration = Duration::from_micros(420);
  db.test_results[0].output = "TAINTED".to_string();
  db.test_results[0].duration = cached_duration;
  db.test_results[0].content_hash = hash_test_result(true, "TAINTED");
  db.test_results[0].generation = Generation::OldOnly;

  output.clear();

  execute_tests(&mut db, &[("test.penta", script)], &mut output)
    .expect("Run 2 failed");

  assert_eq!(
    String::from_utf8(output).unwrap(),
    "PASS test.penta.1 (0.42ms)\n"
  );

  let expected_results = vec![TestResultRecord {
    id: TestId("test.penta.1".to_string()),
    passed: true,
    output: "TAINTED".to_string(),
    duration: cached_duration,
    content_hash: hash_test_result(true, "TAINTED"),
    generation: Generation::OldOnly,
  }];

  assert_eq!(db.test_results, expected_results);
}

#[test]
fn test_engine_incremental_change_dependency() {
  let mut db = Database::default();

  let v1_script = "
    def val fn 1 end-fn,
    test val 1 eq assert end-test,
  ";

  let mut output = Vec::new();

  execute_tests(&mut db, &[("test.penta", v1_script)], &mut output)
    .expect("Run 1 failed");

  let run1_duration = db.test_results[0].duration;
  assert_eq!(
    String::from_utf8(output.clone()).unwrap(),
    format!("PASS test.penta.1 ({})\n", format_duration(run1_duration))
  );

  db.test_results[0].output = "TAINTED".to_string();
  db.test_results[0].content_hash = hash_test_result(true, "TAINTED");
  db.test_results[0].generation = Generation::OldOnly;

  let v2_script = "
    def val fn 2 end-fn,
    test val 1 eq assert end-test,
  ";

  output.clear();

  let err =
    execute_tests(&mut db, &[("test.penta", v2_script)], &mut output)
      .expect_err("Run 2 should have failed");

  assert_tests_failed(&err, 1, 1);
  assert_eq!(err.to_string(), "1 of 1 test failed");

  let run2_duration = db.test_results[0].duration;
  assert_eq!(
    String::from_utf8(output).unwrap(),
    format!(
      "FAIL test.penta.1 ({})\nError in test.penta at 44..50: Assertion failed\n",
      format_duration(run2_duration)
    )
  );

  let expected_results = vec![TestResultRecord {
    id: TestId("test.penta.1".to_string()),
    passed: false,
    output: "Error in test.penta at 44..50: Assertion failed\n"
      .to_string(),
    duration: run2_duration,
    content_hash: hash_test_result(
      false,
      "Error in test.penta at 44..50: Assertion failed\n",
    ),
    generation: Generation::OldOnly,
  }];

  assert_eq!(db.test_results, expected_results);
}

#[test]
fn test_engine_incremental_transitive_change() {
  let mut db = Database::default();

  let v1_script = "
    def a fn 1 end-fn,
    def b fn a end-fn,
    test b 1 eq assert end-test,
  ";

  let mut output = Vec::new();

  execute_tests(&mut db, &[("test.penta", v1_script)], &mut output)
    .expect("Run 1 failed");

  let run1_duration = db.test_results[0].duration;
  assert_eq!(
    String::from_utf8(output.clone()).unwrap(),
    format!("PASS test.penta.2 ({})\n", format_duration(run1_duration))
  );

  db.test_results[0].output = "TAINTED".to_string();
  db.test_results[0].content_hash = hash_test_result(true, "TAINTED");
  db.test_results[0].generation = Generation::OldOnly;

  let v2_script = "
    def a fn 2 end-fn,
    def b fn a end-fn,
    test b 1 eq assert end-test,
  ";

  output.clear();

  let err =
    execute_tests(&mut db, &[("test.penta", v2_script)], &mut output)
      .expect_err("Run 2 should have failed");

  assert_tests_failed(&err, 1, 1);

  let run2_duration = db.test_results[0].duration;
  assert_eq!(
    String::from_utf8(output).unwrap(),
    format!(
      "FAIL test.penta.2 ({})\nError in test.penta at 63..69: Assertion failed\n",
      format_duration(run2_duration)
    )
  );

  let expected_results = vec![TestResultRecord {
    id: TestId("test.penta.2".to_string()),
    passed: false,
    output: "Error in test.penta at 63..69: Assertion failed\n"
      .to_string(),
    duration: run2_duration,
    content_hash: hash_test_result(
      false,
      "Error in test.penta at 63..69: Assertion failed\n",
    ),
    generation: Generation::OldOnly,
  }];

  assert_eq!(db.test_results, expected_results);
}

#[test]
fn test_execute_tests_failure_persists_on_cached_rerun() {
  let mut db = Database::default();

  let script = "
    test 1 1 eq assert end-test,
    test 1 2 eq assert end-test,
  ";

  let mut output = Vec::new();
  let err =
    execute_tests(&mut db, &[("suite.penta", script)], &mut output)
      .expect_err("Mixed suite should fail");

  assert_tests_failed(&err, 1, 2);
  assert_eq!(err.to_string(), "1 of 2 tests failed");

  let mut sorted = db.test_results.clone();
  sorted.sort_by(|a, b| a.id.0.cmp(&b.id.0));
  let expected_out = format!(
    "PASS suite.penta.0 ({})\nFAIL suite.penta.1 ({})\nError in suite.penta at 50..56: Assertion failed\n",
    format_duration(sorted[0].duration),
    format_duration(sorted[1].duration),
  );
  assert_eq!(String::from_utf8(output.clone()).unwrap(), expected_out);

  output.clear();
  let cached_err =
    execute_tests(&mut db, &[("suite.penta", script)], &mut output)
      .expect_err("Cached rerun of failing suite should still fail");

  assert_tests_failed(&cached_err, 1, 2);
  assert_eq!(String::from_utf8(output).unwrap(), expected_out);
}

#[test]
fn test_execute_tests_diagnostic_rolls_back() {
  let mut db = Database::default();
  let mut output = Vec::new();

  let err = execute_tests(
    &mut db,
    &[("broken.penta", "test missing_word end-test,")],
    &mut output,
  )
  .expect_err("Undefined reference should fail");

  assert_eq!(
    err.to_string(),
    "broken.penta:1:6: Undefined reference: missing_word\n  test missing_word end-test,\n       ^"
  );
  assert_eq!(
    expect_tests_diagnostic(err),
    ResolvedDiagnostic {
      path: "broken.penta".to_string(),
      full_source: "test missing_word end-test,".to_string(),
      span: Span { start: 5, end: 17 },
      error_message: "Undefined reference: missing_word".to_string(),
    }
  );
  assert_eq!(String::from_utf8(output).unwrap(), "");
  assert_eq!(db, Database::default());
}

#[test]
fn test_engine_resolve_error() {
  let mut db = Database::default();

  let script = "
    def main fn unknown end-fn,
  ";

  let mut output = Vec::new();

  let err = execute_file(&mut db, "test.penta", script, &mut output)
    .expect_err("Should have failed");

  assert_eq!(
    expect_file_diagnostic(err),
    ResolvedDiagnostic {
      path: "test.penta".to_string(),
      full_source: script.to_string(),
      span: Span { start: 17, end: 24 },
      error_message: "Undefined reference: unknown".to_string(),
    }
  );
  assert_eq!(String::from_utf8(output).unwrap(), "");
  assert_eq!(db, Database::default());
}

#[test]
fn test_engine_rollback() {
  let mut db = Database::default();

  let first_script = "def a fn 1 end-fn,";

  let mut output = Vec::new();

  execute_file(&mut db, "file1.penta", first_script, &mut output)
    .expect("First run failed");
  let mut expected_db = Database::default();
  execute_file(
    &mut expected_db,
    "file1.penta",
    first_script,
    &mut Vec::new(),
  )
  .expect("Expected DB run failed");

  let failing_script = "def b fn unknown end-fn,";

  output.clear();

  let err =
    execute_file(&mut db, "file2.penta", failing_script, &mut output)
      .expect_err("Second run should have failed");

  assert_eq!(
    expect_file_diagnostic(err),
    ResolvedDiagnostic {
      path: "file2.penta".to_string(),
      full_source: failing_script.to_string(),
      span: Span { start: 9, end: 16 },
      error_message: "Undefined reference: unknown".to_string(),
    }
  );

  let body_a = vec![s(Term::Literal(Value::Integer(1)), 9, 10)];
  let expected_functions = vec![FunctionRecord {
    id: FunctionId("a".to_string()),
    name: "a".to_string(),
    file_id: FileId("file1.penta".to_string()),
    body: body_a.clone(),
    content_hash: hash_terms(&body_a),
    generation: Generation::OldOnly,
    index: 0,
  }];

  assert_eq!(db.functions, expected_functions);
  assert_eq!(db, expected_db);
}

#[test]
fn test_engine_repl_error_in_previous_input() {
  let mut db = Database::default();
  let mut output = Vec::new();

  execute_repl(&mut db, "def boom fn 1 2 eq assert end-fn", &mut output)
    .expect("REPL 1 failed");

  output.clear();

  let err = execute_repl(&mut db, "boom", &mut output)
    .expect_err("REPL 2 should have failed");

  assert_eq!(
    expect_repl_diagnostic(err),
    ResolvedDiagnostic {
      path: "repl:1".to_string(),
      full_source: "def boom fn 1 2 eq assert end-fn".to_string(),
      span: Span { start: 19, end: 25 },
      error_message: "Assertion failed".to_string(),
    }
  );
}

#[test]
fn test_execute_repl_io_error_returns_err_and_rolls_back() {
  let mut db = Database::default();
  execute_repl(&mut db, "def base fn 40 end-fn", &mut Vec::new())
    .expect("REPL setup failed");
  let mut expected_db = Database::default();
  execute_repl(&mut expected_db, "def base fn 40 end-fn", &mut Vec::new())
    .expect("Expected DB setup failed");

  let mut zero_writer = FailingWriter::new(0);
  let err = execute_repl(
    &mut db,
    "def next fn 2 end-fn, base next +",
    &mut zero_writer,
  )
  .expect_err("Failing writer should return Err without panicking");

  let io_err = expect_repl_io_error(err);
  assert_eq!(io_err.kind(), ErrorKind::BrokenPipe);
  assert_eq!(io_err.to_string(), "simulated pipe break");
  assert_eq!(db, expected_db);

  let mut partial_writer = FailingWriter::new(4);
  let partial_err = execute_repl(
    &mut db,
    "def next fn 2 end-fn, base next +",
    &mut partial_writer,
  )
  .expect_err("Mid-stack write failure should return Err");

  assert_eq!(partial_err.to_string(), "simulated pipe break");
  let partial_io = expect_repl_io_error(partial_err);
  assert_eq!(partial_io.kind(), ErrorKind::BrokenPipe);
  assert_eq!(partial_writer.written, b"[ 42");
  assert_eq!(db, expected_db);
}

#[test]
fn test_execute_tests_io_error_returns_err_and_rolls_back() {
  let mut db = Database::default();
  execute_tests(
    &mut db,
    &[("base.penta", "test 1 1 eq assert end-test,")],
    &mut Vec::new(),
  )
  .expect("Baseline test run failed");
  let mut expected_db = Database::default();
  execute_tests(
    &mut expected_db,
    &[("base.penta", "test 1 1 eq assert end-test,")],
    &mut Vec::new(),
  )
  .expect("Expected DB baseline run failed");
  expected_db.test_results[0].duration = db.test_results[0].duration;

  let mut status_fail_writer = FailingWriter::new(0);
  let err = execute_tests(
    &mut db,
    &[
      ("base.penta", "test 1 1 eq assert end-test,"),
      ("extra.penta", "test 2 2 eq assert end-test,"),
    ],
    &mut status_fail_writer,
  )
  .expect_err("Status write failure should return Err without panicking");

  assert_eq!(err.to_string(), "simulated pipe break");
  let io_err = expect_tests_io_error(err);
  assert_eq!(io_err.kind(), ErrorKind::BrokenPipe);
  assert_eq!(db, expected_db);

  let mut body_fail_writer = FailingWriter::new(35);
  let body_err = execute_tests(
    &mut db,
    &[("fail.penta", "test 1 2 eq assert end-test,")],
    &mut body_fail_writer,
  )
  .expect_err("Failure output write failure should return Err");

  let body_io = expect_tests_io_error(body_err);
  assert_eq!(body_io.kind(), ErrorKind::BrokenPipe);
  assert_eq!(body_io.to_string(), "simulated pipe break");
  assert_eq!(db, expected_db);
}

#[test]
fn test_execute_file_followed_by_execute_tests_runs_failing_test() {
  let mut db = Database::default();
  let script = "test 1 2 eq assert end-test,";

  let mut file_output = Vec::new();
  execute_file(&mut db, "suite.penta", script, &mut file_output)
    .expect("execute_file should succeed for file without main");
  assert_eq!(file_output, Vec::<u8>::new());
  assert_eq!(db.test_dependencies, Vec::new());

  let mut test_output = Vec::new();
  let err =
    execute_tests(&mut db, &[("suite.penta", script)], &mut test_output)
      .expect_err("Failing test must execute and fail after execute_file");

  assert_tests_failed(&err, 1, 1);
  let duration = db.test_results[0].duration;
  assert_eq!(
    String::from_utf8(test_output).unwrap(),
    format!(
      "FAIL suite.penta.0 ({})\nError in suite.penta at 12..18: Assertion failed\n",
      format_duration(duration)
    )
  );
}

#[test]
fn test_execute_tests_rerun_same_hash_io_failure_preserves_prior_duration()
{
  let baseline_script =
    "def val fn 1 end-fn, test val 1 eq assert end-test,";
  let prior_duration = Duration::from_secs(42);

  let mut db = Database::default();
  execute_tests(
    &mut db,
    &[("base.penta", baseline_script)],
    &mut Vec::new(),
  )
  .expect("Baseline test run failed");
  db.test_results[0].duration = prior_duration;

  let mut expected_db = Database::default();
  execute_tests(
    &mut expected_db,
    &[("base.penta", baseline_script)],
    &mut Vec::new(),
  )
  .expect("Expected DB baseline run failed");
  expected_db.test_results[0].duration = prior_duration;

  let changed_script =
    "def val fn 1 0 + end-fn, test val 1 eq assert end-test,";
  let mut failing_writer = FailingWriter::new(0);
  let err = execute_tests(
    &mut db,
    &[("base.penta", changed_script)],
    &mut failing_writer,
  )
  .expect_err("Write failure must return Err and roll back");

  let io_err = expect_tests_io_error(err);
  assert_eq!(io_err.kind(), ErrorKind::BrokenPipe);
  assert_eq!(io_err.to_string(), "simulated pipe break");
  assert_eq!(db, expected_db);
}

#[test]
fn test_execute_repl_and_file_say_io_error_return_io_and_roll_back() {
  let mut db = Database::default();
  execute_repl(&mut db, "def base fn 40 end-fn", &mut Vec::new())
    .expect("REPL setup failed");
  let mut expected_db = Database::default();
  execute_repl(&mut expected_db, "def base fn 40 end-fn", &mut Vec::new())
    .expect("Expected DB setup failed");

  let mut repl_writer = FailingWriter::new(0);
  let repl_err = execute_repl(
    &mut db,
    "def next fn 2 end-fn, 'hello' say",
    &mut repl_writer,
  )
  .expect_err("say against FailingWriter must fail with Io error");

  let repl_io = expect_repl_io_error(repl_err);
  assert_eq!(repl_io.kind(), ErrorKind::BrokenPipe);
  assert_eq!(repl_io.to_string(), "simulated pipe break");
  assert_eq!(db, expected_db);

  let mut file_db = Database::default();
  let mut file_writer = FailingWriter::new(0);
  let file_err = execute_file(
    &mut file_db,
    "say.penta",
    "'hello' say,",
    &mut file_writer,
  )
  .expect_err("execute_file say against FailingWriter must fail with Io");

  let file_io = expect_file_io_error(file_err);
  assert_eq!(file_io.kind(), ErrorKind::BrokenPipe);
  assert_eq!(file_io.to_string(), "simulated pipe break");
  assert_eq!(file_db, Database::default());
}

#[test]
fn test_engine_content_hash_invariants() {
  let file_id = FileId("invariants.penta".to_string());
  let v1 =
    "def a fn 1 end-fn, def b fn 2 end-fn, test b 2 eq assert end-test,";
  let mut db1 = Database::default();
  let mut db2 = Database::default();

  execute_tests(&mut db1, &[("invariants.penta", v1)], &mut Vec::new())
    .expect("Run 1 failed");
  execute_tests(&mut db2, &[("invariants.penta", v1)], &mut Vec::new())
    .expect("Independent run failed");

  let body_a = vec![s(Term::Literal(Value::Integer(1)), 9, 10)];
  let body_b1 = vec![s(Term::Literal(Value::Integer(2)), 28, 29)];
  let expected_functions_1 = vec![
    FunctionRecord {
      id: FunctionId("a".to_string()),
      name: "a".to_string(),
      file_id: file_id.clone(),
      body: body_a.clone(),
      content_hash: hash_terms(&body_a),
      generation: Generation::OldOnly,
      index: 0,
    },
    FunctionRecord {
      id: FunctionId("b".to_string()),
      name: "b".to_string(),
      file_id: file_id.clone(),
      body: body_b1.clone(),
      content_hash: hash_terms(&body_b1),
      generation: Generation::OldOnly,
      index: 0,
    },
  ];
  let expected_results_1 = vec![TestResultRecord {
    id: TestId("invariants.penta.2".to_string()),
    passed: true,
    output: String::new(),
    duration: db1.test_results[0].duration,
    content_hash: hash_test_result(true, ""),
    generation: Generation::OldOnly,
  }];

  assert_eq!(db1.functions, expected_functions_1);
  assert_eq!(db2.functions, expected_functions_1);
  assert_eq!(db1.test_results, expected_results_1);
  assert_eq!(
    db2.test_results,
    vec![TestResultRecord {
      duration: db2.test_results[0].duration,
      ..expected_results_1[0].clone()
    }]
  );

  let v2 =
    "def a fn 1 end-fn, def b fn 3 end-fn, test b 2 eq assert end-test,";
  let err =
    execute_tests(&mut db1, &[("invariants.penta", v2)], &mut Vec::new())
      .expect_err("Changed dependency should fail test");
  assert_tests_failed(&err, 1, 1);

  let body_b2 = vec![s(Term::Literal(Value::Integer(3)), 28, 29)];
  let expected_functions_2 = vec![
    FunctionRecord {
      id: FunctionId("a".to_string()),
      name: "a".to_string(),
      file_id: file_id.clone(),
      body: body_a.clone(),
      content_hash: hash_terms(&body_a),
      generation: Generation::OldOnly,
      index: 0,
    },
    FunctionRecord {
      id: FunctionId("b".to_string()),
      name: "b".to_string(),
      file_id,
      body: body_b2.clone(),
      content_hash: hash_terms(&body_b2),
      generation: Generation::OldOnly,
      index: 0,
    },
  ];
  let fail_output =
    "Error in invariants.penta at 50..56: Assertion failed\n";
  let expected_results_2 = vec![TestResultRecord {
    id: TestId("invariants.penta.2".to_string()),
    passed: false,
    output: fail_output.to_string(),
    duration: db1.test_results[0].duration,
    content_hash: hash_test_result(false, fail_output),
    generation: Generation::OldOnly,
  }];

  assert_eq!(db1.functions, expected_functions_2);
  assert_eq!(db1.test_results, expected_results_2);
}
