use crate::generation::Generation;
use crate::hash::ContentHash;
use crate::tst::TestId;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DependencyTestRecord {
  pub id: TestId,
  pub content_hash: ContentHash,
  pub generation: Generation,
}
