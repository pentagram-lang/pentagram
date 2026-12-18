use blake3::Hasher;
use boot_db::ContentHash;
use boot_db::DependencyTestRecord;
use boot_db::FunctionId;
use boot_db::Generation;
use boot_db::ResolvedFunctionRecord;
use boot_db::ResolvedTerm;
use boot_db::ResolvedTestRecord;
use boot_db::ResolvedWord;
use boot_db::SpannedResolvedTerm;
use std::collections::BTreeMap;

#[derive(Debug)]
pub struct AnalyzeInput<'a> {
  pub resolved_functions: &'a [ResolvedFunctionRecord],
  pub resolved_tests: &'a [ResolvedTestRecord],
}

#[derive(Debug, PartialEq, Eq, Default)]
pub struct AnalyzeOutput {
  pub test_dependencies: Vec<DependencyTestRecord>,
}

pub fn analyze_dependency_graph(
  input: &AnalyzeInput<'_>,
) -> AnalyzeOutput {
  let test_dependencies = compute_transitive_hashes(input);
  AnalyzeOutput { test_dependencies }
}

fn compute_transitive_hashes(
  input: &AnalyzeInput<'_>,
) -> Vec<DependencyTestRecord> {
  let mut funcs_by_id = BTreeMap::new();
  for func in input.resolved_functions {
    funcs_by_id.insert(&func.id, func);
  }

  let sorted_funcs: Vec<&ResolvedFunctionRecord> =
    funcs_by_id.values().copied().collect();
  let n = sorted_funcs.len();
  let id_to_idx: BTreeMap<&FunctionId, usize> = sorted_funcs
    .iter()
    .enumerate()
    .map(|(idx, func)| (&func.id, idx))
    .collect();

  let mut adj = Vec::with_capacity(n);
  for func in &sorted_funcs {
    adj.push(extract_sorted_call_indices(&func.body, &id_to_idx));
  }

  let transitive_func_hashes =
    compute_scc_function_hashes(&sorted_funcs, &adj);

  let mut test_dependencies =
    Vec::with_capacity(input.resolved_tests.len());
  for test in input.resolved_tests {
    let calls = extract_sorted_call_indices(&test.body, &id_to_idx);
    let mut hasher = Hasher::new();
    hasher.update(&test.content_hash.0);
    for dep in calls {
      hasher.update(&transitive_func_hashes[dep].0);
    }
    test_dependencies.push(DependencyTestRecord {
      id: test.id.clone(),
      content_hash: hasher.finalize().into(),
      generation: Generation::NewOnly,
    });
  }

  test_dependencies
}

fn compute_scc_function_hashes(
  sorted_funcs: &[&ResolvedFunctionRecord],
  adj: &[Vec<usize>],
) -> Vec<ContentHash> {
  let n = sorted_funcs.len();
  let mut transitive_hashes = vec![ContentHash([0; 32]); n];
  let mut next_index: usize = 0;
  let mut indices: Vec<Option<usize>> = vec![None; n];
  let mut lowlink: Vec<usize> = vec![0; n];
  let mut on_stack: Vec<bool> = vec![false; n];
  let mut tarjan_stack: Vec<usize> = Vec::new();
  let mut dfs_stack: Vec<(usize, usize)> = Vec::new();

  for start in 0 .. n {
    if indices[start].is_some() {
      continue;
    }

    indices[start] = Some(next_index);
    lowlink[start] = next_index;
    next_index += 1;
    on_stack[start] = true;
    tarjan_stack.push(start);
    dfs_stack.push((start, 0));

    while let Some((v, edge_idx)) = dfs_stack.last_mut() {
      let v = *v;
      if *edge_idx < adj[v].len() {
        let w = adj[v][*edge_idx];
        *edge_idx += 1;
        if indices[w].is_none() {
          indices[w] = Some(next_index);
          lowlink[w] = next_index;
          next_index += 1;
          on_stack[w] = true;
          tarjan_stack.push(w);
          dfs_stack.push((w, 0));
        } else if on_stack[w] {
          let w_idx = indices[w].expect("visited node must have index");
          lowlink[v] = lowlink[v].min(w_idx);
        }
      } else {
        dfs_stack.pop();
        if let Some(&(parent, _)) = dfs_stack.last() {
          lowlink[parent] = lowlink[parent].min(lowlink[v]);
        }

        let v_idx = indices[v].expect("visited node must have index");
        if lowlink[v] == v_idx {
          let mut scc = Vec::new();
          loop {
            let w =
              tarjan_stack.pop().expect("SCC stack must be non-empty");
            on_stack[w] = false;
            scc.push(w);
            if w == v {
              break;
            }
          }
          scc.sort_unstable();
          finalize_scc_hashes(
            &scc,
            sorted_funcs,
            adj,
            &mut transitive_hashes,
          );
        }
      }
    }
  }

  transitive_hashes
}

fn finalize_scc_hashes(
  scc: &[usize],
  sorted_funcs: &[&ResolvedFunctionRecord],
  adj: &[Vec<usize>],
  transitive_hashes: &mut [ContentHash],
) {
  let is_cyclic =
    scc.len() > 1 || adj[scc[0]].binary_search(&scc[0]).is_ok();

  if !is_cyclic {
    let u = scc[0];
    let mut hasher = Hasher::new();
    hasher.update(&sorted_funcs[u].content_hash.0);
    for &dep in &adj[u] {
      hasher.update(&transitive_hashes[dep].0);
    }
    transitive_hashes[u] = hasher.finalize().into();
    return;
  }

  let mut scc_hasher = Hasher::new();
  scc_hasher.update(b"scc");
  scc_hasher.update(&scc.len().to_le_bytes());

  for &u in scc {
    let u_name = sorted_funcs[u].id.0.as_bytes();
    scc_hasher.update(&u_name.len().to_le_bytes());
    scc_hasher.update(u_name);
    scc_hasher.update(&sorted_funcs[u].content_hash.0);
    scc_hasher.update(&adj[u].len().to_le_bytes());

    for &dep in &adj[u] {
      if scc.binary_search(&dep).is_ok() {
        let dep_name = sorted_funcs[dep].id.0.as_bytes();
        scc_hasher.update(&[0]);
        scc_hasher.update(&dep_name.len().to_le_bytes());
        scc_hasher.update(dep_name);
      } else {
        scc_hasher.update(&[1]);
        scc_hasher.update(&transitive_hashes[dep].0);
      }
    }
  }

  let scc_hash: ContentHash = scc_hasher.finalize().into();
  for &u in scc {
    let u_name = sorted_funcs[u].id.0.as_bytes();
    let mut member_hasher = Hasher::new();
    member_hasher.update(b"member");
    member_hasher.update(&u_name.len().to_le_bytes());
    member_hasher.update(u_name);
    member_hasher.update(&scc_hash.0);
    transitive_hashes[u] = member_hasher.finalize().into();
  }
}

fn extract_sorted_call_indices(
  terms: &[SpannedResolvedTerm],
  id_to_idx: &BTreeMap<&FunctionId, usize>,
) -> Vec<usize> {
  let mut calls = Vec::new();
  for term in terms {
    if let ResolvedTerm::Word(ResolvedWord::Function(id)) = &term.value {
      let idx = *id_to_idx
        .get(id)
        .expect("constraint violation: function hash missing");
      calls.push(idx);
    }
  }
  calls.sort_unstable();
  calls.dedup();
  calls
}

#[cfg(test)]
#[path = "analyze_test.rs"]
mod analyze_test;
