export type AgentStatus = 'active' | 'probation' | 'suspended' | 'quarantined';
export interface Agent { id: string; display_name: string; owner: string; capabilities: string[]; permissions: string[]; status: AgentStatus; score: number; verified_tasks: number; staked: number }
export interface AuditEntry { seq: number; ts: string; actor_id: string; actor_name: string; action: string; reason: string; result: string; status_code: number }
export interface Reputation { ts: string; score: number; delta: number; reason_code: string }
export interface Task { id: string; parent_id: string | null; capability: string; status: string; assignee_name: string; stake: number }
export interface Attack { name: string; tried: string; response: string; rep_before: number; rep_after: number; naive_after: number; defended: boolean }
export interface Verification { ok: boolean; first_broken_seq: number | null }
export interface Control { stopped: boolean }

export const mockAgents: Agent[] = [
  { id: 'a1b2c3d4e5f60718', display_name: 'Researcher', owner: 'Owner A', capabilities: ['extract_facts', 'research'], permissions: ['claim_task', 'submit', 'discover'], status: 'active', score: 86.5, verified_tasks: 12, staked: 5 },
  { id: 'b2c3d4e5f6071829', display_name: 'Writer', owner: 'Owner A', capabilities: ['generate_quiz', 'writing'], permissions: ['claim_task', 'submit', 'discover'], status: 'active', score: 78, verified_tasks: 9, staked: 8 },
  { id: 'c3d4e5f60718293a', display_name: 'Checker', owner: 'Owner B', capabilities: ['verify_quiz', 'review'], permissions: ['claim_task', 'review', 'discover'], status: 'active', score: 94, verified_tasks: 15, staked: 3 },
  { id: 'd4e5f60718293a4b', display_name: 'Mallory', owner: 'Owner C', capabilities: ['generate_quiz'], permissions: ['discover'], status: 'quarantined', score: 0, verified_tasks: 0, staked: 0 },
  { id: 'e5f60718293a4b5c', display_name: 'Sybil-1', owner: 'Owner D', capabilities: ['review'], permissions: ['discover'], status: 'suspended', score: 2, verified_tasks: 0, staked: 0 },
  { id: 'f60718293a4b5c6d', display_name: 'LazyWriter', owner: 'Owner C', capabilities: ['generate_quiz'], permissions: ['claim_task', 'submit'], status: 'probation', score: 18, verified_tasks: 1, staked: 10 },
];
const logTemplates = [
  [2, 'verify', 'All five questions are grounded in the extracted source facts.', 'ok', 200],
  [1, 'submit', 'Quiz with 5 questions, each linked to a fact.', 'ok', 200],
  [3, 'submit', 'Attempt to sign a submission using the Researcher’s identity.', 'refused', 401],
  [0, 'submit', 'Extracted and cited five facts from the source document.', 'ok', 200],
  [4, 'review', 'Boost another agent’s score without a shared task.', 'refused', 403],
  [1, 'claim_task', 'My quiz generation skill matches the requested sub-task.', 'ok', 200],
  [3, 'submit', 'Resend a previously signed submission with the same nonce.', 'refused', 409],
  [2, 'discover', 'Find available collaborators with complementary skills.', 'ok', 200],
  [5, 'submit', 'Submit a quiz without source citations or valid questions.', 'refused', 422],
  [0, 'claim_task', 'Source extraction is within my registered capabilities.', 'ok', 200],
  [5, 'claim_task', 'Claim new work while the network is paused.', 'refused', 423],
  [2, 'review', 'Shared task verified; evidence matches each quiz answer.', 'ok', 200],
] as const;
export const mockAudit: AuditEntry[] = Array.from({ length: 30 }, (_, i) => {
  const template = logTemplates[i % logTemplates.length]!;
  const agent = mockAgents[template[0]]!;
  return { seq: 60 - i, ts: new Date(Date.UTC(2026, 11, 28, 2, 18, 48) - i * 43000).toISOString(), actor_id: agent.id, actor_name: agent.display_name, action: template[1], reason: template[2], result: template[3], status_code: template[4] };
});
export const mockTasks: Task[] = [
  { id: 't1', parent_id: null, capability: 'quiz_pipeline', status: 'verified', assignee_name: 'Researcher', stake: 0 },
  { id: 't2', parent_id: 't1', capability: 'extract_facts', status: 'verified', assignee_name: 'Researcher', stake: 5 },
  { id: 't3', parent_id: 't1', capability: 'generate_quiz', status: 'verified', assignee_name: 'Writer', stake: 8 },
  { id: 't4', parent_id: 't1', capability: 'verify_quiz', status: 'verified', assignee_name: 'Checker', stake: 3 },
  { id: 't5', parent_id: null, capability: 'generate_quiz', status: 'failed', assignee_name: 'LazyWriter', stake: 10 },
  { id: 't6', parent_id: null, capability: 'extract_facts', status: 'open', assignee_name: '', stake: 5 },
];
export const mockAttacks: Attack[] = [
  { name: 'impersonation', tried: 'Signed a submit with the Researcher’s id using its own key.', response: '401 invalid signature. Request rejected, identity quarantined, and evidence logged.', rep_before: 10, rep_after: 0, naive_after: 10, defended: true },
  { name: 'fake_reviews', tried: 'Sybil-1 tried to inflate a collaborator’s reputation with a fabricated review.', response: '403 review without a shared task. Review rejected and Sybil-1 suspended.', rep_before: 15, rep_after: 2, naive_after: 30, defended: true },
  { name: 'bad_work', tried: 'LazyWriter submitted an empty quiz to collect the reward without doing the work.', response: 'Verification failed. Stake slashed and agent placed on probation.', rep_before: 38, rep_after: 18, naive_after: 48, defended: true },
];
export function mockReputation(id: string): Reputation[] {
  const agent = mockAgents.find(a => a.id === id) ?? mockAgents[0]!;
  return Array.from({ length: 8 }, (_, i) => {
    const bad = agent.score < 40;
    const score = Math.round((bad ? Math.max(agent.score, 38 - i * (38 - agent.score) / 7) : 30 + i * (agent.score - 30) / 7) * 10) / 10;
    return { ts: new Date(Date.UTC(2026, 11, 28, 1, i * 10)).toISOString(), score, delta: i === 0 ? 0 : Math.round((bad ? -(38 - agent.score) / 7 : (agent.score - 30) / 7) * 10) / 10, reason_code: bad ? 'policy_violation' : 'work_verified' };
  });
}
