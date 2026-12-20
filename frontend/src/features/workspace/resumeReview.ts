import type { Fact } from '../../lib/workspaceApi';

export function requiresDecision(fact: Fact) {
  return ['conflict','possible','profile_conflict'].includes(fact.source_ref?.relation ?? '') &&
    !fact.decisions?.some(d => ['accept','separate'].includes(d.action));
}

export function bulkCandidates(facts: Fact[]) {
  return facts.filter(f => f.status === 'pending_confirmation' && f.source_ref?.relation === 'new').slice(0,50);
}

export function visibleFacts(facts: Fact[], version: string, archived: boolean) {
  return facts.filter(f => (!version || f.source_ref?.resume_id === version) && (f.status === 'archived') === archived);
}
