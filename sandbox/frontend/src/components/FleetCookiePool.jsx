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

export default function FleetCookiePool() {
  const [cookies, setCookies] = useState([]);
  const [leases, setLeases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploadPlatform, setUploadPlatform] = useState('instagram');
  const [uploading, setUploading] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [cRes, lRes] = await Promise.all([
        api.fleetGetCookies(),
        api.fleetGetCookieLeases()
      ]);

      // Normalize cookies response: either { cookies: [...] } or { facebook: [...], instagram: [...] }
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

      // Normalize leases response: either { leases: [...] } or { facebook: [...], instagram: [...] }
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
    const interval = setInterval(loadData, 6000);
    return () => clearInterval(interval);
  }, []);

  const handleDelete = async (platform, filename) => {
    if (!window.confirm(`Delete cookie ${filename} for ${platform}?`)) return;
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
      alert(`Cookie ${file.name} uploaded successfully for ${uploadPlatform}`);
      await loadData();
    } catch (err) {
      alert(`Upload error: ${err.message}`);
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Top Banner */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiKey color="#38bdf8" /> Osam Session Cookie Pool & Mutex Leases
          </h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Thread-safe Netscape session files, per-platform rotation mutexes, and bot challenge cooldowns.
          </p>
        </div>

        <button
          onClick={loadData}
          disabled={loading}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            padding: '8px 14px',
            borderRadius: 8,
            background: 'rgba(255,255,255,0.04)',
            border: '1px solid rgba(255,255,255,0.1)',
            color: '#cbd5e1',
            fontSize: 12,
            fontWeight: 600,
            cursor: 'pointer'
          }}
        >
          <FiRefreshCw size={13} className={loading ? 'spin' : ''} />
          <span>Sync Leases</span>
        </button>
      </div>

      {/* Upload Drawer Card */}
      <div style={{
        background: 'rgba(15, 20, 34, 0.78)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: 12,
        padding: 18,
        marginBottom: 20,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 16
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <FiUpload size={22} color="#38bdf8" />
          <div>
            <div style={{ fontSize: 14, fontWeight: 700 }}>Upload Netscape Cookie File</div>
            <div style={{ fontSize: 12, color: '#94a3b8' }}>
              Export cookies via browser extension ("Get cookies.txt LOCALLY") and upload to pool.
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <select
            value={uploadPlatform}
            onChange={e => setUploadPlatform(e.target.value)}
            style={{
              background: 'rgba(10, 14, 26, 0.8)',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: 6,
              padding: '8px 12px',
              color: '#fff',
              fontSize: 13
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
            padding: '8px 16px',
            borderRadius: 6,
            background: '#1f6cc6',
            color: '#fff',
            fontWeight: 600,
            fontSize: 13,
            cursor: uploading ? 'not-allowed' : 'pointer'
          }}>
            <span>{uploading ? 'Uploading...' : 'Choose .txt File'}</span>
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

      {/* Cookie Mutex Lease Strip */}
      <div style={{
        background: 'rgba(15, 20, 34, 0.78)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: 12,
        padding: 16,
        marginBottom: 20
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>
            Real-Time Mutex Leases ({leases.length})
          </div>
          <div style={{ display: 'flex', gap: 12, fontSize: 12 }}>
            <span style={{ color: '#10b981' }}>● Available: {leases.filter(l => l.status === 'available').length}</span>
            <span style={{ color: '#38bdf8' }}>● In-Use: {leases.filter(l => l.status === 'in_use').length}</span>
            <span style={{ color: '#f59e0b' }}>● Cooling: {leases.filter(l => l.status === 'cooling_down').length}</span>
            {leases.some(l => l.is_compromised) && (
              <span style={{ color: '#ef4444' }}>● Compromised: {leases.filter(l => l.is_compromised).length}</span>
            )}
          </div>
        </div>

        {leases.length === 0 ? (
          <div style={{ color: '#64748b', fontSize: 13 }}>
            No registered cookies in the mutex lease pool.
          </div>
        ) : (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            {leases.map((l, idx) => {
              const isBusy = l.status === 'in_use';
              const isCooling = l.status === 'cooling_down';
              const isComp = l.is_compromised;
              const badgeBg = isBusy ? 'rgba(56, 189, 248, 0.15)' : isCooling ? 'rgba(245, 158, 11, 0.15)' : isComp ? 'rgba(239, 68, 68, 0.15)' : 'rgba(16, 185, 129, 0.1)';
              const badgeBorder = isBusy ? 'rgba(56, 189, 248, 0.4)' : isCooling ? 'rgba(245, 158, 11, 0.4)' : isComp ? 'rgba(239, 68, 68, 0.4)' : 'rgba(16, 185, 129, 0.3)';
              const dotColor = isBusy ? '#38bdf8' : isCooling ? '#f59e0b' : isComp ? '#ef4444' : '#10b981';

              return (
                <div
                  key={idx}
                  style={{
                    padding: '8px 12px',
                    borderRadius: 8,
                    background: badgeBg,
                    border: `1px solid ${badgeBorder}`,
                    fontSize: 12,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8
                  }}
                >
                  <span style={{ width: 7, height: 7, borderRadius: '50%', background: dotColor }}></span>
                  <strong style={{ color: '#f8fafc', textTransform: 'uppercase' }}>{l.platform}:</strong>
                  <span style={{ color: '#cbd5e1', fontFamily: 'monospace' }}>{l.filename}</span>
                  <span style={{ color: dotColor, fontSize: 10, fontWeight: 700, textTransform: 'uppercase' }}>
                    {isBusy ? `HELD (Worker ${l.worker_id || 'active'})` : isCooling ? `COOLING (${l.cooldown_remaining_sec}s)` : isComp ? 'COMPROMISED' : `READY (${l.use_count} runs)`}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Cookies Inventory Table */}
      <div style={{
        background: 'rgba(15, 20, 34, 0.78)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: 12,
        padding: 20
      }}>
        <h3 style={{ fontSize: 15, margin: '0 0 14px', fontWeight: 700 }}>
          Archived Session Cookie Files ({cookies.length})
        </h3>

        {loading ? (
          <div style={{ textAlign: 'center', padding: '30px 0', color: '#94a3b8' }}>
            <FiRefreshCw className="spin" size={24} style={{ marginBottom: 8 }} />
            <div>Loading session cookie repository...</div>
          </div>
        ) : cookies.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '30px 0', color: '#64748b' }}>
            No Netscape cookie files found in `sessions/` or `Cookies/`.
          </div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid rgba(255,255,255,0.1)', color: '#94a3b8', textAlign: 'left' }}>
                <th style={{ padding: '10px 12px' }}>Platform</th>
                <th style={{ padding: '10px 12px' }}>Filename</th>
                <th style={{ padding: '10px 12px' }}>File Size</th>
                <th style={{ padding: '10px 12px' }}>Last Modified</th>
                <th style={{ padding: '10px 12px' }}>Pool Status</th>
                <th style={{ padding: '10px 12px', textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {cookies.map((c, i) => {
                const matchingLease = leases.find(
                  l => l.platform.toLowerCase() === c.platform.toLowerCase() &&
                  (l.filename === c.filename || l.name === c.filename.replace(/\.txt$/, ''))
                );
                const leaseStatus = matchingLease ? matchingLease.status : 'available';
                const isCompromised = Boolean(matchingLease?.is_compromised);
                const useCount = matchingLease?.use_count ?? 0;

                return (
                  <tr key={i} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                    <td style={{ padding: '12px 12px', fontWeight: 700, textTransform: 'capitalize', color: '#38bdf8' }}>
                      {c.platform}
                    </td>
                    <td style={{ padding: '12px 12px', fontFamily: 'monospace', color: '#e2e8f0' }}>
                      {c.filename}
                    </td>
                    <td style={{ padding: '12px 12px', color: '#94a3b8' }}>
                      {c.size_bytes ? `${Math.round(c.size_bytes / 1024)} KB` : '—'}
                    </td>
                    <td style={{ padding: '12px 12px', color: '#94a3b8' }}>
                      {c.last_modified ? new Date(c.last_modified).toLocaleString() : '—'}
                    </td>
                    <td style={{ padding: '12px 12px' }}>
                      <span style={{
                        padding: '3px 8px',
                        borderRadius: 10,
                        fontSize: 10,
                        fontWeight: 700,
                        background: isCompromised
                          ? 'rgba(239, 68, 68, 0.2)'
                          : leaseStatus === 'in_use'
                          ? 'rgba(56, 189, 248, 0.2)'
                          : leaseStatus === 'cooling_down'
                          ? 'rgba(245, 158, 11, 0.2)'
                          : 'rgba(16, 185, 129, 0.2)',
                        color: isCompromised
                          ? '#ef4444'
                          : leaseStatus === 'in_use'
                          ? '#38bdf8'
                          : leaseStatus === 'cooling_down'
                          ? '#f59e0b'
                          : '#10b981'
                      }}>
                        {isCompromised
                          ? 'COMPROMISED'
                          : leaseStatus === 'in_use'
                          ? 'LEASED / IN-USE'
                          : leaseStatus === 'cooling_down'
                          ? 'COOLING DOWN'
                          : `READY (${useCount} runs)`}
                      </span>
                    </td>
                    <td style={{ padding: '12px 12px', textAlign: 'right' }}>
                      <button
                        onClick={() => handleDelete(c.platform, c.filename)}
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
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
