import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  Activity,
  ArrowUpRight,
  Bell,
  Binary,
  Blocks,
  Box,
  ChevronDown,
  Database,
  FileBarChart,
  FlaskConical,
  FolderOpen,
  GitBranch,
  Layers,
  LayoutDashboard,
  LifeBuoy,
  Menu,
  Network,
  Radar,
  Repeat2,
  Rocket,
  ScanEye,
  ScanLine,
  Settings2,
  ShieldCheck,
  Waypoints,
  Workflow,
  X,
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../services/api';
import { useWorkspace } from '../hooks/useWorkspace';
import { ScrollProgress } from '../components/motion/ScrollProgress';
import { useGlobalReveal } from '../components/motion/useGlobalReveal';

const mlGroups = [
  {
    label: 'Workspace',
    links: [
      { path: '/', label: 'Overview', icon: LayoutDashboard },
      { path: '/projects', label: 'Projects', icon: FolderOpen },
      { path: '/datasets', label: 'Datasets', icon: Database },
      { path: '/pipelines', label: 'Pipelines', icon: GitBranch },
    ],
  },
  {
    label: 'Models',
    links: [
      { path: '/experiments', label: 'Experiments', icon: FlaskConical },
      { path: '/explainability', label: 'Explainability', icon: ScanEye },
      { path: '/models', label: 'Model registry', icon: Box },
    ],
  },
  {
    label: 'Operations',
    links: [
      { path: '/deployments', label: 'Deployments', icon: Rocket },
      { path: '/monitoring', label: 'Monitoring', icon: Activity },
      { path: '/alerts', label: 'Alerts', icon: Bell },
      { path: '/backups', label: 'Backups', icon: ShieldCheck },
    ],
  },
];
const netGroups = [
  {
    label: 'Network',
    links: [
      { path: '/net', label: 'Overview', icon: LayoutDashboard },
      { path: '/net/captures', label: 'Captures', icon: Database },
      { path: '/net/inspector', label: 'Packet Inspector', icon: ScanLine },
      { path: '/net/protocols', label: 'Protocol Analyzer', icon: Radar },
      { path: '/net/monitoring', label: 'Live Monitoring', icon: Activity },
    ],
  },
  {
    label: 'Design',
    links: [
      { path: '/net/studio', label: 'Workflow Studio', icon: GitBranch },
      { path: '/net/topologies', label: 'Topology Designer', icon: Waypoints },
      { path: '/net/subnetting', label: 'Addressing', icon: Network },
    ],
  },
  {
    label: 'Laboratories',
    links: [
      { path: '/net/dcn', label: 'Data Comms Lab', icon: Binary },
      { path: '/net/reliable', label: 'Reliable Transmission', icon: Repeat2 },
      { path: '/net/lab', label: 'Experiment Lab', icon: FlaskConical },
    ],
  },
  {
    label: 'Intelligence',
    links: [
      { path: '/net/intelligence', label: 'Network Intelligence', icon: Layers },
      { path: '/net/reports', label: 'Research Reports', icon: FileBarChart },
    ],
  },
];

