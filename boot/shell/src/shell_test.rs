use super::*;
use std::env::temp_dir;
use std::fs::create_dir_all;
use std::fs::remove_dir_all;
use std::fs::write;
use std::io::Cursor;
use std::io::Error as IoError;
use std::io::ErrorKind;
use std::process::id as process_id;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

static NEXT_TEMP_ID: AtomicU64 = AtomicU64::new(0);

struct TempDir {
  path: PathBuf,
}

impl TempDir {
  fn new(prefix: &str) -> Self {
    let shm = Path::new("/dev/shm");
    let base = if shm.is_dir() {
      shm.to_path_buf()
    } else {
      temp_dir()
    };
    let nanos = SystemTime::now()
      .duration_since(UNIX_EPOCH)
      .expect("System clock before epoch")
      .as_nanos();
    let seq = NEXT_TEMP_ID.fetch_add(1, Ordering::Relaxed);
    let pid = process_id();
    let path = base.join(format!("{prefix}-{pid}-{nanos}-{seq}"));
    create_dir_all(&path).expect("Create temp dir");
    Self { path }
  }
}

impl Drop for TempDir {
  fn drop(&mut self) {
    if remove_dir_all(&self.path).is_err() {}
  }
}

#[test]
fn test_repl_step_basic() {
  let mut db = Database::default();
  let mut output = Vec::new();

  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "def foo fn 42 end-fn, foo", &mut cursor)
      .expect("Step failed");
  }

  let out_str = String::from_utf8(output).expect("Invalid UTF-8");
  assert_eq!(out_str, "[ 42 ]\n");

  let mut output2 = Vec::new();
  {
    let mut cursor = Cursor::new(&mut output2);
    step_repl(&mut db, "foo 1 +", &mut cursor).expect("Step failed");
  }

  let out_str2 = String::from_utf8(output2).expect("Invalid UTF-8");
  assert_eq!(out_str2, "[ 43 ]\n");
}

#[test]
fn test_repl_step_redefine() {
  let mut db = Database::default();
  let mut output = Vec::new();

  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "def foo fn 42 end-fn, foo", &mut cursor)
      .expect("Step 1 failed");
  }
  assert_eq!(String::from_utf8(output.clone()).unwrap(), "[ 42 ]\n");

  output.clear();
  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "def foo fn 100 end-fn, foo", &mut cursor)
      .expect("Step 2 failed");
  }
  assert_eq!(String::from_utf8(output.clone()).unwrap(), "[ 100 ]\n");

  output.clear();
  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "foo", &mut cursor).expect("Step 3 failed");
  }
  assert_eq!(String::from_utf8(output.clone()).unwrap(), "[ 100 ]\n");
}

#[test]
fn test_repl_syntax_error() {
  let mut db = Database::default();
  let mut output = Vec::new();

  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "def f 2 end-fn,", &mut cursor)
      .expect("Step failed");
  }

  let out_str = String::from_utf8(output).expect("Invalid UTF-8");
  assert_eq!(
    out_str,
    "Error: expected 'fn'\n  def f 2 end-fn,\n        ^\n"
  );
}

#[test]
fn test_repl_step_error() {
  let mut db = Database::default();
  let mut output = Vec::new();

  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "unknown_word", &mut cursor).expect("Step failed");
  }

  let out_str = String::from_utf8(output).expect("Invalid UTF-8");
  assert_eq!(
    out_str,
    "Error: Undefined reference: unknown_word\n  unknown_word\n  ^\n"
  );
}

#[test]
fn test_repl_error_previous_input() {
  let mut db = Database::default();
  let mut output = Vec::new();

  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "def boom fn 1 2 eq assert end-fn", &mut cursor)
      .expect("Step 1 failed");
  }

  output.clear();

  {
    let mut cursor = Cursor::new(&mut output);
    step_repl(&mut db, "boom", &mut cursor).expect("Step 2 failed");
  }

  let out_str = String::from_utf8(output).expect("Invalid UTF-8");

  assert_eq!(
    out_str,
    "Error: Assertion failed\n  In repl:1:\n  def boom fn 1 2 eq assert end-fn\n                     ^\n"
  );
}

struct FailingWriter;

impl Write for FailingWriter {
  fn write(&mut self, _buf: &[u8]) -> Result<usize, IoError> {
    Err(IoError::new(ErrorKind::BrokenPipe, "stdout closed"))
  }

