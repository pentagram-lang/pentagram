use super::*;
use boot_db::ContentHash;
use boot_db::DependencyTestRecord;
use boot_db::FileId;
use boot_db::Generation;
use boot_db::ResolvedTestRecord;
use boot_db::TestId;
use boot_db::TestResultRecord;
use boot_db::hash_test_result;
use pretty_assertions::assert_eq;
use std::time::Duration;

fn generation_rank(generation: Generation) -> u8 {
  match generation {
    Generation::OldOnly => 0,
    Generation::NewAndOld => 1,
    Generation::NewOnly => 2,
  }
}

fn result_record(
  id: TestId,
  output: &str,
  duration: Duration,
  generation: Generation,
) -> TestResultRecord {
  TestResultRecord {
    id,
    passed: true,
    output: output.to_string(),
    duration,
    content_hash: hash_test_result(true, output),
    generation,
  }
}

#[test]
fn test_incremental_execution_logic() {
  let mut db = Database::default();

  let test_id_rerun = TestId("rerun".to_string());
  let test_id_run = TestId("run".to_string());
  let test_id_skip = TestId("skip".to_string());

  let hash_run = ContentHash([1; 32]);
  let hash_skip = ContentHash([2; 32]);
  let hash_rerun = ContentHash([3; 32]);

  let file_id = FileId("test.penta".to_string());

  db.test_dependencies.push(DependencyTestRecord {
    id: test_id_run.clone(),
    content_hash: hash_run,
    generation: Generation::NewOnly,
  });
  db.resolved_tests.push(ResolvedTestRecord {
    id: test_id_run.clone(),
    file_id: file_id.clone(),
    body: vec![],
    content_hash: hash_run,
    generation: Generation::NewOnly,
  });

  db.test_dependencies.push(DependencyTestRecord {
    id: test_id_skip.clone(),
    content_hash: hash_skip,
    generation: Generation::NewAndOld,
  });
  db.test_results.push(result_record(
    test_id_skip.clone(),
    "Skipped\n",
    Duration::from_millis(7),
    Generation::OldOnly,
  ));

  db.test_dependencies.push(DependencyTestRecord {
    id: test_id_rerun.clone(),
    content_hash: hash_rerun,
    generation: Generation::NewOnly,
  });
  db.resolved_tests.push(ResolvedTestRecord {
    id: test_id_rerun.clone(),
    file_id,
    body: vec![],
    content_hash: hash_rerun,
    generation: Generation::NewOnly,
  });
  db.test_results.push(result_record(
    test_id_rerun.clone(),
    "",
    Duration::from_secs(5),
    Generation::OldOnly,
  ));

  run_engine_tests_incrementally(&mut db);

  let mut results = db.test_results.clone();
  results.sort_by(|a, b| {
    a.id.0.cmp(&b.id.0).then_with(|| {
      generation_rank(a.generation).cmp(&generation_rank(b.generation))
    })
  });
  assert_eq!(results.len(), 4);

  let expected_results = vec![
    result_record(
      test_id_rerun.clone(),
      "",
      Duration::from_secs(5),
      Generation::OldOnly,
    ),
    result_record(
      test_id_rerun,
      "",
      results[1].duration,
      Generation::NewOnly,
    ),
    result_record(
      test_id_run,
      "",
      results[2].duration,
      Generation::NewOnly,
    ),
    result_record(
      test_id_skip,
      "Skipped\n",
      Duration::from_millis(7),
      Generation::NewAndOld,
    ),
  ];

  assert_eq!(results, expected_results);
}

#[test]
fn test_new_and_old_dependency_without_cached_result_runs() {
  let mut db = Database::default();
  let test_id = TestId("missing_cache".to_string());
  let content_hash = ContentHash([4; 32]);

  db.test_dependencies.push(DependencyTestRecord {
    id: test_id.clone(),
    content_hash,
    generation: Generation::NewAndOld,
  });
  db.resolved_tests.push(ResolvedTestRecord {
    id: test_id.clone(),
    file_id: FileId("test.penta".to_string()),
    body: vec![],
    content_hash,
    generation: Generation::NewAndOld,
  });

  run_engine_tests_incrementally(&mut db);

  assert_eq!(db.test_results.len(), 1);
  assert_eq!(
    db.test_results,
    vec![TestResultRecord {
      id: test_id,
      passed: true,
      output: String::new(),
      duration: db.test_results[0].duration,
      content_hash: hash_test_result(true, ""),
      generation: Generation::NewOnly,
    }]
  );
}
