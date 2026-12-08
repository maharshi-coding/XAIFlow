import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import DcnLab from './DcnLab';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function renderLab() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <DcnLab />
    </QueryClientProvider>,
  );
}

describe('data communications laboratory', () => {
  it('computes Shannon capacity via the API', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      if (String(url).endsWith('/net/dcn/shannon')) {
        return new Response(JSON.stringify({ capacity_bps: 29901.6, capacity_mbps: 0.0299, snr_ratio: 1000, formula: 'C = B·log2(1+SNR)', kind: 'theoretical_bound' }));
      }
      return new Response(JSON.stringify({}), { status: 404 });
    });
    renderLab();
    fireEvent.click(screen.getByRole('button', { name: /Compute Shannon capacity/ }));
    expect(await screen.findByText('29901.6')).toBeInTheDocument();
    expect(screen.getByText('theoretical_bound')).toBeInTheDocument();
  });
});
