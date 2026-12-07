import React, { useState, useEffect } from 'react';
import { api } from '../api';
import {
  FiKey,
  FiUpload,
  FiTrash2,
  FiRefreshCw,
  FiCheckCircle,
  FiClock,
  FiAlertTriangle,
  FiFileText,
  FiShield
} from 'react-icons/fi';
import PageHeader from './ui/PageHeader';
import Button from './ui/Button';
import Chip from './ui/Chip';
import DataTable from './ui/DataTable';
import { EmptyState } from './ui/States';

export default function FleetCookiePool() {
  const [cookies, setCookies] = useState([]);
  const [leases, setLeases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploadPlatform, setUploadPlatform] = useState('instagram');
  const [uploading, setUploading] = useState(false);
  const [showUpload, setShowUpload] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [cRes, lRes] = await Promise.all([
        api.fleetGetCookies(),
        api.fleetGetCookieLeases()
      ]);

      let flattenedCookies = [];
      if (Array.isArray(cRes?.cookies)) {
        flattenedCookies = cRes.cookies;
      } else if (cRes && typeof cRes === 'object') {
        Object.entries(cRes).forEach(([plat, fileList]) => {
          if (plat !== 'cookies' && Array.isArray(fileList)) {
            fileList.forEach(f => {
              flattenedCookies.push({
                platform: plat,
                filename: f.name || f.filename,
                size_bytes: f.size_bytes,
                last_modified: f.modified || f.last_modified
              });
            });
          }
        });
      }
      setCookies(flattenedCookies);

      let flattenedLeases = [];
      if (Array.isArray(lRes?.leases)) {
        flattenedLeases = lRes.leases;
      } else if (lRes && typeof lRes === 'object') {
        Object.entries(lRes).forEach(([plat, leaseList]) => {
          if (plat !== 'leases' && Array.isArray(leaseList)) {
            leaseList.forEach(l => {
              flattenedLeases.push({
                platform: plat,
                filename: l.path || l.name,
                name: l.name,
                status: l.status,
                cooldown_remaining_sec: l.cooldown_remaining_sec || 0,
                use_count: l.use_count || 0,
                is_compromised: Boolean(l.is_compromised),
                worker_id: l.holder_worker_id || l.holder_pid || null,
                holder_job_id: l.holder_job_id
              });
            });
          }
        });
      }
      setLeases(flattenedLeases);
    } catch (err) {
      console.error('Failed to load cookie pool:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 8000);
    return () => clearInterval(interval);
  }, []);

  const handleDelete = async (platform, filename) => {
    if (!window.confirm(`Permanently delete session file ${filename} for ${platform}?`)) return;
    try {
      await api.fleetDeleteCookie(platform, filename);
      await loadData();
    } catch (err) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);
    formData.append('platform', uploadPlatform);

    try {
      const res = await fetch(`/api/fleet/cookies/upload`, {
        method: 'POST',
        body: formData
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setShowUpload(false);
      await loadData();
    } catch (err) {
      alert(`Upload error: ${err.message}`);
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const availableCount = leases.filter(l => l.status === 'available').length;
  const inUseCount = leases.filter(l => l.status === 'in_use').length;
  const coolingCount = leases.filter(l => l.status === 'cooling_down').length;
  const compromisedCount = leases.filter(l => l.is_compromised).length;

  const cookieColumns = [
    {
      key: 'platform',
      label: 'Platform',
      sortable: true,
      render: (row) => (
        <span style={{ fontWeight: 600, textTransform: 'capitalize', color: 'var(--text-primary)' }}>
          {row.platform}
        </span>
      )
    },
    {
      key: 'filename',
      label: 'Session File',
      sortable: true,
      render: (row) => (
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--text-primary)' }}>
          {row.filename}
        </span>
      )
    },
    {
      key: 'size_bytes',
      label: 'Size',
      align: 'right',
      render: (row) => (
        <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', fontSize: 11 }}>
          {row.size_bytes ? `${Math.round(row.size_bytes / 1024)} KB` : '—'}
        </span>
      )
    },
    {
      key: 'last_modified',
      label: 'Last Modified',
      sortable: true,
      render: (row) => (
        <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>
          {row.last_modified ? new Date(row.last_modified).toLocaleString() : '—'}
        </span>
      )
    },
    {
      key: 'status',
      label: 'Pool Status',
      render: (row) => {
        const matchingLease = leases.find(
          l => l.platform.toLowerCase() === row.platform.toLowerCase() &&
          (l.filename === row.filename || l.name === row.filename.replace(/\.txt$/, ''))
        );
        const leaseStatus = matchingLease ? matchingLease.status : 'available';
        const isCompromised = Boolean(matchingLease?.is_compromised);
        const useCount = matchingLease?.use_count ?? 0;

        if (isCompromised) {
          return <Chip variant="status" status="critical" label="Compromised" />;
        }
        if (leaseStatus === 'in_use') {
          return <Chip variant="status" status="running" label="Leased (In-use)" />;
        }
        if (leaseStatus === 'cooling_down') {
          return <Chip variant="status" status="warning" label={`Cooling (${matchingLease.cooldown_remaining_sec}s)`} />;
        }
        return <Chip variant="status" status="ok" label={`Ready (${useCount} runs)`} />;
      }
    },
    {
      key: 'actions',
      label: '',
      align: 'right',
      render: (row) => (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => handleDelete(row.platform, row.filename)}
          style={{ color: 'var(--critical)' }}
          title="Delete session file"
        >
          <FiTrash2 size={12} style={{ marginRight: 4 }} /> Delete
        </Button>
      )
    }
  ];

  return (
    <div style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}>
      {/* Canonical PageHeader */}
      <PageHeader
        title="Sessions & Cookies"
        subtitle="Session files grant account access. Handle as credentials."
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setShowUpload(!showUpload)}
            >
              <FiUpload size={12} style={{ marginRight: 6 }} />
              {showUpload ? 'Close upload' : 'Upload session'}
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={loadData}
              disabled={loading}
            >
              <FiRefreshCw size={12} className={loading ? 'spin' : ''} style={{ marginRight: 6 }} />
              Sync leases
            </Button>
          </div>
        }
      />

      {/* Upload Session Drawer */}
      {showUpload && (
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: 16,
          marginBottom: 20,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 16
        }}>
          <div>
            <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
              Upload Netscape Session File
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 2 }}>
              Export cookies via browser extension and upload plain .txt file into credentials pool.
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <select
              value={uploadPlatform}
              onChange={e => setUploadPlatform(e.target.value)}
              style={{
                background: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '6px 10px',
                color: 'var(--text-primary)',
                fontSize: 12
              }}
            >
              <option value="instagram">Instagram</option>
              <option value="x">X (Twitter)</option>
              <option value="facebook">Facebook</option>
              <option value="reddit">Reddit</option>
            </select>

            <label style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '6px 12px',
              borderRadius: 'var(--radius-sm)',
              background: 'var(--accent)',
              color: '#fff',
              fontWeight: 500,
              fontSize: 12,
              cursor: uploading ? 'not-allowed' : 'pointer'
            }}>
              <span>{uploading ? 'Uploading...' : 'Choose .txt file'}</span>
              <input
                type="file"
                accept=".txt"
                onChange={handleFileUpload}
                disabled={uploading}
                style={{ display: 'none' }}
              />
            </label>
          </div>
        </div>
      )}

      {/* Status Bar for Mutex Leases */}
      <div style={{
        background: 'var(--bg-surface)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)',
        padding: '12px 16px',
        marginBottom: 20,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 12
      }}>
        <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
          Session Lease Telemetry ({leases.length} tracked)
        </div>
        <div style={{ display: 'flex', gap: 16, fontSize: 12 }}>
          <span style={{ color: 'var(--ok)' }}>● Available: {availableCount}</span>
          <span style={{ color: 'var(--accent)' }}>● Leased: {inUseCount}</span>
          <span style={{ color: 'var(--warning)' }}>● Cooling: {coolingCount}</span>
          {compromisedCount > 0 && (
            <span style={{ color: 'var(--critical)' }}>● Compromised: {compromisedCount}</span>
          )}
        </div>
      </div>

      {/* Sessions DataTable */}
      <div style={{
        background: 'var(--bg-surface)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)',
        overflow: 'hidden'
      }}>
        {cookies.length === 0 && !loading ? (
          <EmptyState
            title="No session files registered"
            description="No Netscape cookie files found in sessions repository. Upload a session file to enable authenticated collection."
            action={
              <Button variant="primary" size="sm" onClick={() => setShowUpload(true)}>
                Upload first session
              </Button>
            }
          />
        ) : (
          <DataTable
            columns={cookieColumns}
            data={cookies}
            keyField="filename"
            emptyMessage="No session files registered in pool."
          />
        )}
      </div>
    </div>
  );
}
