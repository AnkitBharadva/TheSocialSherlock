import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, getUser } from '../api';
import {
  FiTarget,
  FiPlus,
  FiPlay,
  FiTrash2,
  FiRefreshCw,
  FiUser,
  FiBriefcase,
  FiHash,
  FiGlobe,
  FiExternalLink
} from 'react-icons/fi';
import PageHeader from './ui/PageHeader';
import Button from './ui/Button';
import Chip from './ui/Chip';
import DataTable from './ui/DataTable';
import Inspector from './ui/Inspector';
import { EmptyState } from './ui/States';

export default function TargetRegistry() {
  const [targets, setTargets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showAddDrawer, setShowAddDrawer] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Form State
  const [label, setLabel] = useState('');
  const [targetType, setTargetType] = useState('person');
  const [platform, setPlatform] = useState('web');
  const [url, setUrl] = useState('');
  const [keywords, setKeywords] = useState('');

  const navigate = useNavigate();
  const user = getUser();
  const canWrite = user?.role === 'superuser' || user?.role === 'analyst';

  const loadTargets = async () => {
    setLoading(true);
    try {
      const data = await api.getTargets('active_only=false');
      setTargets(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Failed to load targets:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTargets();
  }, []);

  const handleAddTarget = async (e) => {
    e.preventDefault();
    if (!url.trim()) return;
    setSubmitting(true);
    try {
      await api.createTarget({
        url: url.trim(),
        platform,
        label: label.trim() || null,
        target_type: targetType,
        keywords: keywords.trim() || null
      });
      setUrl('');
      setLabel('');
      setKeywords('');
      setShowAddDrawer(false);
      await loadTargets();
    } catch (err) {
      alert(`Failed to add target: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleScanTarget = async (t) => {
    try {
      const res = await api.triggerScan({ target_id: t.id, url: t.url });
      alert(`Collection scheduled! Scan ID: ${res.scan_id}`);
    } catch (err) {
      alert(`Scan failed: ${err.message}`);
    }
  };

  const handleDeleteTarget = async (id, targetName) => {
    if (!window.confirm(`Deactivate monitoring for target "${targetName || id}"? Continuous scans will stop.`)) return;
    try {
      await api.deleteTarget(id);
      await loadTargets();
    } catch (err) {
      alert(`Deactivation failed: ${err.message}`);
    }
  };

  const columns = [
    {
      key: 'name',
      label: 'Target Name / Entity',
      sortable: true,
      render: (row) => (
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
            {row.label || row.url}
          </span>
          {row.label && (
            <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              {row.url}
            </span>
          )}
        </div>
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
      key: 'url',
      label: 'Endpoint / Handle',
      render: (row) => (
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--text-muted)' }}>
          {row.url}
        </span>
      )
    },
    {
      key: 'is_active',
      label: 'Status',
      sortable: true,
      render: (row) => (
        <Chip
          variant="status"
          status={row.is_active ? 'ok' : 'neutral'}
          label={row.is_active ? 'Monitored' : 'Inactive'}
        />
      )
    },
    {
      key: 'actions',
      label: '',
      align: 'right',
      render: (row) => (
        <div style={{ display: 'inline-flex', gap: 6 }}>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => handleScanTarget(row)}
          >
            <FiPlay size={10} style={{ marginRight: 4 }} /> Collect
          </Button>
          {user?.role === 'superuser' && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => handleDeleteTarget(row.id, row.label || row.url)}
              style={{ color: 'var(--critical)' }}
            >
              Deactivate
            </Button>
          )}
        </div>
      )
    }
  ];

  return (
    <div style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}>
      {/* Canonical PageHeader */}
      <PageHeader
        title="Target Registry"
        subtitle="Monitored entities, continuous surveillance scopes, and automated collection profiles"
        actions={
          canWrite && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => setShowAddDrawer(true)}
            >
              <FiPlus size={12} style={{ marginRight: 6 }} /> Add target
            </Button>
          )
        }
      />

      {/* Target Content */}
      {targets.length === 0 && !loading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Educational Empty State */}
          <div style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: 32,
            textAlign: 'center',
            maxWidth: 640,
            margin: '20px auto 0'
          }}>
            <FiTarget size={36} style={{ color: 'var(--accent)', marginBottom: 16 }} />
            <h3 style={{ fontSize: 16, fontWeight: 600, margin: '0 0 8px', color: 'var(--text-primary)' }}>
              No targets configured
            </h3>
            <p style={{ margin: '0 0 20px', fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
              A target is a person, organisation or topic Social Sherlock monitors continuously across platforms. Add your first target or import an entity from an active investigation.
            </p>

            <div style={{ display: 'flex', justifyContent: 'center', gap: 10, marginBottom: 28 }}>
              <Button
                variant="primary"
                size="sm"
                onClick={() => setShowAddDrawer(true)}
              >
                Add your first target
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => navigate('/investigate')}
              >
                Import from investigation
              </Button>
            </div>

            {/* Example Target Card */}
            <div style={{
              background: 'var(--bg-surface-2)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-sm)',
              padding: 16,
              textAlign: 'left'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <span style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--accent)' }}>
                  Example Target · Person
                </span>
                <Chip variant="status" status="ok" label="Active" />
              </div>
              <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)' }}>
                Rahul Gandhi
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 2, fontFamily: 'var(--font-mono)' }}>
                @RahulGandhi · X (Twitter), YouTube, Telegram
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 6 }}>
                Cadence: Every 4 hours · Delta harvest & discourse sentiment monitoring
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden'
        }}>
          <DataTable
            columns={columns}
            data={targets}
            keyField="id"
            emptyMessage="No monitored targets found."
          />
        </div>
      )}

      {/* Slide-over Form for Adding a Target */}
      <Inspector
        isOpen={showAddDrawer}
        onClose={() => setShowAddDrawer(false)}
        title="Add Monitored Target"
        subtitle="Configure target entity parameters, handle identifiers and platform coverage"
        width="480px"
      >
        <form onSubmit={handleAddTarget} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div>
            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', display: 'block', marginBottom: 4 }}>
              Entity Name / Label
            </label>
            <input
              type="text"
              value={label}
              onChange={e => setLabel(e.target.value)}
              placeholder="e.g. Rahul Gandhi, ACME Corp"
              style={{
                width: '100%',
                boxSizing: 'border-box',
                background: 'var(--bg-surface-2)',
                border: '1px solid var(--border-strong)',
                borderRadius: 'var(--radius-sm)',
                padding: '8px 10px',
                color: 'var(--text-primary)',
                fontSize: 13,
                outline: 'none'
              }}
            />
          </div>

          <div>
            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', display: 'block', marginBottom: 4 }}>
              Target Type
            </label>
            <select
              value={targetType}
              onChange={e => setTargetType(e.target.value)}
              style={{
                width: '100%',
                background: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '8px 10px',
                color: 'var(--text-primary)',
                fontSize: 12
              }}
            >
              <option value="person">Person</option>
              <option value="organization">Organisation / Brand</option>
              <option value="topic">Topic / Narrative</option>
            </select>
          </div>

          <div>
            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', display: 'block', marginBottom: 4 }}>
              Primary Platform
            </label>
            <select
              value={platform}
              onChange={e => setPlatform(e.target.value)}
              style={{
                width: '100%',
                background: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '8px 10px',
                color: 'var(--text-primary)',
                fontSize: 12
              }}
            >
              <option value="web">Web URL</option>
              <option value="twitter">X (Twitter)</option>
              <option value="telegram">Telegram</option>
              <option value="instagram">Instagram</option>
              <option value="reddit">Reddit</option>
              <option value="youtube">YouTube</option>
              <option value="facebook">Facebook</option>
            </select>
          </div>

          <div>
            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', display: 'block', marginBottom: 4 }}>
              Handle or URL Identifier
            </label>
            <input
              type="text"
              value={url}
              onChange={e => setUrl(e.target.value)}
              placeholder="e.g. https://x.com/username or @handle"
              required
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
                outline: 'none'
              }}
            />
          </div>

          <div>
            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', display: 'block', marginBottom: 4 }}>
              Associated Keywords / Queries
            </label>
            <textarea
              value={keywords}
              onChange={e => setKeywords(e.target.value)}
              placeholder="e.g. corruption, election, policy, speech"
              rows={2}
              style={{
                width: '100%',
                boxSizing: 'border-box',
                background: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '8px 10px',
                color: 'var(--text-primary)',
                fontSize: 12,
                resize: 'none',
                outline: 'none'
              }}
            />
          </div>

          <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
            <Button
              type="submit"
              variant="primary"
              disabled={submitting || !url.trim()}
              style={{ flex: 1 }}
            >
              {submitting ? 'Registering...' : 'Save target'}
            </Button>
            <Button
              type="button"
              variant="ghost"
              onClick={() => setShowAddDrawer(false)}
            >
              Cancel
            </Button>
          </div>
        </form>
      </Inspector>
    </div>
  );
}
