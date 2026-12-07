import React, { useRef, useEffect } from 'react';
import { FiSearch, FiSliders, FiClock, FiCheck, FiLayers, FiZap, FiShield } from 'react-icons/fi';
import Button from '../ui/Button';
import Chip from '../ui/Chip';

export default function TargetSwitcher({
  query,
  setQuery,
  onSearch,
  loading = false,
  recentInvestigations = [],
  onSelectInvestigation,
  currentInvId = null,
  scrapeEngine = 'fast',
  setScrapeEngine,
  historicalDays = 90,
  setHistoricalDays,
  selectedOsamPlatforms = ['x', 'instagram', 'reddit'],
  toggleOsamPlatform,
  cockpitOsamMaxComments = 10,
  setCockpitOsamMaxComments,
  cockpitOsamDownloadMedia = false,
  setCockpitOsamDownloadMedia,
  forceRefresh = false,
  setForceRefresh,
  showOptionsPopover = false,
  setShowOptionsPopover,
}) {
  const popoverRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target) && !e.target.closest('.options-toggle-btn')) {
        setShowOptionsPopover(false);
      }
    };
    if (showOptionsPopover) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [showOptionsPopover, setShowOptionsPopover]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (query.trim()) {
      onSearch(query.trim(), forceRefresh);
    }
  };

  const platforms = [
    { id: 'x', label: 'X (Twitter)' },
    { id: 'instagram', label: 'Instagram' },
    { id: 'reddit', label: 'Reddit' },
    { id: 'telegram', label: 'Telegram' },
    { id: 'facebook', label: 'Facebook' },
  ];

  return (
    <div className="target-switcher-container" style={{ position: 'relative', marginBottom: '16px' }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          flexWrap: 'wrap',
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '8px 12px',
        }}
      >
        {/* Search input form */}
        <form onSubmit={handleSubmit} style={{ display: 'flex', alignItems: 'center', gap: '8px', flex: 1, minWidth: '280px' }}>
          <div style={{ position: 'relative', flex: 1 }}>
            <FiSearch
              size={14}
              style={{
                position: 'absolute',
                left: '10px',
                top: '50%',
                transform: 'translateY(-50%)',
                color: 'var(--text-muted)',
              }}
            />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search target entity, topic or handle (e.g. 'ISRO Gaganyaan', 'Shahzad Bhatti')..."
              style={{
                width: '100%',
                backgroundColor: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '6px 12px 6px 32px',
                color: 'var(--text-primary)',
                fontSize: '13px',
                outline: 'none',
              }}
            />
          </div>

          <Button type="submit" variant="primary" size="sm" loading={loading} disabled={!query.trim()}>
            Run investigation
          </Button>
        </form>

        {/* Saved dossiers dropdown */}
        {recentInvestigations.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '4px', color: 'var(--text-muted)', fontSize: '11px' }}>
              <FiClock size={12} />
              <span>Dossiers:</span>
            </div>
            <select
              value={currentInvId || ''}
              onChange={(e) => {
                const targetId = e.target.value;
                const found = recentInvestigations.find((r) => r.id === targetId);
                if (found) {
                  onSelectInvestigation(targetId, found.raw_query);
                }
              }}
              style={{
                backgroundColor: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '5px 8px',
                color: 'var(--text-primary)',
                fontSize: '12px',
                maxWidth: '220px',
                outline: 'none',
                cursor: 'pointer',
              }}
            >
              <option value="" disabled>Saved dossiers ({recentInvestigations.length})</option>
              {recentInvestigations.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.raw_query} ({r.posts_count || 0} posts)
                </option>
              ))}
            </select>
          </div>
        )}

        {/* Collection Options Popover Trigger */}
        <button
          type="button"
          className="options-toggle-btn ui-btn ui-btn-secondary ui-btn-sm"
          onClick={() => setShowOptionsPopover(!showOptionsPopover)}
          title="Configure collection harvest engines, platforms and depth"
          style={{ display: 'flex', alignItems: 'center', gap: '6px' }}
        >
          <FiSliders size={13} />
          <span>Collection options ▾</span>
        </button>
      </div>

      {/* Popover Card */}
      {showOptionsPopover && (
        <div
          ref={popoverRef}
          style={{
            position: 'absolute',
            top: 'calc(100% + 6px)',
            right: 0,
            width: '420px',
            maxWidth: '95vw',
            backgroundColor: 'var(--bg-surface-2)',
            border: '1px solid var(--border-strong)',
            borderRadius: 'var(--radius-md)',
            boxShadow: 'var(--shadow-menu)',
            padding: '16px',
            zIndex: 100,
            display: 'flex',
            flexDirection: 'column',
            gap: '14px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border)', paddingBottom: '8px' }}>
            <span style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-primary)' }}>
              Collection Options
            </span>
            <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
              Target: {query || 'Active'}
            </span>
          </div>

          {/* Harvest Mode Selection */}
          <div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>
              Harvesting Engine
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '6px' }}>
              <button
                type="button"
                className={`ui-btn ui-btn-sm ${scrapeEngine === 'fast' ? 'ui-btn-primary' : 'ui-btn-secondary'}`}
                onClick={() => setScrapeEngine('fast')}
                title="Rapid API & RSS harvest (~6-10s)"
              >
                <FiZap size={12} />
                <span>Rapid Intel</span>
              </button>
              <button
                type="button"
                className={`ui-btn ui-btn-sm ${scrapeEngine === 'osam' ? 'ui-btn-primary' : 'ui-btn-secondary'}`}
                onClick={() => setScrapeEngine('osam')}
                title="Forensic browser extraction via collection engine"
              >
                <FiShield size={12} />
                <span>Collection Forensic</span>
              </button>
              <button
                type="button"
                className={`ui-btn ui-btn-sm ${scrapeEngine === 'historical' ? 'ui-btn-primary' : 'ui-btn-secondary'}`}
                onClick={() => setScrapeEngine('historical')}
                title="Historical micro-window partitioning"
              >
                <FiLayers size={12} />
                <span>Temporal Slicer</span>
              </button>
            </div>
          </div>

          {/* Engine-specific sub-options */}
          {scrapeEngine === 'osam' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', backgroundColor: 'var(--bg-surface)', padding: '10px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Target Platforms:</div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                {platforms.map((p) => {
                  const active = selectedOsamPlatforms.includes(p.id);
                  return (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => toggleOsamPlatform(p.id)}
                      className={`ui-btn ui-btn-sm ${active ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                      style={{ fontSize: '11px', padding: '3px 8px' }}
                    >
                      {active && <FiCheck size={11} style={{ marginRight: '4px' }} />}
                      {p.label}
                    </button>
                  );
                })}
              </div>

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '4px' }}>
                <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Comments depth:</span>
                <div style={{ display: 'flex', gap: '4px' }}>
                  {[5, 10, 25, 50].map((cnt) => (
                    <button
                      key={cnt}
                      type="button"
                      onClick={() => setCockpitOsamMaxComments(cnt)}
                      className={`ui-btn ui-btn-sm ${cockpitOsamMaxComments === cnt ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                      style={{ fontSize: '11px', padding: '2px 8px' }}
                    >
                      {cnt}
                    </button>
                  ))}
                </div>
              </div>

              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', fontSize: '12px', color: 'var(--text-primary)', marginTop: '4px' }}>
                <input
                  type="checkbox"
                  checked={cockpitOsamDownloadMedia}
                  onChange={(e) => setCockpitOsamDownloadMedia(e.target.checked)}
                />
                <span>Download full media assets (images/video)</span>
              </label>
            </div>
          )}

          {scrapeEngine === 'historical' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', backgroundColor: 'var(--bg-surface)', padding: '10px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Historical Horizon:</div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '6px' }}>
                {[
                  { days: 30, label: '30 Days' },
                  { days: 60, label: '60 Days' },
                  { days: 90, label: '90 Days' },
                  { days: 180, label: '180 Days' },
                ].map((opt) => (
                  <button
                    key={opt.days}
                    type="button"
                    onClick={() => setHistoricalDays(opt.days)}
                    className={`ui-btn ui-btn-sm ${historicalDays === opt.days ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Force rescan switch */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '10px' }}>
            <span style={{ fontSize: '12px', color: 'var(--text-primary)' }}>Bypass cache (Force rescan)</span>
            <label style={{ display: 'flex', alignItems: 'center', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={forceRefresh}
                onChange={(e) => setForceRefresh(e.target.checked)}
              />
            </label>
          </div>
        </div>
      )}
    </div>
  );
}
