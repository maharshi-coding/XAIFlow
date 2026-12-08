import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ReliableTransmission from './ReliableTransmission';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('reliable transmission laboratory', () => {
  it('runs an ARQ simulation and renders the summary and timeline', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      if (String(url).endsWith('/net/dcn/arq')) {
        return new Response(JSON.stringify({
          protocol: 'go_back_n',
          packets: 8,
          window: 4,
          packets_sent: 10,
          retransmissions: 2,
          total_time: 40,
          efficiency: 0.2,
          delivered: 8,
          timeline: [
            { event: 'send', seq: 0, time: 0, attempt: 0 },
            { event: 'receive', seq: 0, time: 4 },
            { event: 'ack', seq: 0, time: 7 },
          ],
        }));
      }
      return new Response(JSON.stringify({}), { status: 404 });
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ReliableTransmission />
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByRole('button', { name: /Run simulation/ }));
    expect(await screen.findByText('Transmission timeline')).toBeInTheDocument();
    expect(screen.getByText('20.0%')).toBeInTheDocument(); // efficiency
    expect(screen.getByLabelText('ARQ transmission timeline')).toBeInTheDocument(); // the SVG ladder
  });
});
