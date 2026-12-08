import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { WorkspaceProvider } from '../../layouts/WorkspaceProvider';
import ExperimentLab from './ExperimentLab';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('experiment lab', () => {
  it('runs an experiment and shows its measured statistics', async () => {
    localStorage.setItem('xaiflow.project', 'p1');
    const experiment = {
      id: 'exp1',
      project_id: 'p1',
      name: 'TCP baseline',
      protocol: 'tcp',
      provider: 'software',
      config: {},
      trials: [{}, {}, {}],
      statistics: { throughput_mbps: { mean: 42.5, median: 42, std: 1, min: 41, max: 44, n: 3 } },
      created_at: '2026-01-01T00:00:00Z',
    };
    let ran = false;
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, options) => {
      const path = String(url);
      if (path.endsWith('/projects')) return new Response(JSON.stringify([{ id: 'p1', name: 'Net lab', description: '', created_at: '2026-01-01T00:00:00Z' }]));
      if (path.includes('/net/capabilities'))
        return new Response(JSON.stringify({ capabilities: {}, providers: { software: true, linux: false } }));
      if (path.includes('/net/experiments') && options?.method === 'POST') {
        ran = true;
        return new Response(JSON.stringify(experiment), { status: 201 });
      }
      if (path.includes('/net/experiments')) return new Response(JSON.stringify(ran ? [experiment] : []));
      return new Response(JSON.stringify([]));
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <WorkspaceProvider>
            <ExperimentLab />
          </WorkspaceProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByText('Experiment configuration');
    fireEvent.click(screen.getByRole('button', { name: /Run experiment/ }));
    expect(await screen.findByText('TCP baseline')).toBeInTheDocument();
    expect(screen.getByText('42.5 Mbit/s')).toBeInTheDocument();
  });
});