  fn flush(&mut self) -> Result<(), IoError> {
    Err(IoError::new(ErrorKind::BrokenPipe, "stdout closed"))
  }
}

#[test]
fn test_repl_readline_error_propagates_err() {
  let mut db = Database::default();
  let mut output = Vec::new();
  let mut history = Vec::new();

  let err = handle_repl_event(
    &mut db,
    Err(ReadlineError::IO(IoError::new(
      ErrorKind::BrokenPipe,
      "tty read failed",
    ))),
    &mut output,
    |entry| history.push(entry),
  )
  .expect_err("Readline error must propagate as Err");

  let io_err = err
    .downcast_ref::<ReadlineError>()
    .expect("Expected wrapped ReadlineError");
  assert!(matches!(
    io_err,
    ReadlineError::IO(inner)
      if inner.kind() == ErrorKind::BrokenPipe
        && inner.to_string() == "tty read failed"
  ));
  assert_eq!(output, Vec::<u8>::new());
  assert_eq!(history, Vec::<String>::new());
  assert_eq!(db, Database::default());
}

#[test]
fn test_repl_event_lifecycle_and_io_failure() {
  let mut db = Database::default();
  let mut output = Vec::new();
  let mut history = Vec::new();

  let blank = handle_repl_event(
    &mut db,
    Ok(ReadlineEvent::Line("   ".to_string())),
    &mut output,
    |entry| history.push(entry),
  )
  .expect("Blank line should succeed");
  assert_eq!(blank, ReplControl::Continue);
  assert_eq!(history, Vec::<String>::new());
  assert_eq!(output, Vec::<u8>::new());

  let eval = handle_repl_event(
    &mut db,
    Ok(ReadlineEvent::Line("  20 22 +  ".to_string())),
    &mut output,
    |entry| history.push(entry),
  )
  .expect("Line evaluation should succeed");
  assert_eq!(eval, ReplControl::Continue);
  assert_eq!(history, vec!["20 22 +".to_string()]);
  assert_eq!(String::from_utf8(output.clone()).unwrap(), "[ 42 ]\n");

  let mut failing_stdout = FailingWriter;
  let write_err = handle_repl_event(
    &mut db,
    Ok(ReadlineEvent::Line("1".to_string())),
    &mut failing_stdout,
    |entry| history.push(entry),
  )
  .expect_err("Broken stdout must return Err");
  assert_eq!(write_err.to_string(), "stdout closed");

  let eof = handle_repl_event(
    &mut db,
    Ok(ReadlineEvent::Eof),
    &mut output,
    |entry| history.push(entry),
  )
  .expect("EOF should exit cleanly");
  assert_eq!(eof, ReplControl::Exit);

  let interrupted = handle_repl_event(
    &mut db,
    Ok(ReadlineEvent::Interrupted),
    &mut output,
    |entry| history.push(entry),
  )
  .expect("Interrupt should exit cleanly");
  assert_eq!(interrupted, ReplControl::Exit);
}

#[track_caller]
fn assert_valid_duration_token(token: &str) {
  let inner = token
    .strip_prefix('(')
    .and_then(|s| s.strip_suffix(')'))
    .expect("Expected parenthesized duration token");
  let num = inner
    .strip_suffix("ms")
    .or_else(|| inner.strip_suffix('s'))
    .expect("Expected ms or s duration suffix");
  let (whole, frac) = num
    .split_once('.')
    .expect("Expected decimal duration value");
  assert!(
    !whole.is_empty() && whole.bytes().all(|b| b.is_ascii_digit()),
    "Invalid duration integer part: {token}"
  );
  assert_eq!(frac.len(), 2, "Expected 2 decimal places: {token}");
  assert!(
    frac.bytes().all(|b| b.is_ascii_digit()),
    "Invalid duration fractional part: {token}"
  );
}

#[track_caller]
fn assert_status_line(line: &str, expected_prefix: &str) {
  let rest = line
    .strip_prefix(expected_prefix)
    .and_then(|s| s.strip_prefix(' '))
    .unwrap_or_else(|| {
      panic!(
        "Expected line starting with '{expected_prefix} ', got: {line}"
      )
    });
  assert_valid_duration_token(rest);
}

