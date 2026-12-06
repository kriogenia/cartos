import { describe, expect, it, vi } from 'vitest';
import {
  getFundPerformance,
  getFunds,
  getHealth,
  getLoans,
  getNetWorthHistory,
  getOverview,
  getPlanning,
  getTreasury,
  runImport,
} from './api';

function respond(body: unknown, ok = true, status = 200) {
  return vi
    .fn()
    .mockResolvedValue({ ok, status, json: async () => body }) as unknown as typeof fetch &
    ReturnType<typeof vi.fn>;
}

describe('api client', () => {
  it('returns the parsed health payload', async () => {
    await expect(getHealth(respond({ status: 'ok' }))).resolves.toEqual({ status: 'ok' });
  });

  it('throws the API detail message on failure', async () => {
    const fetchFn = respond({ detail: 'backup missing' }, false, 404);
    await expect(getHealth(fetchFn)).rejects.toThrow('backup missing');
  });

  it('falls back to the status code when the body is not JSON', async () => {
    const fetchFn = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => {
        throw new Error('not json');
      },
    }) as unknown as typeof fetch;
    await expect(getHealth(fetchFn)).rejects.toThrow('500');
  });

  it('passes the as_of date to the overview endpoint', async () => {
    const fetchFn = respond({});
    await getOverview('2026-02-15', fetchFn);
    expect(String((fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0])).toMatch(
      /\/overview\?as_of=2026-02-15$/,
    );
  });

  it('omits the query when no date is given', async () => {
    const fetchFn = respond({});
    await getOverview(undefined, fetchFn);
    expect(String((fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0])).toMatch(
      /\/overview$/,
    );
  });

  it('posts to /imports', async () => {
    const fetchFn = respond({});
    await runImport(fetchFn);
    const [, init] = (fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(init).toEqual({ method: 'POST' });
  });

  it('requests the funds list and a fund performance for a period', async () => {
    const fetchFn = respond([]);
    await getFunds(fetchFn);
    await getFundPerformance(7, 'quarter', fetchFn);
    const calls = (fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls;
    expect(String(calls[0][0])).toMatch(/\/funds$/);
    expect(String(calls[1][0])).toMatch(/\/funds\/7\/performance\?period=quarter$/);
  });

  it('requests the treasury', async () => {
    const fetchFn = respond({});
    await getTreasury(fetchFn);
    expect(String((fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0])).toMatch(
      /\/treasury$/,
    );
  });

  it('requests the net worth history with the housing flag', async () => {
    const fetchFn = respond([]);
    await getNetWorthHistory(false, fetchFn);
    expect(String((fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0])).toMatch(
      /\/overview\/history\?include_housing=false$/,
    );
  });

  it('builds the loans query only from what is set', async () => {
    const fetchFn = respond({});
    await getLoans({}, fetchFn);
    await getLoans(
      { extraMonthly: '100', lumpSum: '5000', lumpDate: '2027-03-01', lumpLowersPayment: true },
      fetchFn,
    );
    const calls = (fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls;
    expect(String(calls[0][0])).toMatch(/\/loans$/);
    const url = new URL(String(calls[1][0]), 'http://x');
    expect(Object.fromEntries(url.searchParams)).toEqual({
      extra_monthly: '100',
      lump_sum: '5000',
      lump_date: '2027-03-01',
      lump_lowers_payment: 'true',
    });
  });

  it('requests the planning with its horizon', async () => {
    const fetchFn = respond({});
    await getPlanning(15, fetchFn);
    expect(String((fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0])).toMatch(
      /\/planning\?horizon_years=15$/,
    );
  });
});
