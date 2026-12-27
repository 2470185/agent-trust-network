import { z } from 'zod';
import { mockAgents, mockAudit, mockAttacks, mockReputation, mockTasks, type Agent, type AuditEntry } from './mockData';
const agentSchema = z.object({ id: z.string(), display_name: z.string(), owner: z.string(), capabilities: z.array(z.string()), permissions: z.array(z.string()), status: z.enum(['active', 'probation', 'suspended', 'quarantined']), score: z.number().min(0).max(100), verified_tasks: z.number(), staked: z.number() });
const auditSchema = z.object({ seq: z.number(), ts: z.string(), actor_id: z.string(), actor_name: z.string(), action: z.string(), reason: z.string(), result: z.string(), status_code: z.number() });
const taskSchema = z.object({ id: z.string(), parent_id: z.string().nullable(), capability: z.string(), status: z.string(), assignee_name: z.string(), stake: z.number() });
const attackSchema = z.object({ name: z.string(), tried: z.string(), response: z.string(), rep_before: z.number(), rep_after: z.number(), naive_after: z.number(), defended: z.boolean() });
const controlSchema = z.object({ stopped: z.boolean() });
export interface ApiResult<T> { data: T; demo: boolean }
let demoStopped = false;
let demoAgents = mockAgents.map(a => ({ ...a }));
async function read<T>(url: string, schema: z.ZodType<T>, fallback: () => T): Promise<ApiResult<T>> {
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(1800), cache: 'no-store' });
    if (!response.ok) throw new Error('API unavailable');
    return { data: schema.parse(await response.json()), demo: false };
  } catch { return { data: fallback(), demo: true }; }
}
export const getAgents = () => read('/api/dashboard/agents', z.array(agentSchema), () => demoAgents);
export const getAudit = () => read('/api/dashboard/audit?limit=200', z.array(auditSchema), () => mockAudit);
export const getVerification = () => read('/api/audit/verify', z.object({ ok: z.boolean(), first_broken_seq: z.number().nullable() }), () => ({ ok: true, first_broken_seq: null }));
export const getTasks = () => read('/api/dashboard/tasks', z.array(taskSchema), () => mockTasks);
export const getAttacks = () => read('/api/dashboard/attacks', z.array(attackSchema), () => mockAttacks);
export const getControl = () => read('/api/control', controlSchema, () => ({ stopped: demoStopped }));
export const getReputation = (id: string) => read(`/api/dashboard/reputation/${encodeURIComponent(id)}`, z.array(z.object({ ts: z.string(), score: z.number(), delta: z.number(), reason_code: z.string() })), () => mockReputation(id));
export async function getDashboard() {
  const [agents, audit, verification, tasks, attacks, control] = await Promise.all([getAgents(), getAudit(), getVerification(), getTasks(), getAttacks(), getControl()]);
  return { agents: agents.data, audit: [...audit.data].sort((a, b) => b.seq - a.seq), verification: verification.data, tasks: tasks.data, attacks: attacks.data, control: control.data, demo: [agents, audit, verification, tasks, attacks, control].some(r => r.demo) };
}
export type DashboardData = Awaited<ReturnType<typeof getDashboard>>;
export type AdminAction = { type: 'stop' | 'resume' } | { type: 'suspend'; id: string };
export async function performAction(action: AdminAction, token: string, demoMode: boolean): Promise<ApiResult<{ ok: boolean }>> {
  const url = action.type === 'suspend' ? `/api/agents/${encodeURIComponent(action.id)}/suspend` : `/api/control/${action.type}`;
  let unavailable = false;
  try {
    const response = await fetch(url, { method: 'POST', headers: { 'X-Admin-Token': token }, signal: AbortSignal.timeout(4000) });
    if (response.status === 404 || response.status === 405) unavailable = true;
    else if (!response.ok) throw new Error(`Action refused (${response.status}). Check your admin token and permissions.`);
    else {
      let body: unknown;
      try { body = await response.json(); } catch { unavailable = true; }
      if (!unavailable) {
        const parsed = z.object({ ok: z.boolean() }).parse(body);
        if (!parsed.ok) throw new Error('The network did not accept this action.');
        return { data: parsed, demo: false };
      }
    }
  } catch (error) {
    if (error instanceof TypeError || (error instanceof DOMException && ['TimeoutError', 'AbortError'].includes(error.name))) unavailable = true;
    else throw error;
  }
  if (!demoMode || !unavailable) throw new Error('Network unavailable. No live action was performed.');
  if (action.type === 'suspend') demoAgents = demoAgents.map(a => a.id === action.id ? { ...a, status: 'suspended' } : a);
  else demoStopped = action.type === 'stop';
  return { data: { ok: true }, demo: true };
}
export function filterAudit(rows: AuditEntry[], agentId: string, refusedOnly: boolean) {
  return rows.filter(row => (agentId === 'all' || row.actor_id === agentId) && (!refusedOnly || row.result !== 'ok')).sort((a, b) => b.seq - a.seq);
}
export function getStats(agents: Agent[], attacks: DashboardData['attacks']) {
  return { agents: agents.length, verified: agents.reduce((sum, a) => sum + a.verified_tasks, 0), blocked: attacks.filter(a => a.defended).length, active: agents.filter(a => a.status === 'active').length };
}