#[tokio::test]
async fn test_run_harness_directory_cross_file() {
  let dir = TempDir::new("pentagram-shell-cross");
  let math_path = dir.path.join("math.penta");
  let test_path = dir.path.join("math.test.penta");

  write(&math_path, "def add fn\n  +\nend-fn,\n")
    .expect("Write math.penta");
  write(&test_path, "test\n  1 1 add 2 eq assert\nend-test,\n")
    .expect("Write math.test.penta");

  let mut db = Database::default();
  let mut output = Vec::new();
  run_harness(&mut db, &dir.path, &mut output)
    .await
    .expect("Harness failed");

  let out_str = String::from_utf8(output).expect("Invalid UTF-8");
  let lines: Vec<&str> = out_str.lines().collect();
  assert_eq!(lines.len(), 1);
  assert_status_line(lines[0], &format!("PASS {}.0", test_path.display()));
}

#[tokio::test]
async fn test_run_harness_directory_no_duplicate_pass() {
  let dir = TempDir::new("pentagram-shell-batch");
  let first_path = dir.path.join("a.test.penta");
  let second_path = dir.path.join("b.test.penta");

  write(&first_path, "test\n  1 1 eq assert\nend-test,\n")
    .expect("Write a.test.penta");
  write(&second_path, "test\n  2 2 eq assert\nend-test,\n")
    .expect("Write b.test.penta");

  let mut db = Database::default();
  let mut output = Vec::new();
  run_harness(&mut db, &dir.path, &mut output)
    .await
    .expect("Harness failed");

  let out_str = String::from_utf8(output).expect("Invalid UTF-8");
  let lines: Vec<&str> = out_str.lines().collect();
  assert_eq!(lines.len(), 2);
  assert_status_line(
    lines[0],
    &format!("PASS {}.0", first_path.display()),
  );
  assert_status_line(
    lines[1],
    &format!("PASS {}.0", second_path.display()),
  );
}

#[tokio::test]
async fn test_run_harness_directory_empty() {
  let dir = TempDir::new("pentagram-shell-empty");
  create_dir_all(dir.path.join("nested")).expect("Create nested dir");
  write(dir.path.join("nested").join("README.md"), "# Empty\n")
    .expect("Write non-penta file");

  let mut db = Database::default();
  let mut output = Vec::new();
  let err = run_harness(&mut db, &dir.path, &mut output)
    .await
    .expect_err("Empty directory should fail");

  assert_eq!(
    err.to_string(),
    format!("No .penta files found in {}", dir.path.display())
  );
  assert!(output.is_empty());
}

#[tokio::test]
async fn test_run_harness_directory_recursive_discovery() {
  let dir = TempDir::new("pentagram-shell-recursive");
  let sub_dir = dir.path.join("sub");
  let deep_dir = sub_dir.join("deep");
  create_dir_all(&deep_dir).expect("Create nested dirs");

  let lib_path = sub_dir.join("lib.penta");
  let deep_test_path = deep_dir.join("deep.test.penta");
  let top_test_path = dir.path.join("top.test.penta");
  let ignored_path = sub_dir.join("notes.txt");

  write(&lib_path, "def inc2 fn\n  2 +\nend-fn,\n")
    .expect("Write lib.penta");
  write(&deep_test_path, "test\n  3 inc2 5 eq assert\nend-test,\n")
    .expect("Write deep.test.penta");
  write(&top_test_path, "test\n  4 inc2 6 eq assert\nend-test,\n")
    .expect("Write top.test.penta");
  write(&ignored_path, "not pentagram source\n").expect("Write notes.txt");

  let mut db = Database::default();
  let mut output = Vec::new();
  run_harness(&mut db, &dir.path, &mut output)
    .await
    .expect("Recursive harness failed");

  let out_str = String::from_utf8(output).expect("Invalid UTF-8");
  let lines: Vec<&str> = out_str.lines().collect();
  assert_eq!(lines.len(), 2);
  assert_status_line(
    lines[0],
    &format!("PASS {}.0", deep_test_path.display()),
  );
  assert_status_line(
    lines[1],
    &format!("PASS {}.0", top_test_path.display()),
  );
}

