use super::*;
use boot_db::FileId;
use boot_db::FunctionId;
use boot_db::ResolvedTerm;
use boot_db::ResolvedWord;
use boot_db::Span;
use boot_db::Spanned;
use pretty_assertions::assert_eq;
use std::io::Cursor;
use std::io::ErrorKind;

fn s<T>(val: T) -> Spanned<T> {
  Spanned::new(val, Span { start: 0, end: 0 })
}

#[track_caller]
fn expect_diagnostic(err: EvalError) -> Diagnostic {
  match err {
    EvalError::Diagnostic(diag) => *diag,
    EvalError::Io(io_err) => {
      panic!("Expected Diagnostic error, got Io({io_err:?})")
    }
  }
}

struct FailingWriter;

impl Write for FailingWriter {
  fn write(&mut self, _buf: &[u8]) -> Result<usize, IoError> {
    Err(IoError::new(ErrorKind::BrokenPipe, "simulated pipe break"))
  }

  fn flush(&mut self) -> Result<(), IoError> {
    Err(IoError::new(ErrorKind::BrokenPipe, "simulated pipe break"))
  }
}

#[test]
fn test_arithmetic() {
  let functions = HashMap::new();
  let mut output = Vec::new();
  let mut vm = VM::new(&functions, Box::new(Cursor::new(&mut output)));
  let file_id = FileId("test".to_string());
  eval_vm(
    &mut vm,
    &file_id,
    &[
      s(ResolvedTerm::Literal(Value::Integer(1))),
      s(ResolvedTerm::Literal(Value::Integer(2))),
      s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Add))),
    ],
  )
  .expect("Arithmetic should succeed");
  assert_eq!(take_vm_stack(&mut vm), vec![Value::Integer(3)]);
}

#[test]
fn test_def_call() {
  let file_id = FileId("test".to_string());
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

  let mut output = Vec::new();
  let mut vm = VM::new(&functions, Box::new(Cursor::new(&mut output)));
  eval_vm(
    &mut vm,
    &file_id,
    &[
      s(ResolvedTerm::Literal(Value::Integer(10))),
      s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
        "inc".to_string(),
      )))),
    ],
  )
  .expect("Function call should succeed");
  assert_eq!(take_vm_stack(&mut vm), vec![Value::Integer(11)]);
}

#[test]
fn test_assert() {
  let functions = HashMap::new();
  let mut output = Vec::new();
  let mut vm = VM::new(&functions, Box::new(Cursor::new(&mut output)));
  let file_id = FileId("test".to_string());
  let err = eval_vm(
    &mut vm,
    &file_id,
    &[
      s(ResolvedTerm::Literal(Value::Integer(1))),
      s(ResolvedTerm::Literal(Value::Integer(2))),
      s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Eq))),
      s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Assert))),
    ],
  )
  .expect_err("Assert should fail for non-equal values");
  assert_eq!(
    expect_diagnostic(err),
    Diagnostic {
      file_id,
      span: Span { start: 0, end: 0 },
      error_message: "Assertion failed".to_string(),
    }
  );
}

#[test]
fn test_say_io_error_propagates_as_eval_io_error() {
  let functions = HashMap::new();
  let mut vm = VM::new(&functions, Box::new(FailingWriter));
  let file_id = FileId("say.penta".to_string());
  let err = eval_vm(
    &mut vm,
    &file_id,
    &[
      s(ResolvedTerm::Literal(Value::String("hello".to_string()))),
      s(ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Say))),
    ],
  )
  .expect_err("Say with broken writer must fail with Io error");
  match err {
    EvalError::Io(io_err) => {
      assert_eq!(io_err.kind(), ErrorKind::BrokenPipe);
      assert_eq!(io_err.to_string(), "simulated pipe break");
    }
    EvalError::Diagnostic(diag) => {
      panic!("Expected Io error, got Diagnostic({diag:?})");
    }
  }
}

