use super::*;
use boot_db::ContentHash;
use boot_db::DependencyTestRecord;
use boot_db::FileId;
use boot_db::FunctionId;
use boot_db::Generation;
use boot_db::ResolvedFunctionRecord;
use boot_db::ResolvedTerm;
use boot_db::ResolvedTestRecord;
use boot_db::ResolvedWord;
use boot_db::Span;
use boot_db::Spanned;
use boot_db::TestId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::slice::from_ref;

fn s<T>(val: T) -> Spanned<T> {
  Spanned::new(val, Span { start: 0, end: 0 })
}

fn fn_record(
  file: &str,
  name: &str,
  calls: &[&str],
  hash_byte: u8,
) -> ResolvedFunctionRecord {
  ResolvedFunctionRecord {
    id: FunctionId(name.to_string()),
    file_id: FileId(file.to_string()),
    body: calls
      .iter()
      .map(|target| {
        s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
          (*target).to_string(),
        ))))
      })
      .collect(),
    content_hash: ContentHash([hash_byte; 32]),
    generation: Generation::NewOnly,
  }
}

fn test_record(
  file: &str,
  name: &str,
  calls: &[&str],
  hash_byte: u8,
) -> ResolvedTestRecord {
  ResolvedTestRecord {
    id: TestId(name.to_string()),
    file_id: FileId(file.to_string()),
    body: calls
      .iter()
      .map(|target| {
        s(ResolvedTerm::Word(ResolvedWord::Function(FunctionId(
          (*target).to_string(),
        ))))
      })
      .collect(),
    content_hash: ContentHash([hash_byte; 32]),
    generation: Generation::NewOnly,
  }
}

#[test]
fn test_analyze_dependency_transitive_hash() {
  let func_a = fn_record("test.penta", "a", &[], 1);
  let func_b = fn_record("test.penta", "b", &["a"], 2);
  let test_t = test_record("test.penta", "t", &["b"], 3);

  let input = AnalyzeInput {
    resolved_functions: &[func_a, func_b],
    resolved_tests: &[test_t],
  };

  let result = analyze_dependency_graph(&input);

  let mut hasher_a = Hasher::new();
  hasher_a.update(&[1; 32]);
  let expected_hash_a: ContentHash = hasher_a.finalize().into();

  let mut hasher_b = Hasher::new();
  hasher_b.update(&[2; 32]);
  hasher_b.update(&expected_hash_a.0);
  let expected_hash_b: ContentHash = hasher_b.finalize().into();

  let mut hasher_t = Hasher::new();
  hasher_t.update(&[3; 32]);
  hasher_t.update(&expected_hash_b.0);
  let expected_hash_t: ContentHash = hasher_t.finalize().into();

  let expected = AnalyzeOutput {
    test_dependencies: vec![DependencyTestRecord {
      id: TestId("t".to_string()),
      content_hash: expected_hash_t,
      generation: Generation::NewOnly,
    }],
  };

  assert_eq!(result, expected);
}

#[test]
fn test_analyze_mutually_recursive_cycle_is_order_independent() {
  let func_f = fn_record("cycle.penta", "f", &["g"], 1);
  let func_g = fn_record("cycle.penta", "g", &["f", "h"], 2);
  let func_h = fn_record("cycle.penta", "h", &[], 9);
  let test_f = test_record("cycle.penta", "test_f", &["f"], 10);
  let test_g = test_record("cycle.penta", "test_g", &["g"], 20);

  let forward = analyze_dependency_graph(&AnalyzeInput {
    resolved_functions: &[func_f.clone(), func_g.clone(), func_h.clone()],
    resolved_tests: &[test_f.clone(), test_g.clone()],
  });

  let reversed_funcs = analyze_dependency_graph(&AnalyzeInput {
    resolved_functions: &[func_g.clone(), func_h.clone(), func_f.clone()],
    resolved_tests: &[test_f.clone(), test_g.clone()],
  });

  let reversed_both = analyze_dependency_graph(&AnalyzeInput {
    resolved_functions: &[func_g.clone(), func_f.clone(), func_h],
    resolved_tests: &[test_g, test_f.clone()],
  });

  assert_eq!(forward, reversed_funcs);
  assert_eq!(
    forward.test_dependencies[0],
    reversed_both.test_dependencies[1]
  );
  assert_eq!(
    forward.test_dependencies[1],
    reversed_both.test_dependencies[0]
  );
  assert_ne!(
    forward.test_dependencies[0].content_hash,
    forward.test_dependencies[1].content_hash
  );

  let func_h_changed = fn_record("cycle.penta", "h", &[], 99);
  let changed_leaf = analyze_dependency_graph(&AnalyzeInput {
    resolved_functions: &[func_f, func_g, func_h_changed],
    resolved_tests: &[test_f],
  });

  assert_ne!(
    forward.test_dependencies[0].content_hash,
    changed_leaf.test_dependencies[0].content_hash
  );
}

#[test]
fn test_analyze_self_recursive_cycle_is_deterministic() {
  let func_r = fn_record("self.penta", "r", &["r"], 5);
  let func_non_rec = fn_record("self.penta", "r", &[], 5);
  let test_r = test_record("self.penta", "test_r", &["r"], 6);

  let first = analyze_dependency_graph(&AnalyzeInput {
    resolved_functions: from_ref(&func_r),
    resolved_tests: from_ref(&test_r),
  });
  let second = analyze_dependency_graph(&AnalyzeInput {
    resolved_functions: from_ref(&func_r),
    resolved_tests: from_ref(&test_r),
  });
  let non_recursive = analyze_dependency_graph(&AnalyzeInput {
    resolved_functions: from_ref(&func_non_rec),
    resolved_tests: from_ref(&test_r),
  });

  assert_eq!(first, second);
  assert_ne!(first, non_recursive);
}
