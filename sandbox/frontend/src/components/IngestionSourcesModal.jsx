import React, { useState, useEffect } from 'react';
import {
  FiSliders,
  FiPlus,
  FiTrash2,
  FiCheck,
  FiX,
  FiRefreshCw,
  FiGlobe,
  FiRadio,
  FiExternalLink,
  FiAlertCircle
} from 'react-icons/fi';

const PLATFORM_CONFIG = {
  all: { label: 'All Streams', icon: '🌐', color: '#94a3b8' },
  telegram: { label: 'Telegram', icon: '✈️', color: '#38bdf8', placeholder: 'Channel handle (e.g. ani_news, spectatorindex, rtnews)' },
  youtube: { label: 'YouTube', icon: '▶️', color: '#ef4444', placeholder: 'Channel ID (UC...) or search query (e.g. world news today)' },
  reddit: { label: 'Reddit', icon: '🔴', color: '#f97316', placeholder: 'Subreddit(s) (e.g. technology+worldnews or r/india)' },
  x: { label: 'Twitter / X', icon: '𝕏', color: '#e2e8f0', placeholder: 'City / Metro or Trends24 URL (e.g. delhi, mumbai, united-states)' },
  google_trends: { label: 'Google Trends', icon: '📈', color: '#10b981', placeholder: 'Country code (e.g. IN, US, GB, DE)' },
  press: { label: 'News Wires', icon: '📰', color: '#a855f7', placeholder: 'RSS URL or topic search query' },
};

