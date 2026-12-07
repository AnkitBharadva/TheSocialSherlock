import React, { useState, useEffect, useRef } from 'react';
import { api } from '../api';
import {
  FiRefreshCw,
  FiPlay,
  FiSquare,
  FiClock,
  FiCheckCircle,
  FiAlertTriangle,
  FiSliders,
  FiTerminal,
  FiSearch
} from 'react-icons/fi';
import PageHeader from './ui/PageHeader';
import Button from './ui/Button';
import Chip from './ui/Chip';
import DataTable from './ui/DataTable';
import { EmptyState } from './ui/States';

export default function FleetAutoSync() {
  const [engineStatus, setEngineStatus] = useState({ running: false, next_scan: null });
  const [targets, setTargets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterDueOnly, setFilterDueOnly] = useState(false);
  const [feedback, setFeedback] = useState(null);

  // Global Config Form State
  const [defaultInterval, setDefaultInterval] = useState('4h');
  const [activeWindowDays, setActiveWindowDays] = useState(7);
  const [concurrency, setConcurrency] = useState(2);
  const [pacing, setPacing] = useState('balanced');
  const [savingConfig, setSavingConfig] = useState(false);

  // Terminal
  const [logs, setLogs] = useState([]);
  const terminalRef = useRef(null);

  const showFeedback = (type, message) => {
    setFeedback({ type, message });
    setTimeout(() => setFeedback(null), 4000);
  };

  const loadStatus = async () => {
    try {
      const res = await api.fleetAutoSyncStatus();
      setEngineStatus(res || { running: false });
    } catch {}
  };

  const loadTargets = async () => {
    try {
      const res = await api.fleetAutoSyncTargets();
      setTargets(res.targets || []);
    } catch {}
  };

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      await Promise.all([loadStatus(), loadTargets()]);
      setLoading(false);
    };
    init();

    const timer = setInterval(() => {
      loadStatus();
      loadTargets();
    }, 6000);
    return () => clearInterval(timer);
  }, []);

  // WebSocket for auto-sync terminal
  useEffect(() => {
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProto}//${window.location.host}/ws/fleet/auto-sync`;
    let ws = null;

    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          setLogs(prev => [...prev, data].slice(-1000));
        } catch {
          setLogs(prev => [...prev, { level: 'INFO', message: e.data, time: new Date().toLocaleTimeString() }].slice(-1000));
        }
      };
    } catch {}

    return () => {
      if (ws) ws.close();
    };
  }, []);

  useEffect(() => {
    if (terminalRef.current) {
      terminalRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs]);

  const handleToggleEngine = async () => {
    try {
      if (engineStatus.running) {
        await api.fleetAutoSyncStop();
        showFeedback('info', 'Autonomous auto-sync engine paused.');
      } else {
        await api.fleetAutoSyncStart();
        showFeedback('success', 'Autonomous auto-sync engine activated.');
      }
      await loadStatus();
    } catch (err) {
      showFeedback('error', `Toggle failed: ${err.message}`);
    }
  };

  const handleToggleTarget = async (targetKey, currentlyEnabled) => {
    try {
      await api.fleetAutoSyncToggle(targetKey);
      showFeedback('success', `${currentlyEnabled ? 'Disabled' : 'Enabled'} auto-sync for ${targetKey}`);
      await loadTargets();
    } catch (err) {
      showFeedback('error', `Failed to toggle target: ${err.message}`);
    }
  };

  const handleScanNow = async (targetKey) => {
    try {
      await api.fleetAutoSyncScanNow(targetKey);
      showFeedback('success', `Immediate delta scan dispatched for ${targetKey}`);
    } catch (err) {
      showFeedback('error', `Scan now failed: ${err.message}`);
    }
  };

  const handleSaveGlobalConfig = async (e) => {
    e.preventDefault();
    setSavingConfig(true);
    try {
      await api.fleetAutoSyncUpdateConfig({
        interval: defaultInterval,
        active_window_days: Number(activeWindowDays),
        concurrency: Number(concurrency),
        pacing
      });
      showFeedback('success', 'Auto-sync safeguards and schedule updated successfully.');
    } catch (err) {
      showFeedback('error', `Save failed: ${err.message}`);
    } finally {
      setSavingConfig(false);
    }
  };

  const filteredTargets = targets.filter(t => {
    const matchSearch = (t.target || '').toLowerCase().includes(searchTerm.toLowerCase()) ||
                        (t.platform || '').toLowerCase().includes(searchTerm.toLowerCase());
    if (filterDueOnly) return matchSearch && t.is_due;
    return matchSearch;
  });

  const targetColumns = [
    {
      key: 'target',
      label: 'Target',
      sortable: true,
      render: (row) => (
        <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
          {row.target}
        </span>
      )
    },
    {
      key: 'platform',
      label: 'Platform',
      sortable: true,
      render: (row) => (
        <span style={{ textTransform: 'capitalize', color: 'var(--text-secondary)' }}>
          {row.platform}
        </span>
      )
    },
    {
      key: 'interval',
      label: 'Cadence',
      render: (row) => (
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--text-muted)' }}>
          {row.interval || '4h'}
        </span>
      )
    },
    {
      key: 'last_scanned',
      label: 'Last Scanned',
      sortable: true,
      render: (row) => (
        <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
          {row.last_scanned || 'Never'}
        </span>
      )
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => {
        const isEnabled = row.enabled !== false;
        if (!isEnabled) {
          return <Chip variant="status" status="neutral" label="Disabled" />;
        }
        if (row.is_due) {
          return <Chip variant="status" status="warning" label="Due for sync" />;
        }
        return <Chip variant="status" status="ok" label="Up-to-date" />;
      }
    },
    {
      key: 'actions',
      label: '',
      align: 'right',
      render: (row) => {
        const isEnabled = row.enabled !== false;
        const key = row.key || `${row.platform}:${row.target}`;
        return (
          <div style={{ display: 'inline-flex', gap: 6 }}>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleScanNow(key)}
            >
              Scan now
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => handleToggleTarget(key, isEnabled)}
              style={{ color: isEnabled ? 'var(--critical)' : 'var(--ok)' }}
            >
              {isEnabled ? 'Disable' : 'Enable'}
            </Button>
          </div>
        );
      }
    }
  ];

  return (
    <div
      style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}
      data-machine="fleet-auto-sync"
      data-state={engineStatus.running ? 'running' : 'stopped'}
    >
      {/* Canonical PageHeader */}
      <PageHeader
        title="Auto-Sync"
        subtitle="Continuous background delta synchronization, incremental post harvesting, and comment thread tracking"
        badge={
          <Chip
            variant="status"
            status={engineStatus.running ? 'ok' : 'neutral'}
            label={engineStatus.running ? 'Daemon active' : 'Daemon paused'}
          />
        }
        actions={
          <Button
            variant={engineStatus.running ? 'danger' : 'primary'}
            size="sm"
            onClick={handleToggleEngine}
          >
            {engineStatus.running ? (
              <><FiSquare size={12} style={{ marginRight: 6 }} /> Pause daemon</>
            ) : (
              <><FiPlay size={12} style={{ marginRight: 6 }} /> Start daemon</>
            )}
          </Button>
        }
      />

      {/* Feedback Toast Banner */}
      {feedback && (
        <div style={{
          padding: '10px 14px',
          borderRadius: 'var(--radius-sm)',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          background: feedback.type === 'error' ? 'var(--critical-tint)' : feedback.type === 'success' ? 'rgba(34, 197, 94, 0.1)' : 'rgba(56, 189, 248, 0.1)',
          border: `1px solid ${feedback.type === 'error' ? 'var(--critical)' : feedback.type === 'success' ? 'rgba(34, 197, 94, 0.4)' : 'rgba(56, 189, 248, 0.4)'}`,
          color: feedback.type === 'error' ? 'var(--critical)' : feedback.type === 'success' ? '#4ade80' : 'var(--accent-blue)',
          fontSize: 12
        }}>
          {feedback.type === 'error' ? <FiAlertTriangle size={15} /> : <FiCheckCircle size={15} />}
          <span>{feedback.message}</span>
        </div>
      )}

      {/* Main Grid: Catalog Table (Left) + Schedule Editor & Log (Right) */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 420px', gap: 20 }}>
        {/* Targets Catalog Table */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden'
        }}>
          <div style={{
            padding: '12px 16px',
            borderBottom: '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 10
          }}>
            <h3 style={{ fontSize: 13, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
              Monitored Target Catalog ({filteredTargets.length})
            </h3>

            <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
              <input
                type="text"
                value={searchTerm}
                onChange={e => setSearchTerm(e.target.value)}
                placeholder="Filter target..."
                style={{
                  padding: '5px 8px',
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg-surface-2)',
                  border: '1px solid var(--border)',
                  color: 'var(--text-primary)',
                  fontSize: 12,
                  outline: 'none'
                }}
              />
              <label style={{ fontSize: 11, color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={filterDueOnly}
                  onChange={e => setFilterDueOnly(e.target.checked)}
                  style={{ accentColor: 'var(--accent)' }}
                />
                <span>Due only</span>
              </label>
            </div>
          </div>

          <DataTable
            columns={targetColumns}
            data={filteredTargets}
            keyField="target"
            emptyMessage="No targets registered in auto-sync catalog."
          />
        </div>

        {/* Right Column: Schedule Editor & Log */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Schedule Settings Form */}
          <div style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: 16
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, borderBottom: '1px solid var(--border)', paddingBottom: 10 }}>
              <FiSliders size={14} style={{ color: 'var(--accent)' }} />
              <h3 style={{ fontSize: 13, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                Global Cadence & Safeguards
              </h3>
            </div>

            <form onSubmit={handleSaveGlobalConfig} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div>
                <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                  Default sync interval
                </label>
                <select
                  value={defaultInterval}
                  onChange={e => setDefaultInterval(e.target.value)}
                  style={{
                    width: '100%',
                    background: 'var(--bg-surface-2)',
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '6px 8px',
                    color: 'var(--text-primary)',
                    fontSize: 12
                  }}
                >
                  <option value="30m">Every 30 minutes</option>
                  <option value="1h">Every 1 hour</option>
                  <option value="4h">Every 4 hours</option>
                  <option value="12h">Every 12 hours</option>
                  <option value="24h">Every 24 hours</option>
                </select>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                    Active window (days)
                  </label>
                  <input
                    type="number"
                    value={activeWindowDays}
                    onChange={e => setActiveWindowDays(e.target.value)}
                    min={1}
                    max={60}
                    style={{
                      width: '100%',
                      boxSizing: 'border-box',
                      background: 'var(--bg-surface-2)',
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '6px 8px',
                      color: 'var(--text-primary)',
                      fontSize: 12,
                      fontFamily: 'var(--font-mono)'
                    }}
                  />
                </div>

                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                    Pacing profile
                  </label>
                  <select
                    value={pacing}
                    onChange={e => setPacing(e.target.value)}
                    style={{
                      width: '100%',
                      background: 'var(--bg-surface-2)',
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '6px 8px',
                      color: 'var(--text-primary)',
                      fontSize: 12
                    }}
                  >
                    <option value="stealth">Stealth</option>
                    <option value="balanced">Balanced</option>
                    <option value="turbo">Turbo</option>
                  </select>
                </div>
              </div>

              <div>
                <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                  Daemon concurrency: <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>{concurrency} workers</span>
                </label>
                <input
                  type="range"
                  min={1}
                  max={6}
                  value={concurrency}
                  onChange={e => setConcurrency(e.target.value)}
                  style={{ width: '100%', accentColor: 'var(--accent)' }}
                />
              </div>

              <Button
                type="submit"
                variant="secondary"
                size="sm"
                disabled={savingConfig}
                style={{ marginTop: 4 }}
              >
                {savingConfig ? 'Saving safeguards...' : 'Save safeguards'}
              </Button>
            </form>
          </div>

          {/* Sync Engine Log */}
          <div style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            overflow: 'hidden'
          }}>
            <div style={{
              padding: '8px 14px',
              background: 'var(--bg-surface-2)',
              borderBottom: '1px solid var(--border)',
              display: 'flex',
              alignItems: 'center',
              gap: 8
            }}>
              <FiTerminal size={12} style={{ color: 'var(--accent)' }} />
              <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-primary)' }}>
                Auto-sync engine log
              </span>
            </div>

            <div style={{
              height: 220,
              overflowY: 'auto',
              padding: '10px 14px',
              background: 'var(--bg-app)',
              fontFamily: 'var(--font-mono)',
              fontSize: 11,
              lineHeight: 1.5,
              color: 'var(--text-secondary)'
            }}>
              {logs.length === 0 ? (
                <div style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>
                  Waiting for daemon sync telemetry...
                </div>
              ) : (
                logs.map((log, idx) => (
                  <div key={idx} style={{ display: 'flex', gap: 6, marginBottom: 2 }}>
                    <span style={{ color: 'var(--text-muted)' }}>[{log.time || '--:--:--'}]</span>
                    <span style={{ color: 'var(--accent)' }}>[{log.level || 'INFO'}]</span>
                    <span style={{ wordBreak: 'break-word', color: 'var(--text-primary)' }}>
                      {typeof log.message === 'string' ? log.message : JSON.stringify(log.message || log)}
                    </span>
                  </div>
                ))
              )}
              <div ref={terminalRef} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
