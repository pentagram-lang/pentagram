use super::*;
use crate::generation::commit_engine_generation;
use crate::generation::rollback_engine_generation;
use blake3::hash;
use boot_db::ContentHash;
use boot_db::Diagnostic;
use boot_db::FileId;
use boot_db::FileRecord;
use boot_db::FunctionId;
use boot_db::FunctionRecord;
use boot_db::Generation;
use boot_db::ResolvedDiagnostic;
use boot_db::Span;
use boot_db::resolve_diagnostic;
use boot_parse::ParsedModule;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[test]
fn test_shred_function_change() {
  let mut db = Database::default();
  let name_id = FunctionId("foo".to_string());
  let file_id = FileId("test.penta".to_string());

  let parsed = ParsedModule {
    functions: vec![FunctionRecord {
      id: name_id.clone(),
      name: "foo".to_string(),
      file_id: file_id.clone(),
      body: vec![],
      content_hash: ContentHash([1; 32]),
      generation: Generation::NewOnly,
      index: 0,
    }],
    ..Default::default()
  };

  shred_module(&mut db, parsed);
  let expected_1 = vec![FunctionRecord {
    id: name_id.clone(),
    name: "foo".to_string(),
    file_id: file_id.clone(),
    body: vec![],
    content_hash: ContentHash([1; 32]),
    generation: Generation::NewOnly,
    index: 0,
  }];
  assert_eq!(db.functions, expected_1);

  db.functions[0].generation = Generation::OldOnly;

  let parsed_same = ParsedModule {
    functions: vec![FunctionRecord {
      id: name_id.clone(),
      name: "foo".to_string(),
      file_id: file_id.clone(),
      body: vec![],
      content_hash: ContentHash([1; 32]),
      generation: Generation::NewOnly,
      index: 0,
    }],
    ..Default::default()
  };

  shred_module(&mut db, parsed_same);
  let expected_2 = vec![FunctionRecord {
    id: name_id.clone(),
    name: "foo".to_string(),
    file_id: file_id.clone(),
    body: vec![],
    content_hash: ContentHash([1; 32]),
    generation: Generation::NewAndOld,
    index: 0,
  }];
  assert_eq!(db.functions, expected_2);

  db.functions[0].generation = Generation::OldOnly;

  let parsed_diff = ParsedModule {
    functions: vec![FunctionRecord {
      id: name_id.clone(),
      name: "foo".to_string(),
      file_id: file_id.clone(),
      body: vec![],
      content_hash: ContentHash([2; 32]),
      generation: Generation::NewOnly,
      index: 0,
    }],
    ..Default::default()
  };

  shred_module(&mut db, parsed_diff);
  let expected_3 = vec![
    FunctionRecord {
      id: name_id.clone(),
      name: "foo".to_string(),
      file_id: file_id.clone(),
      body: vec![],
      content_hash: ContentHash([1; 32]),
      generation: Generation::OldOnly,
      index: 0,
    },
    FunctionRecord {
      id: name_id.clone(),
      name: "foo".to_string(),
      file_id,
      body: vec![],
      content_hash: ContentHash([2; 32]),
      generation: Generation::NewOnly,
      index: 0,
    },
  ];
  assert_eq!(db.functions, expected_3);
}

