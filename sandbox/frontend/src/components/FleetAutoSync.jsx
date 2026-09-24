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
  FiSearch,
  FiToggleLeft,
  FiToggleRight
} from 'react-icons/fi';

export default function FleetAutoSync() {
  const [engineStatus, setEngineStatus] = useState({ running: false, next_scan: null });
  const [targets, setTargets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterDueOnly, setFilterDueOnly] = useState(false);

  // Global Config Form State
  const [defaultInterval, setDefaultInterval] = useState('4h');
  const [activeWindowDays, setActiveWindowDays] = useState(7);
  const [concurrency, setConcurrency] = useState(2);
  const [pacing, setPacing] = useState('balanced');
  const [savingConfig, setSavingConfig] = useState(false);

  // Terminal
  const [logs, setLogs] = useState([]);
  const terminalRef = useRef(null);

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
    }, 5000);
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
      } else {
        await api.fleetAutoSyncStart();
      }
      await loadStatus();
    } catch (err) {
      alert(`Toggle failed: ${err.message}`);
    }
  };

  const handleToggleTarget = async (targetKey) => {
    try {
      await api.fleetAutoSyncToggle(targetKey);
      await loadTargets();
    } catch (err) {
      alert(`Failed to toggle target: ${err.message}`);
    }
  };

  const handleScanNow = async (targetKey) => {
    try {
      await api.fleetAutoSyncScanNow(targetKey);
      alert(`Immediate scan scheduled for ${targetKey}`);
    } catch (err) {
      alert(`Scan now failed: ${err.message}`);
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
      alert('Auto-Sync safeguards updated successfully.');
    } catch (err) {
      alert(`Save failed: ${err.message}`);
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

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Top Banner */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
              <FiRefreshCw color="#38bdf8" /> Osam Autonomous Auto-Sync Engine
            </h1>
            <span style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '4px 10px',
              borderRadius: 20,
              fontSize: 12,
              fontWeight: 700,
              background: engineStatus.running ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.15)',
              color: engineStatus.running ? '#10b981' : '#ef4444',
              border: `1px solid ${engineStatus.running ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'}`
            }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: engineStatus.running ? '#10b981' : '#ef4444' }}></span>
              {engineStatus.running ? 'DAEMON RUNNING' : 'DAEMON STOPPED'}
            </span>
          </div>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Continuous background delta synchronization, incremental post harvesting, and comment thread tracking.
          </p>
        </div>

        <button
          onClick={handleToggleEngine}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            padding: '10px 20px',
            borderRadius: 8,
            background: engineStatus.running ? 'rgba(239, 68, 68, 0.2)' : 'linear-gradient(135deg, #10b981, #059669)',
            border: `1px solid ${engineStatus.running ? 'rgba(239, 68, 68, 0.4)' : '#10b981'}`,
            color: '#fff',
            fontWeight: 700,
            fontSize: 13,
            cursor: 'pointer'
          }}
        >
          {engineStatus.running ? <><FiSquare size={14} /> Pause Auto-Sync Engine</> : <><FiPlay size={14} /> Start Autonomous Engine</>}
        </button>
      </div>

      {/* KPI Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 20 }}>
        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Monitored Targets</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#38bdf8', marginTop: 2 }}>{targets.length}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Due for Sync</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#f59e0b', marginTop: 2 }}>
            {targets.filter(t => t.is_due).length}
          </div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Default Cadence</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#10b981', marginTop: 2 }}>{defaultInterval}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Active Window</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#ec4899', marginTop: 2 }}>{activeWindowDays} Days</div>
        </div>
      </div>

      {/* Main Grid: Targets Catalog (Left) + Global Config & Terminal (Right) */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 440px', gap: 20 }}>
        {/* Targets Catalog Table */}
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 12,
          padding: 18
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h3 style={{ fontSize: 15, fontWeight: 700, margin: 0 }}>
              Monitored Target Catalog ({filteredTargets.length})
            </h3>

            <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
              <input
                type="text"
                value={searchTerm}
                onChange={e => setSearchTerm(e.target.value)}
                placeholder="Search target..."
                style={{
                  padding: '6px 10px',
                  borderRadius: 6,
                  background: 'rgba(10, 14, 26, 0.8)',
                  border: '1px solid rgba(255,255,255,0.1)',
                  color: '#fff',
                  fontSize: 12
                }}
              />
              <label style={{ fontSize: 12, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={filterDueOnly}
                  onChange={e => setFilterDueOnly(e.target.checked)}
                />
                <span>Due Only</span>
              </label>
            </div>
          </div>

          {filteredTargets.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '40px 0', color: '#64748b', fontSize: 13 }}>
              No targets found in sync catalog.
            </div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid rgba(255,255,255,0.1)', color: '#94a3b8', textAlign: 'left' }}>
                  <th style={{ padding: '8px 10px' }}>Target</th>
                  <th style={{ padding: '8px 10px' }}>Platform</th>
                  <th style={{ padding: '8px 10px' }}>Cadence</th>
                  <th style={{ padding: '8px 10px' }}>Last Scanned</th>
                  <th style={{ padding: '8px 10px' }}>Status</th>
                  <th style={{ padding: '8px 10px', textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredTargets.map(t => {
                  const isEnabled = t.enabled !== false;
                  return (
                    <tr key={t.key || t.target} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                      <td style={{ padding: '10px 10px', fontWeight: 600, color: '#f1f5f9' }}>
                        {t.target}
                      </td>
                      <td style={{ padding: '10px 10px', textTransform: 'capitalize', color: '#38bdf8' }}>
                        {t.platform}
                      </td>
                      <td style={{ padding: '10px 10px', color: '#cbd5e1' }}>
                        {t.interval || '4h'}
                      </td>
                      <td style={{ padding: '10px 10px', color: '#94a3b8' }}>
                        {t.last_scanned || 'Never'}
                      </td>
                      <td style={{ padding: '10px 10px' }}>
                        <span style={{
                          padding: '2px 8px',
                          borderRadius: 10,
                          fontSize: 10,
                          fontWeight: 700,
                          background: t.is_due ? 'rgba(245, 158, 11, 0.2)' : 'rgba(16, 185, 129, 0.2)',
                          color: t.is_due ? '#f59e0b' : '#10b981'
                        }}>
                          {t.is_due ? 'DUE' : 'OK'}
                        </span>
                      </td>
                      <td style={{ padding: '10px 10px', textAlign: 'right' }}>
                        <div style={{ display: 'inline-flex', gap: 6 }}>
                          <button
                            onClick={() => handleScanNow(t.key || `${t.platform}:${t.target}`)}
                            title="Scan Now"
                            style={{
                              padding: '3px 8px',
                              borderRadius: 4,
                              background: '#1f6cc6',
                              color: '#fff',
                              border: 'none',
                              cursor: 'pointer',
                              fontSize: 11
                            }}
                          >
                            Scan Now
                          </button>
                          <button
                            onClick={() => handleToggleTarget(t.key || `${t.platform}:${t.target}`)}
                            title={isEnabled ? 'Disable Sync' : 'Enable Sync'}
                            style={{
                              padding: '3px 8px',
                              borderRadius: 4,
                              background: isEnabled ? 'rgba(239,68,68,0.2)' : 'rgba(16,185,129,0.2)',
                              color: isEnabled ? '#ef4444' : '#10b981',
                              border: 'none',
                              cursor: 'pointer',
                              fontSize: 11
                            }}
                          >
                            {isEnabled ? 'Disable' : 'Enable'}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>

        {/* Right Column: Global Safeguards & Live Terminal */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Global Config Card */}
          <div style={{
            background: 'rgba(15, 20, 34, 0.78)',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            borderRadius: 12,
            padding: 18
          }}>
            <h3 style={{ fontSize: 15, fontWeight: 700, margin: '0 0 14px', display: 'flex', alignItems: 'center', gap: 8 }}>
              <FiSliders color="#38bdf8" /> Global Schedule & Safeguards
            </h3>

            <form onSubmit={handleSaveGlobalConfig}>
              <div style={{ marginBottom: 12 }}>
                <label style={{ fontSize: 11, color: '#94a3b8', display: 'block', marginBottom: 4 }}>
                  Default Sync Cadence
                </label>
                <select
                  value={defaultInterval}
                  onChange={e => setDefaultInterval(e.target.value)}
                  style={{
                    width: '100%',
                    background: 'rgba(10, 14, 26, 0.8)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: 6,
                    padding: '8px 10px',
                    color: '#fff',
                    fontSize: 12
                  }}
                >
                  <option value="30m">Every 30 Minutes</option>
                  <option value="1h">Every 1 Hour</option>
                  <option value="4h">Every 4 Hours</option>
                  <option value="12h">Every 12 Hours</option>
                  <option value="24h">Every 24 Hours</option>
                </select>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 14 }}>
                <div>
                  <label style={{ fontSize: 11, color: '#94a3b8', display: 'block', marginBottom: 4 }}>
                    Active Window (Days)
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
                      background: 'rgba(10, 14, 26, 0.8)',
                      border: '1px solid rgba(255,255,255,0.1)',
                      borderRadius: 6,
                      padding: '8px 10px',
                      color: '#fff',
                      fontSize: 12
                    }}
                  />
                </div>

                <div>
                  <label style={{ fontSize: 11, color: '#94a3b8', display: 'block', marginBottom: 4 }}>
                    Concurrency Limit
                  </label>
                  <input
                    type="number"
                    value={concurrency}
                    onChange={e => setConcurrency(e.target.value)}
                    min={1}
                    max={5}
                    style={{
                      width: '100%',
                      boxSizing: 'border-box',
                      background: 'rgba(10, 14, 26, 0.8)',
                      border: '1px solid rgba(255,255,255,0.1)',
                      borderRadius: 6,
                      padding: '8px 10px',
                      color: '#fff',
                      fontSize: 12
                    }}
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={savingConfig}
                style={{
                  width: '100%',
                  padding: '8px 14px',
                  borderRadius: 6,
                  background: '#1f6cc6',
                  color: '#fff',
                  border: 'none',
                  fontWeight: 600,
                  fontSize: 12,
                  cursor: 'pointer'
                }}
              >
                {savingConfig ? 'Saving...' : 'Update Sync Safeguards'}
              </button>
            </form>
          </div>

          {/* Autonomous Engine Live Stream */}
          <div style={{
            background: 'rgba(10, 14, 26, 0.95)',
            border: '1px solid rgba(255, 255, 255, 0.1)',
            borderRadius: 12,
            overflow: 'hidden',
            display: 'flex',
            flexDirection: 'column',
            height: 340
          }}>
            <div style={{
              background: 'rgba(15, 23, 42, 0.8)',
              padding: '8px 14px',
              borderBottom: '1px solid rgba(255,255,255,0.08)',
              fontSize: 12,
              fontWeight: 700,
              display: 'flex',
              alignItems: 'center',
              gap: 8
            }}>
              <FiTerminal color="#38bdf8" />
              <span>Autonomous Engine Stream</span>
            </div>

            <div style={{
              flex: 1,
              padding: 12,
              overflowY: 'auto',
              fontFamily: '"JetBrains Mono", monospace',
              fontSize: 11,
              lineHeight: 1.6,
              color: '#cbd5e1'
            }}>
              {logs.length === 0 ? (
                <div style={{ color: '#475569', fontStyle: 'italic' }}>
                  Awaiting background cycle trigger...
                </div>
              ) : (
                logs.map((l, idx) => (
                  <div key={idx} style={{ marginBottom: 2 }}>
                    <span style={{ color: '#64748b' }}>[{l.time || '--:--:--'}]</span>{' '}
                    <span style={{ color: '#38bdf8' }}>{typeof l.message === 'string' ? l.message : JSON.stringify(l)}</span>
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
