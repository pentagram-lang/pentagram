use super::*;
use boot_db::Builtin;
use boot_db::FileId;
use boot_db::FunctionId;
use boot_db::ResolvedTerm;
use boot_db::ResolvedWord;
use boot_db::Span;
use boot_db::Spanned;
use boot_db::Value;
use pretty_assertions::assert_eq;

fn s<T>(val: T) -> Spanned<T> {
  Spanned::new(val, Span { start: 0, end: 0 })
}

#[test]
fn test_run_tests_pure() {
  let file_id = FileId("test.penta".to_string());
  let mut functions = HashMap::new();
  functions.insert(
    FunctionId("inc".to_string()),
    (
      file_id.clone(),
      vec![
        s(ResolvedTerm::Literal(Value::Integer(1))),
        s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Add))),
      ],
    ),
  );

  let tests = vec![(
    TestId("test.1".to_string()),
    file_id.clone(),
    vec![
      s(ResolvedTerm::Literal(Value::Integer(10))),
      s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
        "inc".to_string(),
      )))),
      s(ResolvedTerm::Literal(Value::Integer(11))),
      s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Eq))),
      s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Assert))),
    ],
  )];

  let input = TestInput {
    tests_to_run: &tests,
    functions: &functions,
  };

  let result = run_tests(&input);
  assert_eq!(result.len(), 1);
  let expected = vec![TestRunResult {
    test_id: TestId("test.1".to_string()),
    passed: true,
    output: String::new(),
    duration: result[0].duration,
  }];

  assert_eq!(result, expected);
}

#[test]
fn test_run_tests_failing_appends_diagnostic_after_stdout() {
  let file_id = FileId("suite.penta".to_string());
  let functions = HashMap::new();

  let tests = vec![(
    TestId("suite.0".to_string()),
    file_id,
    vec![
      s(ResolvedTerm::Literal(Value::String(
        "step before failure".to_string(),
      ))),
      s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Say))),
      s(ResolvedTerm::Literal(Value::Boolean(false))),
      Spanned::new(
        ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Assert)),
        Span { start: 30, end: 36 },
      ),
    ],
  )];

  let input = TestInput {
    tests_to_run: &tests,
    functions: &functions,
  };

  let result = run_tests(&input);
  assert_eq!(result.len(), 1);
  let expected = vec![TestRunResult {
    test_id: TestId("suite.0".to_string()),
    passed: false,
    output: "step before failure\nError in suite.penta at 30..36: Assertion failed\n"
      .to_string(),
    duration: result[0].duration,
  }];

  assert_eq!(result, expected);
}