#[tokio::test]
async fn test_run_harness_failing_test_returns_err() {
  let dir = TempDir::new("pentagram-shell-fail");
  let test_path = dir.path.join("fail.test.penta");
  write(&test_path, "test\n  1 2 eq assert\nend-test,\n")
    .expect("Write fail.test.penta");

  let mut db = Database::default();
  let mut output = Vec::new();
  let err = run_harness(&mut db, &dir.path, &mut output)
    .await
    .expect_err("Failing directory run should return Err");

  assert_eq!(err.to_string(), "1 of 1 test failed");
  let out_str = String::from_utf8(output).expect("Invalid UTF-8");
  let lines: Vec<&str> = out_str.lines().collect();
  assert_eq!(lines.len(), 2);
  assert_status_line(lines[0], &format!("FAIL {}.0", test_path.display()));
  assert_eq!(
    lines[1],
    format!(
      "Error in {} at 14..20: Assertion failed",
      test_path.display()
    )
  );

  let mut single_db = Database::default();
  let mut single_output = Vec::new();
  let single_err =
    run_harness(&mut single_db, &test_path, &mut single_output)
      .await
      .expect_err("Failing single-file run should return Err");

  assert_eq!(single_err.to_string(), "1 of 1 test failed");
  let single_out =
    String::from_utf8(single_output).expect("Invalid UTF-8");
  let single_lines: Vec<&str> = single_out.lines().collect();
  assert_eq!(single_lines.len(), 2);
  assert_status_line(
    single_lines[0],
    &format!("FAIL {}.0", test_path.display()),
  );
  assert_eq!(
    single_lines[1],
    format!(
      "Error in {} at 14..20: Assertion failed",
      test_path.display()
    )
  );
}

#[tokio::test]
async fn test_run_watch_harness_reports_failure_and_recovers() {
  let dir = TempDir::new("pentagram-shell-watch");
  let test_path = dir.path.join("watch.test.penta");
  write(&test_path, "test\n  1 2 eq assert\nend-test,\n")
    .expect("Write failing watch.test.penta");

  let mut db = Database::default();
  let mut output = Vec::new();
  run_watch_harness(&mut db, &dir.path, &mut output)
    .await
    .expect("Watch harness should report failures without exiting");

  let fail_out = String::from_utf8(output.clone()).expect("Invalid UTF-8");
  let fail_lines: Vec<&str> = fail_out.lines().collect();
  assert_eq!(fail_lines.len(), 3);
  assert_status_line(
    fail_lines[0],
    &format!("FAIL {}.0", test_path.display()),
  );
  assert_eq!(
    fail_lines[1],
    format!(
      "Error in {} at 14..20: Assertion failed",
      test_path.display()
    )
  );
  assert_eq!(fail_lines[2], "Error: 1 of 1 test failed");

  write(&test_path, "test\n  2 2 eq assert\nend-test,\n")
    .expect("Fix watch.test.penta");
  output.clear();
  run_watch_harness(&mut db, &dir.path, &mut output)
    .await
    .expect("Watch harness should recover on fix");

  let pass_out = String::from_utf8(output).expect("Invalid UTF-8");
  let pass_lines: Vec<&str> = pass_out.lines().collect();
  assert_eq!(pass_lines.len(), 1);
  assert_status_line(
    pass_lines[0],
    &format!("PASS {}.0", test_path.display()),
  );
}

#[tokio::test]
async fn test_run_harness_directory_incremental_edit() {
  let dir = TempDir::new("pentagram-shell-incremental");
  let math_path = dir.path.join("math.penta");
  let test_path = dir.path.join("math.test.penta");

  write(&math_path, "def add fn\n  +\nend-fn,\n")
    .expect("Write math.penta");
  write(&test_path, "test\n  1 1 add 2 eq assert\nend-test,\n")
    .expect("Write math.test.penta");

  let mut db = Database::default();
  let mut output = Vec::new();
  run_harness(&mut db, &dir.path, &mut output)
    .await
    .expect("Initial harness failed");

  let initial_out =
    String::from_utf8(output.clone()).expect("Invalid UTF-8");
  let initial_lines: Vec<&str> = initial_out.lines().collect();
  assert_eq!(initial_lines.len(), 1);
  assert_status_line(
    initial_lines[0],
    &format!("PASS {}.0", test_path.display()),
  );

  write(&test_path, "test\n  2 3 add 5 eq assert\nend-test,\n")
    .expect("Update math.test.penta");
  output.clear();
  run_harness(&mut db, &dir.path, &mut output)
    .await
    .expect("Incremental harness failed");

  let updated_out = String::from_utf8(output).expect("Invalid UTF-8");
  let updated_lines: Vec<&str> = updated_out.lines().collect();
  assert_eq!(updated_lines.len(), 1);
  assert_status_line(
    updated_lines[0],
    &format!("PASS {}.0", test_path.display()),
  );
}
