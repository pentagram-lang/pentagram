use super::*;
use crate::generation::commit_engine_generation;
use crate::generation::rollback_engine_generation;
use boot_db::ContentHash;
use boot_db::Diagnostic;
use boot_db::FileId;
use boot_db::FileRecord;
use boot_db::FunctionId;
use boot_db::FunctionRecord;
use boot_db::Generation;
use boot_db::IdentifierToken;
use boot_db::LiteralToken;
use boot_db::ResolvedDiagnostic;
use boot_db::Span;
use boot_db::Spanned;
use boot_db::SpannedToken;
use boot_db::Term;
use boot_db::Token;
use boot_db::TriviaToken;
use boot_db::Value;
use boot_db::hash_terms;
use boot_db::resolve_diagnostic;
use boot_parse::ParsedModule;
use pretty_assertions::assert_eq;

fn s<T>(val: T, start: usize, end: usize) -> Spanned<T> {
  Spanned::new(val, Span { start, end })
}

fn expected_hash(content: &str) -> ContentHash {
  blake3::hash(content.as_bytes()).into()
}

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
  let first_hash = expected_hash(content);

  shred_file(&mut db, path, content).expect("Shred failed");

  let mut fresh_db = Database::default();
  shred_file(&mut fresh_db, path, content)
    .expect("Independent shred failed");
  assert_eq!(fresh_db.files[0].content_hash, first_hash);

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
  let third_hash = expected_hash(content_3);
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
fn test_shred_file_preserves_unchanged_item_hash_and_updates_changed() {
  let mut db = Database::default();
  let path = "items.penta";
  let file_id = FileId(path.to_string());
  let v1 = "def a fn 1 end-fn, def b fn 2 end-fn,";
  let body_a = vec![s(Term::Literal(Value::Integer(1)), 9, 10)];
  let body_b1 = vec![s(Term::Literal(Value::Integer(2)), 28, 29)];

  shred_file(&mut db, path, v1).expect("Initial shred failed");
  assert_eq!(
    db.functions,
    vec![
      FunctionRecord {
        id: FunctionId("a".to_string()),
        name: "a".to_string(),
        file_id: file_id.clone(),
        body: body_a.clone(),
        content_hash: hash_terms(&body_a),
        generation: Generation::NewOnly,
        index: 0,
      },
      FunctionRecord {
        id: FunctionId("b".to_string()),
        name: "b".to_string(),
        file_id: file_id.clone(),
        body: body_b1.clone(),
        content_hash: hash_terms(&body_b1),
        generation: Generation::NewOnly,
        index: 0,
      },
    ]
  );

  commit_engine_generation(&mut db);

  let v2 = "def a fn 1 end-fn, def b fn 3 end-fn,";
  let body_b2 = vec![s(Term::Literal(Value::Integer(3)), 28, 29)];
  shred_file(&mut db, path, v2).expect("Updated shred failed");
  assert_eq!(
    db.functions,
    vec![
      FunctionRecord {
        id: FunctionId("a".to_string()),
        name: "a".to_string(),
        file_id: file_id.clone(),
        body: body_a.clone(),
        content_hash: hash_terms(&body_a),
        generation: Generation::NewAndOld,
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
      FunctionRecord {
        id: FunctionId("b".to_string()),
        name: "b".to_string(),
        file_id,
        body: body_b2.clone(),
        content_hash: hash_terms(&body_b2),
        generation: Generation::NewOnly,
        index: 0,
      },
    ]
  );
}

#[test]
fn test_shred_file_rollback_preserves_old_file_for_resolve_diagnostic() {
  let mut db = Database::default();
  let path = "test.penta";
  let file_id = FileId(path.to_string());
  let committed_source = "def foo fn 1 end-fn";
  let committed_hash = expected_hash(committed_source);
  let committed_body = vec![s(Term::Literal(Value::Integer(1)), 11, 12)];

  shred_file(&mut db, path, committed_source).expect("Initial shred");
  commit_engine_generation(&mut db);
  let mut committed_db = Database::default();
  shred_file(&mut committed_db, path, committed_source)
    .expect("Committed DB shred");
  commit_engine_generation(&mut committed_db);

  let edited_source = "def foo fn 2 + end-fn";
  let edited_hash = expected_hash(edited_source);
  shred_file(&mut db, path, edited_source).expect("Edited shred");
  assert_eq!(
    db.files,
    vec![
      FileRecord {
        id: file_id.clone(),
        path: path.to_string(),
        source: edited_source.to_string(),
        content_hash: edited_hash,
        generation: Generation::NewOnly,
      },
      FileRecord {
        id: file_id.clone(),
        path: path.to_string(),
        source: committed_source.to_string(),
        content_hash: committed_hash,
        generation: Generation::OldOnly,
      },
    ]
  );

  let active_diag = Diagnostic {
    file_id: file_id.clone(),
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

  assert_eq!(db, committed_db);
  assert_eq!(
    db.functions,
    vec![FunctionRecord {
      id: FunctionId("foo".to_string()),
      name: "foo".to_string(),
      file_id: file_id.clone(),
      body: committed_body.clone(),
      content_hash: hash_terms(&committed_body),
      generation: Generation::OldOnly,
      index: 0,
    }]
  );

  let retained_diag = Diagnostic {
    file_id,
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
  let hash_1 = expected_hash(line_1);
  let hash_2 = expected_hash(line_2);

  shred_repl(&mut db, line_1).expect("REPL line 1");
  commit_engine_generation(&mut db);
  shred_repl(&mut db, line_2).expect("REPL line 2");

  let mut fresh_line_1 = Database::default();
  shred_repl(&mut fresh_line_1, line_1).expect("Independent REPL line 1");
  let mut fresh_line_2 = Database::default();
  shred_repl(&mut fresh_line_2, line_2).expect("Independent REPL line 2");

  assert_eq!(fresh_line_1.files[0].content_hash, hash_1);
  assert_eq!(fresh_line_2.files[0].content_hash, hash_2);
  assert_eq!(
    db.files,
    vec![
      FileRecord {
        id: FileId("repl:1".to_string()),
        path: "repl:1".to_string(),
        source: line_1.to_string(),
        content_hash: hash_1,
        generation: Generation::NewAndOld,
      },
      FileRecord {
        id: FileId("repl:2".to_string()),
        path: "repl:2".to_string(),
        source: line_2.to_string(),
        content_hash: hash_2,
        generation: Generation::NewOnly,
      },
    ]
  );
  assert_eq!(
    db.token_streams,
    vec![
      TokenStreamRecord {
        file_id: FileId("repl:1".to_string()),
        tokens: vec![
          SpannedToken::new(
            Token::Literal(LiteralToken::Integer(1)),
            Span { start: 0, end: 1 },
          ),
          SpannedToken::new(
            Token::Trivia(TriviaToken::Whitespace),
            Span { start: 1, end: 2 },
          ),
          SpannedToken::new(
            Token::Literal(LiteralToken::Integer(2)),
            Span { start: 2, end: 3 },
          ),
          SpannedToken::new(
            Token::Trivia(TriviaToken::Whitespace),
            Span { start: 3, end: 4 },
          ),
          SpannedToken::new(
            Token::Identifier(IdentifierToken::Word("+".to_string())),
            Span { start: 4, end: 5 },
          ),
        ],
        content_hash: hash_1,
        generation: Generation::NewAndOld,
      },
      TokenStreamRecord {
        file_id: FileId("repl:2".to_string()),
        tokens: vec![
          SpannedToken::new(
            Token::Literal(LiteralToken::Integer(3)),
            Span { start: 0, end: 1 },
          ),
          SpannedToken::new(
            Token::Trivia(TriviaToken::Whitespace),
            Span { start: 1, end: 2 },
          ),
          SpannedToken::new(
            Token::Literal(LiteralToken::Integer(4)),
            Span { start: 2, end: 3 },
          ),
          SpannedToken::new(
            Token::Trivia(TriviaToken::Whitespace),
            Span { start: 3, end: 4 },
          ),
          SpannedToken::new(
            Token::Identifier(IdentifierToken::Word("+".to_string())),
            Span { start: 4, end: 5 },
          ),
        ],
        content_hash: hash_2,
        generation: Generation::NewOnly,
      },
    ]
  );
}
