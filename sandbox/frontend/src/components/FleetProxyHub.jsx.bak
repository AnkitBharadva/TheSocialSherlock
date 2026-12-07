import React, { useState, useEffect } from 'react';
import { api } from '../api';
import {
  FiShield,
  FiPlus,
  FiRefreshCw,
  FiTrash2,
  FiCheckCircle,
  FiAlertTriangle,
  FiActivity,
  FiGlobe
} from 'react-icons/fi';

export default function FleetProxyHub() {
  const [proxies, setProxies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [testingAll, setTestingAll] = useState(false);
  const [showAddDrawer, setShowAddDrawer] = useState(false);
  const [rawProxies, setRawProxies] = useState('');
  const [adding, setAdding] = useState(false);

  const loadProxies = async () => {
    setLoading(true);
    try {
      const res = await api.fleetGetProxies();
      setProxies(res.proxies || []);
    } catch (err) {
      console.error('Failed to load proxies:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProxies();
  }, []);

  const handleTestAll = async () => {
    setTestingAll(true);
    try {
      const res = await api.fleetTestProxies();
      if (res.results) {
        setProxies(res.results);
      } else {
        await loadProxies();
      }
    } catch (err) {
      alert(`Test all failed: ${err.message}`);
    } finally {
      setTestingAll(false);
    }
  };

  const handleTestSingle = async (proxyId) => {
    try {
      const res = await api.fleetTestSingleProxy(proxyId);
      setProxies(prev => prev.map(p => p.id === proxyId ? { ...p, ...res } : p));
    } catch (err) {
      alert(`Test failed: ${err.message}`);
    }
  };

  const handleDelete = async (proxyId) => {
    if (!window.confirm('Remove this proxy from rotation pool?')) return;
    try {
      await api.fleetDeleteProxy(proxyId);
      setProxies(prev => prev.filter(p => p.id !== proxyId));
    } catch (err) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  const handleAddProxies = async (e) => {
    e.preventDefault();
    if (!rawProxies.trim()) return;
    setAdding(true);
    try {
      await api.fleetAddProxies(rawProxies);
      setRawProxies('');
      setShowAddDrawer(false);
      await loadProxies();
    } catch (err) {
      alert(`Failed to add proxies: ${err.message}`);
    } finally {
      setAdding(false);
    }
  };

  const onlineCount = proxies.filter(p => p.status === 'online' || (p.latency_ms && p.latency_ms < 800)).length;
  const slowCount = proxies.filter(p => p.latency_ms && p.latency_ms >= 800).length;
  const offlineCount = proxies.filter(p => p.status === 'offline' || p.status === 'error').length;

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Top Banner */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiShield color="#38bdf8" /> Osam Proxy Hub & Egress Circuit
          </h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Egress node rotation, latency telemetry, and anti-ban residential gateway pool.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10 }}>
          <button
            onClick={() => setShowAddDrawer(prev => !prev)}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '9px 16px',
              borderRadius: 8,
              background: '#1f6cc6',
              color: '#fff',
              border: 'none',
              fontWeight: 600,
              fontSize: 13,
              cursor: 'pointer'
            }}
          >
            <FiPlus size={15} /> {showAddDrawer ? 'Close Drawer' : 'Add Proxies'}
          </button>

          <button
            onClick={handleTestAll}
            disabled={testingAll}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '9px 16px',
              borderRadius: 8,
              background: 'rgba(56, 189, 248, 0.15)',
              border: '1px solid rgba(56, 189, 248, 0.3)',
              color: '#38bdf8',
              fontWeight: 600,
              fontSize: 13,
              cursor: testingAll ? 'not-allowed' : 'pointer'
            }}
          >
            <FiRefreshCw size={14} className={testingAll ? 'spin' : ''} />
            <span>{testingAll ? 'Testing Egress Nodes...' : 'Test All Proxies'}</span>
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 20 }}>
        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Total Pool Nodes</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#38bdf8', marginTop: 2 }}>{proxies.length}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Online (&lt;800ms)</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#10b981', marginTop: 2 }}>{onlineCount}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Degraded (&gt;800ms)</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#f59e0b', marginTop: 2 }}>{slowCount}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Offline / Error</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#ef4444', marginTop: 2 }}>{offlineCount}</div>
        </div>
      </div>

      {/* Bulk Add Drawer */}
      {showAddDrawer && (
        <div style={{
          background: 'rgba(15, 20, 34, 0.95)',
          border: '1px solid rgba(56, 189, 248, 0.3)',
          borderRadius: 12,
          padding: 20,
          marginBottom: 20
        }}>
          <h3 style={{ fontSize: 15, margin: '0 0 8px', fontWeight: 700 }}>
            Bulk Import Proxies
          </h3>
          <p style={{ margin: '0 0 12px', fontSize: 12, color: '#94a3b8' }}>
            Paste one proxy per line. Format: <code>http://user:pass@host:port</code> or <code>socks5://host:port</code>
          </p>

          <form onSubmit={handleAddProxies}>
            <textarea
              value={rawProxies}
              onChange={e => setRawProxies(e.target.value)}
              rows={4}
              placeholder="http://proxy1.example.com:8080&#10;socks5://user:pass@127.0.0.1:9050"
              style={{
                width: '100%',
                boxSizing: 'border-box',
                background: 'rgba(10, 14, 26, 0.8)',
                border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: 8,
                padding: 10,
                color: '#fff',
                fontFamily: 'monospace',
                fontSize: 12,
                marginBottom: 12
              }}
            />
            <div style={{ display: 'flex', gap: 10 }}>
              <button
                type="submit"
                disabled={adding}
                style={{
                  padding: '8px 16px',
                  borderRadius: 6,
                  background: '#1f6cc6',
                  color: '#fff',
                  border: 'none',
                  fontWeight: 600,
                  fontSize: 12,
                  cursor: 'pointer'
                }}
              >
                {adding ? 'Importing...' : 'Import to Pool'}
              </button>
              <button
                type="button"
                onClick={() => setShowAddDrawer(false)}
                style={{
                  padding: '8px 16px',
                  borderRadius: 6,
                  background: 'transparent',
                  border: '1px solid rgba(255,255,255,0.1)',
                  color: '#94a3b8',
                  fontSize: 12,
                  cursor: 'pointer'
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Proxies Table */}
      <div style={{
        background: 'rgba(15, 20, 34, 0.78)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: 12,
        padding: 20
      }}>
        {loading ? (
          <div style={{ textAlign: 'center', padding: '40px 0', color: '#94a3b8' }}>
            <FiRefreshCw className="spin" size={24} style={{ marginBottom: 8 }} />
            <div>Loading proxy pool...</div>
          </div>
        ) : proxies.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '40px 0', color: '#64748b' }}>
            No proxies in pool. Scraper will connect directly or use local Tor if available.
          </div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid rgba(255,255,255,0.1)', color: '#94a3b8', textAlign: 'left' }}>
                <th style={{ padding: '10px 12px' }}>Protocol</th>
                <th style={{ padding: '10px 12px' }}>Masked Endpoint</th>
                <th style={{ padding: '10px 12px' }}>Exit IP</th>
                <th style={{ padding: '10px 12px' }}>Latency</th>
                <th style={{ padding: '10px 12px' }}>Status</th>
                <th style={{ padding: '10px 12px', textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {proxies.map(p => (
                <tr key={p.id} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                  <td style={{ padding: '12px 12px', fontWeight: 700, color: '#38bdf8', textTransform: 'uppercase' }}>
                    {p.protocol || 'HTTP'}
                  </td>
                  <td style={{ padding: '12px 12px', fontFamily: 'monospace', color: '#e2e8f0' }}>
                    {p.masked_url || p.host || p.id}
                  </td>
                  <td style={{ padding: '12px 12px', color: '#94a3b8' }}>
                    {p.exit_ip || '—'}
                  </td>
                  <td style={{ padding: '12px 12px' }}>
                    {p.latency_ms !== undefined ? (
                      <span style={{
                        color: p.latency_ms < 500 ? '#10b981' : p.latency_ms < 1000 ? '#f59e0b' : '#ef4444',
                        fontWeight: 700
                      }}>
                        {p.latency_ms} ms
                      </span>
                    ) : 'Not tested'}
                  </td>
                  <td style={{ padding: '12px 12px' }}>
                    <span style={{
                      padding: '3px 8px',
                      borderRadius: 10,
                      fontSize: 11,
                      fontWeight: 700,
                      background: p.status === 'online' ? 'rgba(16, 185, 129, 0.2)' : 'rgba(239, 68, 68, 0.2)',
                      color: p.status === 'online' ? '#10b981' : '#ef4444'
                    }}>
                      {p.status || 'READY'}
                    </span>
                  </td>
                  <td style={{ padding: '12px 12px', textAlign: 'right' }}>
                    <div style={{ display: 'inline-flex', gap: 8 }}>
                      <button
                        onClick={() => handleTestSingle(p.id)}
                        style={{
                          padding: '4px 8px',
                          borderRadius: 4,
                          background: 'rgba(56,189,248,0.15)',
                          color: '#38bdf8',
                          border: 'none',
                          cursor: 'pointer',
                          fontSize: 11
                        }}
                      >
                        Test
                      </button>
                      <button
                        onClick={() => handleDelete(p.id)}
                        style={{
                          padding: '4px 8px',
                          borderRadius: 4,
                          background: 'rgba(239,68,68,0.15)',
                          color: '#ef4444',
                          border: 'none',
                          cursor: 'pointer',
                          fontSize: 11
                        }}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