#[test]
fn test_infinite_recursion_hits_call_depth_limit() {
  let file_id = FileId("recurse.penta".to_string());
  let call_span = Span { start: 12, end: 16 };
  let mut functions = HashMap::new();
  functions.insert(
    FunctionId("loop".to_string()),
    (
      file_id.clone(),
      vec![Spanned::new(
        ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
          "loop".to_string(),
        ))),
        call_span,
      )],
    ),
  );

  let mut output = Vec::new();
  let mut vm = VM::new(&functions, Box::new(Cursor::new(&mut output)));
  let err = eval_vm(
    &mut vm,
    &file_id,
    &[s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
      "loop".to_string(),
    ))))],
  )
  .expect_err("Infinite recursion must fail at depth bound");

  assert_eq!(
    expect_diagnostic(err),
    Diagnostic {
      file_id,
      span: call_span,
      error_message: format!(
        "Runtime Error: Maximum call depth ({MAX_CALL_DEPTH}) exceeded"
      ),
    }
  );
}

#[test]
fn test_call_depth_exact_boundary() {
  let file_id = FileId("depth.penta".to_string());
  let mut functions = HashMap::new();
  functions.insert(
    FunctionId("f_0".to_string()),
    (
      file_id.clone(),
      vec![s(ResolvedTerm::Literal(Value::Integer(42)))],
    ),
  );
  for idx in 1 ..= MAX_CALL_DEPTH {
    let prev = format!("f_{}", idx - 1);
    functions.insert(
      FunctionId(format!("f_{idx}")),
      (
        file_id.clone(),
        vec![s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
          prev,
        ))))],
      ),
    );
  }

  let mut output = Vec::new();
  let mut vm = VM::new(&functions, Box::new(Cursor::new(&mut output)));
  let max_fn = format!("f_{}", MAX_CALL_DEPTH - 1);
  eval_vm(
    &mut vm,
    &file_id,
    &[s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
      max_fn,
    ))))],
  )
  .expect("Exact MAX_CALL_DEPTH nested calls must succeed");
  assert_eq!(take_vm_stack(&mut vm), vec![Value::Integer(42)]);

  let over_fn = format!("f_{MAX_CALL_DEPTH}");
  let err = eval_vm(
    &mut vm,
    &file_id,
    &[s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
      over_fn,
    ))))],
  )
  .expect_err("MAX_CALL_DEPTH + 1 nested calls must fail");
  assert_eq!(
    expect_diagnostic(err),
    Diagnostic {
      file_id,
      span: Span { start: 0, end: 0 },
      error_message: format!(
        "Runtime Error: Maximum call depth ({MAX_CALL_DEPTH}) exceeded"
      ),
    }
  );
}

#[test]
fn test_add_integer_overflow_and_underflow() {
  let functions = HashMap::new();
  let file_id = FileId("overflow.penta".to_string());
  let add_span = Span { start: 4, end: 5 };

  let mut output = Vec::new();
  let mut vm = VM::new(&functions, Box::new(Cursor::new(&mut output)));
  let max_err = eval_vm(
    &mut vm,
    &file_id,
    &[
      s(ResolvedTerm::Literal(Value::Integer(i64::MAX))),
      s(ResolvedTerm::Literal(Value::Integer(1))),
      Spanned::new(
        ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Add)),
        add_span,
      ),
    ],
  )
  .expect_err("i64::MAX + 1 must fail with overflow error");
  assert_eq!(
    expect_diagnostic(max_err),
    Diagnostic {
      file_id: file_id.clone(),
      span: add_span,
      error_message: format!(
        "Runtime Error: Integer overflow: {} + 1",
        i64::MAX
      ),
    }
  );

  let min_err = eval_vm(
    &mut vm,
    &file_id,
    &[
      s(ResolvedTerm::Literal(Value::Integer(i64::MIN))),
      s(ResolvedTerm::Literal(Value::Integer(-1))),
      Spanned::new(
        ResolvedTerm::Word(ResolvedWord::Builtin(Builtin::Add)),
        add_span,
      ),
    ],
  )
  .expect_err("i64::MIN + (-1) must fail with overflow error");
  assert_eq!(
    expect_diagnostic(min_err),
    Diagnostic {
      file_id,
      span: add_span,
      error_message: format!(
        "Runtime Error: Integer overflow: {} + -1",
        i64::MIN
      ),
    }
  );
}
