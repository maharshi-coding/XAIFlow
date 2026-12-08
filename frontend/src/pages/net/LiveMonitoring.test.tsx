import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { WorkspaceProvider } from '../../layouts/WorkspaceProvider';
import LiveMonitoring from './LiveMonitoring';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  localStorage.clear();
});

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <WorkspaceProvider>
          <LiveMonitoring />
        </WorkspaceProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('live monitoring', () => {
  it('runs a live capture when WSL tshark is available', async () => {
    localStorage.setItem('xaiflow.project', 'p1');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      const path = String(url);
      if (path.endsWith('/projects')) return new Response(JSON.stringify([{ id: 'p1', name: 'Lab', description: '', created_at: '2026-01-01T00:00:00Z' }]));
      if (path.includes('/net/capture/status'))
        return new Response(JSON.stringify({ available: true, method: 'WSL2 tshark', note: 'n', filters: ['all', 'tcp', 'udp'] }));
      if (path.includes('/net/capture/live'))
        return new Response(JSON.stringify({ id: 'c1', name: 'Live', source: 'live', packet_count: 33, summary: { conversations: 4, protocol_distribution: { TCP: 20, DNS: 2 } } }), { status: 201 });
      return new Response(JSON.stringify([]));
    });
    renderPage();
    await screen.findByText('Capture live traffic');
    fireEvent.click(screen.getByRole('button', { name: /Start capture/ }));
    expect(await screen.findByText('Captured: Live')).toBeInTheDocument();
    expect(screen.getByText('33')).toBeInTheDocument();
  });

  it('explains clearly when live capture is unavailable', async () => {
    localStorage.setItem('xaiflow.project', 'p1');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      const path = String(url);
      if (path.endsWith('/projects')) return new Response(JSON.stringify([{ id: 'p1', name: 'Lab', description: '', created_at: '2026-01-01T00:00:00Z' }]));
      if (path.includes('/net/capture/status'))
        return new Response(JSON.stringify({ available: false, method: 'WSL2 tshark', note: 'n', filters: [] }));
      return new Response(JSON.stringify([]));
    });
    renderPage();
    expect(await screen.findByText('Live capture unavailable on this host')).toBeInTheDocument();
  });
});