#[test]
fn test_shred_file_caching() {
  let mut db = Database::default();
  let path = "test.penta";
  let content = "def foo fn 1 end-fn";
  let first_hash: ContentHash = hash(content.as_bytes()).into();

  shred_file(&mut db, path, content).expect("Shred failed");

  assert_eq!(
    db.files,
    vec![FileRecord {
      id: FileId(path.to_string()),
      path: path.to_string(),
      source: content.to_string(),
      content_hash: first_hash,
      generation: Generation::NewOnly,
    }]
  );

  commit_engine_generation(&mut db);

  let parsed_2 =
    shred_file(&mut db, path, content).expect("Second shred failed");
  assert_eq!(parsed_2, ParsedModule::default());
  assert_eq!(
    db.files,
    vec![FileRecord {
      id: FileId(path.to_string()),
      path: path.to_string(),
      source: content.to_string(),
      content_hash: first_hash,
      generation: Generation::NewAndOld,
    }]
  );

  commit_engine_generation(&mut db);

  let content_3 = "def foo fn 2 end-fn";
  let third_hash: ContentHash = hash(content_3.as_bytes()).into();
  shred_file(&mut db, path, content_3).expect("Third shred failed");

  assert_eq!(
    db.files,
    vec![
      FileRecord {
        id: FileId(path.to_string()),
        path: path.to_string(),
        source: content_3.to_string(),
        content_hash: third_hash,
        generation: Generation::NewOnly,
      },
      FileRecord {
        id: FileId(path.to_string()),
        path: path.to_string(),
        source: content.to_string(),
        content_hash: first_hash,
        generation: Generation::OldOnly,
      },
    ]
  );

  commit_engine_generation(&mut db);
  assert_eq!(
    db.files,
    vec![FileRecord {
      id: FileId(path.to_string()),
      path: path.to_string(),
      source: content_3.to_string(),
      content_hash: third_hash,
      generation: Generation::OldOnly,
    }]
  );
}

#[test]
fn test_shred_file_rollback_preserves_old_file_for_resolve_diagnostic() {
  let mut db = Database::default();
  let path = "test.penta";
  let committed_source = "def foo fn 1 end-fn";
  let committed_hash: ContentHash =
    hash(committed_source.as_bytes()).into();

  shred_file(&mut db, path, committed_source).expect("Initial shred");
  commit_engine_generation(&mut db);
  let committed_tokens = db.token_streams.clone();

  let edited_source = "def foo fn 2 + end-fn";
  shred_file(&mut db, path, edited_source).expect("Edited shred");

  let active_diag = Diagnostic {
    file_id: FileId(path.to_string()),
    span: Span { start: 11, end: 14 },
    error_message: "active error".to_string(),
  };
  assert_eq!(
    resolve_diagnostic(&active_diag, &db),
    ResolvedDiagnostic {
      path: path.to_string(),
      full_source: edited_source.to_string(),
      span: Span { start: 11, end: 14 },
      error_message: "active error".to_string(),
    }
  );

  rollback_engine_generation(&mut db);

  assert_eq!(
    db.files,
    vec![FileRecord {
      id: FileId(path.to_string()),
      path: path.to_string(),
      source: committed_source.to_string(),
      content_hash: committed_hash,
      generation: Generation::OldOnly,
    }]
  );
  assert_eq!(db.token_streams, committed_tokens);

  let retained_diag = Diagnostic {
    file_id: FileId(path.to_string()),
    span: Span { start: 11, end: 12 },
    error_message: "retained error".to_string(),
  };
  assert_eq!(
    resolve_diagnostic(&retained_diag, &db),
    ResolvedDiagnostic {
      path: path.to_string(),
      full_source: committed_source.to_string(),
      span: Span { start: 11, end: 12 },
      error_message: "retained error".to_string(),
    }
  );
}

#[test]
fn test_shred_repl_hashes_line_bytes() {
  let mut db = Database::default();
  let line_1 = "1 2 +";
  let line_2 = "3 4 +";
  let expected_hash_1: ContentHash = hash(line_1.as_bytes()).into();
  let expected_hash_2: ContentHash = hash(line_2.as_bytes()).into();

  shred_repl(&mut db, line_1).expect("REPL line 1");
  commit_engine_generation(&mut db);
  shred_repl(&mut db, line_2).expect("REPL line 2");

  assert_ne!(expected_hash_1, ContentHash([0; 32]));
  assert_ne!(expected_hash_1, expected_hash_2);
  assert_eq!(
    db.files,
    vec![
      FileRecord {
        id: FileId("repl:1".to_string()),
        path: "repl:1".to_string(),
        source: line_1.to_string(),
        content_hash: expected_hash_1,
        generation: Generation::NewAndOld,
      },
      FileRecord {
        id: FileId("repl:2".to_string()),
        path: "repl:2".to_string(),
        source: line_2.to_string(),
        content_hash: expected_hash_2,
        generation: Generation::NewOnly,
      },
    ]
  );
  assert_eq!(db.token_streams[0].content_hash, expected_hash_1);
  assert_eq!(db.token_streams[1].content_hash, expected_hash_2);
}
