import { afterEach, describe, expect, it, vi } from 'vitest';
import { getDashboard, getReputation, performAction, filterAudit, getStats } from '@/lib/api';
import { mockAgents, mockAudit, mockAttacks } from '@/lib/mockData';
afterEach(() => vi.unstubAllGlobals());
describe('Network dashboard rules', () => {
  it('uses mock data and marks it as demo when API fetches fail', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Offline')));
    const result = await getDashboard();
    expect(result.demo).toBe(true);
    expect(result.agents).toHaveLength(6);
    expect(result.audit).toHaveLength(30);
    expect(result.tasks.filter(t => t.parent_id === 't1')).toHaveLength(3);
  });
  it('sorts newest first and combines agent and refused-only filters', () => {
    const rows = filterAudit([...mockAudit].reverse(), mockAgents[3]!.id, true);
    expect(rows.length).toBeGreaterThan(0);
    expect(rows.every(r => r.actor_id === mockAgents[3]!.id && r.result !== 'ok')).toBe(true);
    expect(rows.map(r => r.seq)).toEqual([...rows.map(r => r.seq)].sort((a,b) => b-a));
    expect(filterAudit(mockAudit, 'unknown', false)).toHaveLength(0);
  });
  it('counts verified contributions and successfully defended attacks', () => {
    expect(getStats(mockAgents, mockAttacks)).toEqual({ agents: 6, active: 3, verified: 37, blocked: 3 });
    expect(getStats([], [{ ...mockAttacks[0]!, defended: false }]).blocked).toBe(0);
  });
  it('sends the admin token and action to the exact endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    const result = await performAction({ type: 'suspend', id: 'a1' }, 'test-session-only', false);
    expect(fetchMock).toHaveBeenCalledWith('/api/agents/a1/suspend', expect.objectContaining({ method: 'POST', headers: { 'X-Admin-Token': 'test-session-only' } }));
    expect(result.demo).toBe(false);
  });
  it('does not simulate success for an unauthorized live action', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 401 })));
    await expect(performAction({ type: 'stop' }, 'invalid-test-token', true)).rejects.toThrow('401');
  });
  it('simulates stop and resume only in demo mode with unavailable API', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Offline')));
    await expect(performAction({ type: 'stop' }, 'test', false)).rejects.toThrow('No live action');
    expect((await performAction({ type: 'stop' }, 'test', true)).demo).toBe(true);
    expect((await getDashboard()).control.stopped).toBe(true);
    await performAction({ type: 'resume' }, 'test', true);
    expect((await getDashboard()).control.stopped).toBe(false);
  });
  it('requests individual reputation from the relative API', async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError('Offline'));
    vi.stubGlobal('fetch', fetchMock);
    const result = await getReputation(mockAgents[0]!.id);
    expect(fetchMock).toHaveBeenCalledWith('/api/dashboard/reputation/a1b2c3d4e5f60718', expect.anything());
    expect(result.data.at(-1)?.score).toBe(86.5);
  });
});
