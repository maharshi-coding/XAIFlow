import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import Subnetting from './Subnetting';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('subnet calculator', () => {
  it('computes subnet details and VLSM allocations from the API', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, options) => {
      const path = String(url);
      if (path.endsWith('/net/subnet')) {
        return new Response(
          JSON.stringify({
            cidr: '192.168.1.0/24',
            network_address: '192.168.1.0',
            broadcast_address: '192.168.1.255',
            netmask: '255.255.255.0',
            prefix_length: 24,
            total_addresses: 256,
            usable_hosts: 254,
            first_usable: '192.168.1.1',
            last_usable: '192.168.1.254',
          }),
        );
      }
      if (path.endsWith('/net/vlsm')) {
        expect(options?.method).toBe('POST');
        return new Response(
          JSON.stringify({
            base: '10.0.0.0/22',
            allocations: [
              {
                name: 'Engineering',
                required_hosts: 100,
                network_address: '10.0.0.0',
                prefix_length: 25,
                usable_hosts: 126,
                first_usable: '10.0.0.1',
                last_usable: '10.0.0.126',
                cidr: '10.0.0.0/25',
                total_addresses: 128,
              },
            ],
          }),
        );
      }
      return new Response(JSON.stringify({}), { status: 404 });
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <Subnetting />
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByRole('button', { name: /Calculate/ }));
    expect(await screen.findByText('192.168.1.255')).toBeInTheDocument();
    expect(screen.getByText('255.255.255.0')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Allocate' }));
    expect(await screen.findByText('10.0.0.0')).toBeInTheDocument();
    expect(screen.getByText('/25')).toBeInTheDocument();
  });
});
