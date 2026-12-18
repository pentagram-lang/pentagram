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
use boot_db::hash_test_result;
use pretty_assertions::assert_eq;
use std::time::Duration;

fn s<T>(val: T, start: usize, end: usize) -> Spanned<T> {
  Spanned::new(val, Span { start, end })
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

  let main_hash = db.functions[0].content_hash;

  let expected_functions = vec![FunctionRecord {
    id: FunctionId("main".to_string()),
    name: "main".to_string(),
    file_id: FileId("test.penta".to_string()),
    body: vec![
      s(Term::Literal(Value::String("Hello".to_string())), 17, 24),
      s(Term::Word("say".to_string()), 25, 28),
    ],
    content_hash: main_hash,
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

  assert_eq!(
    err,
    ExecuteTestsError::TestsFailed {
      failed: 1,
      total: 1
    }
  );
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

  assert_eq!(
    err,
    ExecuteTestsError::TestsFailed {
      failed: 1,
      total: 1
    }
  );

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

  assert_eq!(
    err,
    ExecuteTestsError::TestsFailed {
      failed: 1,
      total: 2
    }
  );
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

  assert_eq!(
    cached_err,
    ExecuteTestsError::TestsFailed {
      failed: 1,
      total: 2
    }
  );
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

  match err {
    ExecuteTestsError::Diagnostic(diag) => {
      assert_eq!(diag.path, "broken.penta");
      assert_eq!(diag.error_message, "Undefined reference: missing_word");
    }
    ExecuteTestsError::TestsFailed { .. } => {
      panic!("Expected diagnostic error");
    }
  }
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

  assert_eq!(err.error_message, "Undefined reference: unknown");
  assert_eq!(err.path, "test.penta");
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

  let hash_a = db.functions[0].content_hash;

  let failing_script = "def b fn unknown end-fn,";

  output.clear();

  let err =
    execute_file(&mut db, "file2.penta", failing_script, &mut output)
      .expect_err("Second run should have failed");

  assert_eq!(err.error_message, "Undefined reference: unknown");
  assert_eq!(err.path, "file2.penta");

  let expected_functions = vec![FunctionRecord {
    id: FunctionId("a".to_string()),
    name: "a".to_string(),
    file_id: FileId("file1.penta".to_string()),
    body: vec![s(Term::Literal(Value::Integer(1)), 9, 10)],
    content_hash: hash_a,
    generation: Generation::OldOnly,
    index: 0,
  }];

  assert_eq!(db.functions, expected_functions);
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

  assert_eq!(err.path, "repl:1");
  assert_eq!(err.full_source, "def boom fn 1 2 eq assert end-fn");
  assert_eq!(err.error_message, "Assertion failed");
}
