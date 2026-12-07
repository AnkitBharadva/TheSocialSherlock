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
import PageHeader from './ui/PageHeader';
import Button from './ui/Button';
import Chip from './ui/Chip';
import DataTable from './ui/DataTable';
import KpiStrip from './ui/KpiStrip';
import { EmptyState } from './ui/States';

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

  const kpis = [
    { label: 'Total Egress Nodes', value: proxies.length },
    { label: 'Online (<800ms)', value: onlineCount, status: onlineCount > 0 ? 'ok' : 'neutral' },
    { label: 'Degraded (>800ms)', value: slowCount, status: slowCount > 0 ? 'warning' : 'neutral' },
    { label: 'Offline / Error', value: offlineCount, status: offlineCount > 0 ? 'critical' : 'neutral' },
  ];

  const proxyColumns = [
    {
      key: 'protocol',
      label: 'Protocol',
      sortable: true,
      render: (row) => (
        <span style={{ fontWeight: 600, textTransform: 'uppercase', color: 'var(--text-primary)', fontSize: 11 }}>
          {row.protocol || 'HTTP'}
        </span>
      )
    },
    {
      key: 'endpoint',
      label: 'Masked Endpoint',
      sortable: true,
      render: (row) => (
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--text-primary)' }}>
          {row.masked_url || row.host || row.id}
        </span>
      )
    },
    {
      key: 'exit_ip',
      label: 'Exit IP',
      render: (row) => (
        <span style={{ color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: 12 }}>
          {row.exit_ip || '—'}
        </span>
      )
    },
    {
      key: 'latency_ms',
      label: 'Latency',
      align: 'right',
      sortable: true,
      render: (row) => {
        if (row.latency_ms === undefined || row.latency_ms === null) {
          return <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>Not tested</span>;
        }
        const color = row.latency_ms < 500 ? 'var(--ok)' : row.latency_ms < 1000 ? 'var(--warning)' : 'var(--critical)';
        return (
          <span style={{ color, fontFamily: 'var(--font-mono)', fontSize: 12, fontWeight: 600 }}>
            {row.latency_ms} ms
          </span>
        );
      }
    },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (row) => {
        const isOnline = row.status === 'online';
        const isOffline = row.status === 'offline' || row.status === 'error';
        const statusType = isOnline ? 'ok' : isOffline ? 'critical' : 'neutral';
        return <Chip variant="status" status={statusType} label={row.status || 'Ready'} />;
      }
    },
    {
      key: 'actions',
      label: '',
      align: 'right',
      render: (row) => (
        <div style={{ display: 'inline-flex', gap: 6 }}>
          <Button variant="ghost" size="sm" onClick={() => handleTestSingle(row.id)}>
            Test
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => handleDelete(row.id)}
            style={{ color: 'var(--critical)' }}
          >
            Delete
          </Button>
        </div>
      )
    }
  ];

  return (
    <div style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}>
      {/* Canonical PageHeader */}
      <PageHeader
        title="Proxy & Egress"
        subtitle="Egress node rotation, latency telemetry, and anti-ban residential gateway pool"
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setShowAddDrawer(!showAddDrawer)}
            >
              <FiPlus size={12} style={{ marginRight: 6 }} />
              {showAddDrawer ? 'Close form' : 'Add proxies'}
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={handleTestAll}
              disabled={testingAll || proxies.length === 0}
            >
              <FiRefreshCw size={12} className={testingAll ? 'spin' : ''} style={{ marginRight: 6 }} />
              {testingAll ? 'Testing egress...' : 'Test all proxies'}
            </Button>
          </div>
        }
      />

      {/* KPI Strip */}
      {proxies.length > 0 && <KpiStrip items={kpis} style={{ marginBottom: 20 }} />}

      {/* Bulk Add Drawer */}
      {showAddDrawer && (
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: 16,
          marginBottom: 20
        }}>
          <h3 style={{ fontSize: 13, margin: '0 0 6px', fontWeight: 600, color: 'var(--text-primary)' }}>
            Import Egress Proxies
          </h3>
          <p style={{ margin: '0 0 10px', fontSize: 12, color: 'var(--text-secondary)' }}>
            Paste one proxy per line. Format: <code style={{ fontFamily: 'var(--font-mono)' }}>http://user:pass@host:port</code> or <code style={{ fontFamily: 'var(--font-mono)' }}>socks5://host:port</code>
          </p>

          <form onSubmit={handleAddProxies}>
            <textarea
              value={rawProxies}
              onChange={e => setRawProxies(e.target.value)}
              rows={3}
              placeholder="http://proxy1.example.com:8080&#10;socks5://user:pass@127.0.0.1:9050"
              style={{
                width: '100%',
                boxSizing: 'border-box',
                background: 'var(--bg-surface-2)',
                border: '1px solid var(--border-strong)',
                borderRadius: 'var(--radius-sm)',
                padding: '8px 10px',
                color: 'var(--text-primary)',
                fontFamily: 'var(--font-mono)',
                fontSize: 12,
                marginBottom: 10,
                outline: 'none'
              }}
            />
            <div style={{ display: 'flex', gap: 8 }}>
              <Button type="submit" variant="primary" size="sm" disabled={adding || !rawProxies.trim()}>
                {adding ? 'Importing...' : 'Import to pool'}
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={() => setShowAddDrawer(false)}>
                Cancel
              </Button>
            </div>
          </form>
        </div>
      )}

      {/* Proxies Table */}
      <div style={{
        background: 'var(--bg-surface)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)',
        overflow: 'hidden'
      }}>
        {proxies.length === 0 && !loading ? (
          <EmptyState
            title="No proxies configured"
            description="The collection engine connects directly or via local gateway. Add proxies to enable residential IP rotation."
            action={
              <Button variant="primary" size="sm" onClick={() => setShowAddDrawer(true)}>
                Add your first proxy
              </Button>
            }
          />
        ) : (
          <DataTable
            columns={proxyColumns}
            data={proxies}
            keyField="id"
            emptyMessage="No proxies registered in pool."
          />
        )}
      </div>
    </div>
  );
}