export default function IngestionSourcesModal({ isOpen, onClose, onSweepTriggered }) {
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('all');
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  // New Source Form State
  const [showAddForm, setShowAddForm] = useState(false);
  const [newPlatform, setNewPlatform] = useState('telegram');
  const [newName, setNewName] = useState('');
  const [newTarget, setNewTarget] = useState('');
  const [newCategory, setNewCategory] = useState('General');
  const [adding, setAdding] = useState(false);
  const [sweeping, setSweeping] = useState(false);

  const fetchSources = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetch('/api/trends/sources');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setSources(data.sources || []);
    } catch (err) {
      console.error('Failed to load sources:', err);
      setError('Failed to load ingestion sources from server.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchSources();
      setSuccessMsg(null);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const filteredSources = activeTab === 'all'
    ? sources
    : sources.filter(s => s.platform === activeTab);

  const totalEnabled = sources.filter(s => s.enabled).length;

  const handleToggle = async (sourceId, currentEnabled) => {
    try {
      const res = await fetch(`/api/trends/sources/${sourceId}/toggle`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: !currentEnabled })
      });
      if (!res.ok) throw new Error('Toggle failed');
      const data = await res.json();
      setSources(prev => prev.map(s => s.id === sourceId ? { ...s, enabled: data.source.enabled } : s));
    } catch (err) {
      console.error(err);
      setError('Failed to toggle source state');
    }
  };

  const handleDelete = async (sourceId, sourceName) => {
    if (!window.confirm(`Remove "${sourceName}" from ingestion fleet?`)) return;
    try {
      const res = await fetch(`/api/trends/sources/${sourceId}`, {
        method: 'DELETE'
      });
      if (!res.ok) throw new Error('Delete failed');
      setSources(prev => prev.filter(s => s.id !== sourceId));
      setSuccessMsg(`Removed "${sourceName}"`);
      setTimeout(() => setSuccessMsg(null), 3000);
    } catch (err) {
      console.error(err);
      setError('Failed to delete source');
    }
  };

  const handleAddSource = async (e) => {
    e.preventDefault();
    if (!newTarget.trim()) {
      setError('Please provide a channel handle, ID, or query.');
      return;
    }

    try {
      setAdding(true);
      setError(null);
      const res = await fetch('/api/trends/sources', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          platform: newPlatform,
          name: newName.trim() || newTarget.trim(),
          target: newTarget.trim(),
          category: newCategory.trim() || 'General',
          enabled: true
        })
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Failed to add source');
      }

      const data = await res.json();
      setSources(prev => [...prev, data.source]);
      setSuccessMsg(`Successfully added ${newPlatform.toUpperCase()} source: ${data.source.name}`);
      setNewName('');
      setNewTarget('');
      setShowAddForm(false);
      setTimeout(() => setSuccessMsg(null), 3500);
    } catch (err) {
      console.error(err);
      setError(err.message || 'Failed to add source');
    } finally {
      setAdding(false);
    }
  };

  const handleResetDefaults = async () => {
    if (!window.confirm('Reset all ingestion channels back to the default OSINT fleet? Any custom channels will be restored to defaults.')) return;
    try {
      setLoading(true);
      const res = await fetch('/api/trends/sources/reset', { method: 'POST' });
      if (!res.ok) throw new Error('Reset failed');
      const data = await res.json();
      setSources(data.sources || []);
      setSuccessMsg('Reset to default ingestion fleet.');
      setTimeout(() => setSuccessMsg(null), 3000);
    } catch (err) {
      console.error(err);
      setError('Failed to reset sources');
    } finally {
      setLoading(false);
    }
  };

  const handleRunSweepNow = async () => {
    try {
      setSweeping(true);
      const res = await fetch('/api/trends/refresh', { method: 'POST' });
      if (!res.ok) throw new Error('Refresh failed');
      if (onSweepTriggered) onSweepTriggered();
      setSuccessMsg('Sweep completed! Radar updated with active channels.');
      setTimeout(() => setSuccessMsg(null), 4000);
    } catch (err) {
      console.error(err);
      setError('Failed to trigger sweep');
    } finally {
      setSweeping(false);
    }
  };

  return (
    <div style={{
      position: 'fixed',
      inset: 0,
      background: 'rgba(10, 15, 29, 0.85)',
      backdropFilter: 'blur(8px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 9999,
      padding: 20
    }}>
      <div style={{
        background: '#0f172a',
        border: '1px solid rgba(56, 189, 248, 0.25)',
        boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.7), 0 0 30px rgba(56, 189, 248, 0.15)',
        borderRadius: 16,
        width: '100%',
        maxWidth: 920,
        maxHeight: '90vh',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        color: '#e2e8f0',
        fontFamily: 'Inter, system-ui, sans-serif'
      }}>
        {/* Modal Header */}
        <div style={{
          padding: '20px 24px',
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: 'linear-gradient(90deg, rgba(30, 41, 59, 0.6) 0%, rgba(15, 23, 42, 0.8) 100%)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{
              width: 40,
              height: 40,
              borderRadius: 10,
              background: 'rgba(56, 189, 248, 0.15)',
              border: '1px solid rgba(56, 189, 248, 0.3)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#38bdf8'
            }}>
              <FiSliders size={20} />
            </div>
            <div>
              <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800, color: '#f8fafc', letterSpacing: '-0.02em' }}>
                Ingestion Stream Fleet Manager
              </h2>
              <p style={{ margin: '2px 0 0 0', fontSize: 12, color: '#94a3b8' }}>
                Configure real-time monitoring channels across Telegram, YouTube, Reddit, X, and News Wires.
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span style={{
              fontSize: 12,
              fontWeight: 700,
              padding: '4px 10px',
              borderRadius: 20,
              background: 'rgba(16, 185, 129, 0.15)',
              color: '#10b981',
              border: '1px solid rgba(16, 185, 129, 0.3)'
            }}>
              ● {totalEnabled} / {sources.length} Active
            </span>
            <button
              onClick={onClose}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#94a3b8',
                cursor: 'pointer',
                padding: 6,
                borderRadius: 6,
                display: 'flex'
              }}
            >
              <FiX size={20} />
            </button>
          </div>
        </div>

        {/* Feedback Banners */}
        {error && (
          <div style={{
            background: 'rgba(239, 68, 68, 0.15)',
            borderLeft: '4px solid #ef4444',
            padding: '10px 20px',
            fontSize: 13,
            color: '#fca5a5',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <FiAlertCircle size={16} />
              <span>{error}</span>
            </div>
            <button onClick={() => setError(null)} style={{ background: 'none', border: 'none', color: '#fca5a5', cursor: 'pointer' }}>×</button>
          </div>
        )}

        {successMsg && (
          <div style={{
            background: 'rgba(16, 185, 129, 0.15)',
            borderLeft: '4px solid #10b981',
            padding: '10px 20px',
            fontSize: 13,
            color: '#86efac',
            display: 'flex',
            alignItems: 'center',
            gap: 8
          }}>
            <FiCheck size={16} />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Platform Filter Tabs */}
        <div style={{
          display: 'flex',
          gap: 6,
          padding: '12px 24px',
          background: 'rgba(15, 23, 42, 0.6)',
          borderBottom: '1px solid rgba(255, 255, 255, 0.06)',
          overflowX: 'auto'
        }}>
          {Object.entries(PLATFORM_CONFIG).map(([key, cfg]) => {
            const count = key === 'all'
              ? sources.length
              : sources.filter(s => s.platform === key).length;
            const isSelected = activeTab === key;

            return (
              <button
                key={key}
                onClick={() => setActiveTab(key)}
                style={{
                  background: isSelected ? 'rgba(56, 189, 248, 0.15)' : 'rgba(30, 41, 59, 0.4)',
                  color: isSelected ? '#38bdf8' : '#94a3b8',
                  border: isSelected ? '1px solid rgba(56, 189, 248, 0.4)' : '1px solid rgba(255, 255, 255, 0.05)',
                  padding: '6px 14px',
                  borderRadius: 8,
                  fontSize: 12,
                  fontWeight: 600,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  whiteSpace: 'nowrap',
                  transition: 'all 0.15s'
                }}
              >
                <span>{cfg.icon}</span>
                <span>{cfg.label}</span>
                <span style={{
                  fontSize: 10,
                  padding: '1px 6px',
                  borderRadius: 10,
                  background: isSelected ? 'rgba(56, 189, 248, 0.3)' : 'rgba(255, 255, 255, 0.08)',
                  color: isSelected ? '#ffffff' : '#64748b'
                }}>
                  {count}
                </span>
              </button>
            );
          })}
        </div>

        {/* Action Toolbar: Add Channel Button & Quick Controls */}
        <div style={{
          padding: '12px 24px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: 'rgba(30, 41, 59, 0.2)',
          borderBottom: '1px solid rgba(255, 255, 255, 0.05)'
        }}>
          <div style={{ fontSize: 13, color: '#94a3b8' }}>
            Showing <strong>{filteredSources.length}</strong> {activeTab === 'all' ? 'channels across all platforms' : `${activeTab.toUpperCase()} channels`}
          </div>

          <button
            onClick={() => setShowAddForm(prev => !prev)}
            style={{
              background: showAddForm ? 'rgba(239, 68, 68, 0.15)' : 'linear-gradient(135deg, #0ea5e9 0%, #0284c7 100%)',
              color: showAddForm ? '#fca5a5' : '#ffffff',
              border: showAddForm ? '1px solid rgba(239, 68, 68, 0.3)' : 'none',
              padding: '7px 16px',
              borderRadius: 8,
              fontSize: 12,
              fontWeight: 700,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              boxShadow: showAddForm ? 'none' : '0 2px 8px rgba(14, 165, 233, 0.35)'
            }}
          >
            {showAddForm ? <FiX size={14} /> : <FiPlus size={14} />}
            <span>{showAddForm ? 'Cancel' : '+ Add New Stream Channel'}</span>
          </button>
        </div>

        {/* Add Source Form Card */}
        {showAddForm && (
          <form
            onSubmit={handleAddSource}
            style={{
              margin: '16px 24px',
              padding: 18,
              background: 'rgba(30, 41, 59, 0.7)',
              border: '1px solid rgba(56, 189, 248, 0.3)',
              borderRadius: 12,
              display: 'grid',
              gridTemplateColumns: '140px 1fr 1.5fr 120px 100px',
              gap: 12,
              alignItems: 'end'
            }}
          >
            <div>
              <label style={{ display: 'block', fontSize: 11, fontWeight: 700, color: '#94a3b8', marginBottom: 6 }}>PLATFORM</label>
              <select
                value={newPlatform}
                onChange={e => setNewPlatform(e.target.value)}
                style={{
                  width: '100%',
                  background: '#0f172a',
                  border: '1px solid rgba(255, 255, 255, 0.15)',
                  color: '#f8fafc',
                  padding: '8px 10px',
                  borderRadius: 6,
                  fontSize: 12
                }}
              >
                <option value="telegram">✈️ Telegram</option>
                <option value="youtube">▶️ YouTube</option>
                <option value="reddit">🔴 Reddit</option>
                <option value="x">𝕏 Twitter / X</option>
                <option value="google_trends">📈 Google Trends</option>
                <option value="press">📰 News Wires</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, fontWeight: 700, color: '#94a3b8', marginBottom: 6 }}>NAME / LABEL</label>
              <input
                type="text"
                placeholder="e.g. ANI News"
                value={newName}
                onChange={e => setNewName(e.target.value)}
                style={{
                  width: '100%',
                  background: '#0f172a',
                  border: '1px solid rgba(255, 255, 255, 0.15)',
                  color: '#f8fafc',
                  padding: '8px 10px',
                  borderRadius: 6,
                  fontSize: 12
                }}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, fontWeight: 700, color: '#94a3b8', marginBottom: 6 }}>
                TARGET / HANDLE / QUERY
              </label>
              <input
                type="text"
                placeholder={PLATFORM_CONFIG[newPlatform]?.placeholder || 'Target identifier'}
                value={newTarget}
                onChange={e => setNewTarget(e.target.value)}
                style={{
                  width: '100%',
                  background: '#0f172a',
                  border: '1px solid rgba(56, 189, 248, 0.4)',
                  color: '#f8fafc',
                  padding: '8px 10px',
                  borderRadius: 6,
                  fontSize: 12
                }}
                required
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, fontWeight: 700, color: '#94a3b8', marginBottom: 6 }}>CATEGORY</label>
              <input
                type="text"
                placeholder="e.g. India"
                value={newCategory}
                onChange={e => setNewCategory(e.target.value)}
                style={{
                  width: '100%',
                  background: '#0f172a',
                  border: '1px solid rgba(255, 255, 255, 0.15)',
                  color: '#f8fafc',
                  padding: '8px 10px',
                  borderRadius: 6,
                  fontSize: 12
                }}
              />
            </div>

            <button
              type="submit"
              disabled={adding}
              style={{
                background: '#10b981',
                color: '#ffffff',
                border: 'none',
                padding: '9px 14px',
                borderRadius: 6,
                fontWeight: 700,
                fontSize: 12,
                cursor: adding ? 'not-allowed' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 4
              }}
            >
              {adding ? 'Adding...' : 'Save'}
            </button>
          </form>
        )}

        {/* Sources List Table */}
        <div style={{
          flex: 1,
          overflowY: 'auto',
          padding: '8px 24px 24px 24px'
        }}>
          {loading ? (
            <div style={{ textAlign: 'center', padding: '50px 0', color: '#94a3b8' }}>
              <FiRefreshCw className="spin" size={24} style={{ marginBottom: 12 }} />
              <div>Loading configured sources...</div>
            </div>
          ) : filteredSources.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '60px 0', color: '#64748b' }}>
              <div style={{ fontSize: 32, marginBottom: 8 }}>📭</div>
              <div style={{ fontSize: 14, fontWeight: 600 }}>No sources found in this category</div>
              <div style={{ fontSize: 12, marginTop: 4 }}>Click "+ Add New Stream Channel" to add one!</div>
            </div>
          ) : (
            <div style={{ display: 'grid', gap: 8 }}>
              {filteredSources.map(s => {
                const pConfig = PLATFORM_CONFIG[s.platform] || PLATFORM_CONFIG.all;
                return (
                  <div
                    key={s.id}
                    style={{
                      background: s.enabled ? 'rgba(30, 41, 59, 0.45)' : 'rgba(15, 23, 42, 0.4)',
                      border: s.enabled ? '1px solid rgba(255, 255, 255, 0.08)' : '1px solid rgba(255, 255, 255, 0.03)',
                      borderRadius: 10,
                      padding: '12px 16px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      opacity: s.enabled ? 1 : 0.55,
                      transition: 'all 0.15s'
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                      {/* Platform Icon Badge */}
                      <div style={{
                        width: 34,
                        height: 34,
                        borderRadius: 8,
                        background: 'rgba(255, 255, 255, 0.05)',
                        border: `1px solid ${pConfig.color}40`,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: 16
                      }}>
                        {pConfig.icon}
                      </div>

                      {/* Source Info */}
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <span style={{ fontSize: 14, fontWeight: 700, color: '#f1f5f9' }}>
                            {s.name}
                          </span>
                          <span style={{
                            fontSize: 10,
                            textTransform: 'uppercase',
                            fontWeight: 700,
                            padding: '2px 6px',
                            borderRadius: 4,
                            background: 'rgba(255, 255, 255, 0.06)',
                            color: '#94a3b8'
                          }}>
                            {s.target_type || 'channel'}
                          </span>
                          {s.category && (
                            <span style={{
                              fontSize: 10,
                              padding: '2px 6px',
                              borderRadius: 4,
                              background: 'rgba(56, 189, 248, 0.1)',
                              color: '#38bdf8'
                            }}>
                              {s.category}
                            </span>
                          )}
                        </div>
                        <div style={{ fontSize: 11, color: '#64748b', marginTop: 2, fontFamily: 'monospace' }}>
                          {s.target}
                        </div>
                      </div>
                    </div>

                    {/* Controls: Enable Toggle & Delete */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                      {/* Toggle Button */}
                      <button
                        onClick={() => handleToggle(s.id, s.enabled)}
                        title={s.enabled ? 'Click to Disable' : 'Click to Enable'}
                        style={{
                          background: s.enabled ? 'rgba(16, 185, 129, 0.15)' : 'rgba(100, 116, 139, 0.15)',
                          border: s.enabled ? '1px solid rgba(16, 185, 129, 0.4)' : '1px solid rgba(100, 116, 139, 0.3)',
                          color: s.enabled ? '#10b981' : '#64748b',
                          padding: '5px 12px',
                          borderRadius: 20,
                          fontSize: 11,
                          fontWeight: 700,
                          cursor: 'pointer',
                          display: 'flex',
                          alignItems: 'center',
                          gap: 5
                        }}
                      >
                        <span style={{
                          width: 7,
                          height: 7,
                          borderRadius: '50%',
                          background: s.enabled ? '#10b981' : '#64748b'
                        }} />
                        <span>{s.enabled ? 'Active' : 'Disabled'}</span>
                      </button>

                      {/* Delete Button */}
                      <button
                        onClick={() => handleDelete(s.id, s.name)}
                        title="Delete Source"
                        style={{
                          background: 'transparent',
                          border: 'none',
                          color: '#64748b',
                          cursor: 'pointer',
                          padding: 6,
                          borderRadius: 6,
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          transition: 'color 0.15s'
                        }}
                        onMouseEnter={e => e.currentTarget.style.color = '#ef4444'}
                        onMouseLeave={e => e.currentTarget.style.color = '#64748b'}
                      >
                        <FiTrash2 size={15} />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div style={{
          padding: '16px 24px',
          borderTop: '1px solid rgba(255, 255, 255, 0.08)',
          background: 'rgba(15, 23, 42, 0.8)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center'
        }}>
          <button
            onClick={handleResetDefaults}
            style={{
              background: 'transparent',
              border: '1px solid rgba(255, 255, 255, 0.15)',
              color: '#94a3b8',
              padding: '8px 14px',
              borderRadius: 8,
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            Reset to Default Fleet
          </button>

          <div style={{ display: 'flex', gap: 10 }}>
            <button
              onClick={handleRunSweepNow}
              disabled={sweeping}
              style={{
                background: 'linear-gradient(135deg, #10b981 0%, #059669 100%)',
                color: '#ffffff',
                border: 'none',
                padding: '8px 18px',
                borderRadius: 8,
                fontSize: 12,
                fontWeight: 700,
                cursor: sweeping ? 'not-allowed' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                boxShadow: '0 2px 10px rgba(16, 185, 129, 0.3)'
              }}
            >
              <FiRefreshCw size={13} className={sweeping ? 'spin' : ''} />
              <span>{sweeping ? 'Scanning Active Streams...' : 'Run Sweep with Active Channels'}</span>
            </button>

            <button
              onClick={onClose}
              style={{
                background: 'rgba(30, 41, 59, 0.8)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                color: '#e2e8f0',
                padding: '8px 18px',
                borderRadius: 8,
                fontSize: 12,
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
