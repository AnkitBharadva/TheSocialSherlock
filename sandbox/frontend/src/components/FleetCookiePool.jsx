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
      setCookies(cRes.cookies || []);
      setLeases(lRes.leases || []);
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
        <div style={{ fontSize: 12, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase', marginBottom: 10 }}>
          Real-Time Mutex Leases ({leases.length})
        </div>

        {leases.length === 0 ? (
          <div style={{ color: '#64748b', fontSize: 13 }}>
            All session cookies are idle in pool. No active thread leases held.
          </div>
        ) : (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            {leases.map((l, idx) => (
              <div
                key={idx}
                style={{
                  padding: '8px 12px',
                  borderRadius: 8,
                  background: 'rgba(56, 189, 248, 0.1)',
                  border: '1px solid rgba(56, 189, 248, 0.3)',
                  fontSize: 12,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8
                }}
              >
                <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#38bdf8' }}></span>
                <strong style={{ color: '#f8fafc' }}>{l.platform}:</strong>
                <span style={{ color: '#cbd5e1' }}>{l.filename}</span>
                <span style={{ color: '#94a3b8', fontSize: 10 }}>held by worker {l.worker_id || '1'}</span>
              </div>
            ))}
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
              {cookies.map((c, i) => (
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
                    {c.last_modified || '—'}
                  </td>
                  <td style={{ padding: '12px 12px' }}>
                    <span style={{
                      padding: '3px 8px',
                      borderRadius: 10,
                      fontSize: 10,
                      fontWeight: 700,
                      background: 'rgba(16, 185, 129, 0.2)',
                      color: '#10b981'
                    }}>
                      ACTIVE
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
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