export function AppShell() {
  const { projectId, selectProject, projects } = useWorkspace();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [narrow, setNarrow] = useState(() => window.matchMedia('(max-width: 1024px)').matches);
  const sidebar = useRef<HTMLElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const location = useLocation();
  const mode: 'ml' | 'net' = location.pathname.startsWith('/net') ? 'net' : 'ml';
  const groups = mode === 'net' ? netGroups : mlGroups;
  const links = groups.flatMap((group) => group.links);
  useGlobalReveal(location.pathname);
  const health = useQuery({
    queryKey: ['health'],
    queryFn: () => api<{ status: string }>('/health'),
    retry: 1,
    refetchInterval: 30000,
  });
  useEffect(() => {
    const media = window.matchMedia('(max-width: 1024px)');
    const update = () => {
      setNarrow(media.matches);
      if (!media.matches) setMobileOpen(false);
    };
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);
  useEffect(() => {
    sidebar.current?.toggleAttribute('inert', narrow && !mobileOpen);
  }, [mobileOpen, narrow]);
  useEffect(() => {
    if (!mobileOpen || !narrow) return;
    const previousOverflow = document.body.style.overflow;
    const trigger = menuButton.current;
    document.body.style.overflow = 'hidden';
    sidebar.current?.querySelector<HTMLElement>('a[href]')?.focus();
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileOpen(false);
      if (event.key !== 'Tab') return;
      const controls = sidebar.current?.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), select:not([disabled])',
      );
      if (!controls?.length) return;
      const first = controls[0],
        last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', handleKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener('keydown', handleKey);
      trigger?.focus();
    };
  }, [mobileOpen, narrow]);
  const section =
    links.find((link) =>
      link.path === '/' || link.path === '/net'
        ? location.pathname === link.path
        : location.pathname.startsWith(link.path),
    )?.label ?? 'Settings';
  const projectName = projects.find((project) => project.id === projectId)?.name;
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <ScrollProgress />
      {mobileOpen && (
        <button
          className="sidebar-scrim"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
          tabIndex={-1}
        />
      )}
      <aside
        id="workspace-navigation"
        ref={sidebar}
        className={`sidebar ${mobileOpen ? 'sidebar-open' : ''}`}
        aria-hidden={narrow && !mobileOpen}
        role={narrow && mobileOpen ? 'dialog' : undefined}
        aria-modal={narrow && mobileOpen ? true : undefined}
        aria-label="Workspace navigation"
      >
        <div className="brand-row">
          <NavLink
            className="brand"
            to="/"
            aria-label="XAIFlow overview"
            onClick={() => setMobileOpen(false)}
          >
            <span className="brand-mark">
              <Blocks size={23} aria-hidden="true" />
            </span>
            <span>
              XAI<span className="brand-light">Flow</span>
              <small>DATA TO DECISIONS</small>
            </span>
          </NavLink>
          <button
            className="mobile-close icon-button"
            type="button"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          >
            <X size={20} aria-hidden="true" />
          </button>
        </div>
        <div className="workspace-switch" role="tablist" aria-label="Workspace">
          <NavLink
            to="/"
            end
            role="tab"
            aria-selected={mode === 'ml'}
            className={() => `workspace-tab ${mode === 'ml' ? 'workspace-tab-active' : ''}`}
            onClick={() => setMobileOpen(false)}
          >
            <Blocks size={16} aria-hidden="true" />
            XAIFlow ML
          </NavLink>
          <NavLink
            to="/net"
            role="tab"
            aria-selected={mode === 'net'}
            className={() => `workspace-tab ${mode === 'net' ? 'workspace-tab-active' : ''}`}
            onClick={() => setMobileOpen(false)}
          >
            <Network size={16} aria-hidden="true" />
            XAIFlow Net
          </NavLink>
        </div>
        <div className="workspace-picker">
          <span className="nav-label">PROJECT CONTEXT</span>
          <label className="project-picker">
            <FolderOpen size={17} aria-hidden="true" />
            <select
              aria-label="Active project"
              value={projectId ?? ''}
              onChange={(event) => selectProject(event.target.value || null)}
            >
              <option value="">All projects</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
            <ChevronDown size={15} aria-hidden="true" />
          </label>
        </div>
        <nav aria-label="Main navigation">
          {groups.map((group) => (
            <div className="nav-group" key={group.label}>
              <div className="nav-group-label">{group.label}</div>
              {group.links.map(({ path, label, icon: Icon }) => (
                <NavLink
                  key={path}
                  to={path}
                  end={path === '/' || path === '/net'}
                  className={({ isActive }) => `nav-link ${isActive ? 'nav-active' : ''}`}
                  onClick={() => setMobileOpen(false)}
                >
                  <Icon size={19} aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-footer">
          <NavLink
            to="/settings"
            className={({ isActive }) => `nav-link ${isActive ? 'nav-active' : ''}`}
            onClick={() => setMobileOpen(false)}
          >
            <Settings2 size={19} aria-hidden="true" />
            <span>Settings</span>
          </NavLink>
          <a className="nav-link" href="/docs" target="_blank" rel="noreferrer">
            <LifeBuoy size={19} aria-hidden="true" />
            <span>API reference</span>
            <ArrowUpRight size={15} aria-hidden="true" />
          </a>
          <div className="sidebar-status">
            <Workflow size={19} aria-hidden="true" />
            <div>
              <strong>Local workspace</strong>
              <small>Training & serving on your machine</small>
            </div>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              ref={menuButton}
              className="mobile-menu icon-button"
              aria-label="Open navigation"
              aria-expanded={mobileOpen}
              aria-controls="workspace-navigation"
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={22} aria-hidden="true" />
            </button>
            <span>{mode === 'net' ? 'XAIFlow Net' : 'Workspace'}</span>
            <span className="slash" aria-hidden="true">
              /
            </span>
            <strong>{section}</strong>
            {projectName && (
              <>
                <span className="slash" aria-hidden="true">
                  /
                </span>
                <span className="breadcrumb-project" title={projectName}>
                  {projectName}
                </span>
              </>
            )}
          </div>
          <div className="topbar-right">
            <span className={`connection ${health.isSuccess ? 'connected' : ''}`} role="status">
              <i aria-hidden="true" />
              {health.isSuccess
                ? 'API connected'
                : health.isLoading
                  ? 'Connecting'
                  : 'API unavailable'}
            </span>
            <a href="/docs" target="_blank" rel="noreferrer" className="topbar-docs">
              API docs <ArrowUpRight size={15} aria-hidden="true" />
            </a>
          </div>
        </header>
        <main id="main-content" tabIndex={-1} className="main-content">
          <Outlet />
        </main>
        <footer className="app-footer">
          <span>XAIFlow · Explainability at every step</span>
          <span>Local execution environment</span>
        </footer>
      </div>
    </div>
  );
}
