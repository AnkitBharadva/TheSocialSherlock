import React, { useEffect } from 'react';
import {
  FiZap,
  FiX,
  FiRefreshCw,
  FiCheckCircle,
  FiAlertTriangle,
  FiGlobe,
  FiUser,
  FiLayers,
  FiCalendar,
  FiClock,
  FiMessageSquare
} from 'react-icons/fi';
import { api } from '../api';
import { useMachine } from '../machines/core';
import { osamScrapeMachine } from '../machines/osamScrapeMachine';

export default function OsamScrapeModal({
  isOpen,
  onClose,
  initialTarget = '',
  initialPlatform = 'instagram',
  investigationId = null,
  onSuccess
}) {
  const machine = useMachine(osamScrapeMachine, {
    id: 'osam-scrape-modal',
  });

  const { context, state, send } = machine;

  // Sync open/close prop with machine
  useEffect(() => {
    if (isOpen) {
      send('OPEN', {
        platform: initialPlatform || 'instagram',
        target: (initialTarget || '').replace(/^@/, '').trim(),
        investigationId,
      });
    } else {
      send('CLOSE');
    }
  }, [isOpen, initialTarget, initialPlatform, investigationId, send]);

  if (!isOpen) return null;

  const isLoading = state === 'scraping';

  const handleField = (key, val) => {
    send('SET_FIELD', { [key]: val });
  };

  const handleClose = () => {
    if (isLoading) return;
    send('CLOSE');
    if (onClose) onClose();
  };

  const handleSubmit = async (e) => {
    if (e) e.preventDefault();
    if (!context.target.trim()) return;

    send('START_SCRAPE');
    try {
      const payload = {
        investigation_id: context.investigationId || undefined,
        platform: context.platform,
        target: context.target.trim(),
        max_posts: parseInt(context.maxPosts, 10) || 20,
        max_comments: parseInt(context.maxComments, 10) || 10,
        download_media: context.downloadMedia,
      };
      if (context.yearFilter) payload.year_filter = parseInt(context.yearFilter, 10);
      if (context.monthFilter) payload.month_filter = parseInt(context.monthFilter, 10);

      const res = await api.osamDeepScrape(payload);
      if (res && res.success) {
        send('SCRAPE_SUCCESS', { result: res });
        if (onSuccess) onSuccess(res);
      } else {
        send('SCRAPE_ERROR', { error: res?.error || 'Scraping mission finished with no results' });
      }
    } catch (err) {
      send('SCRAPE_ERROR', { error: err.message || 'Failed to complete Osam scraping mission' });
    }
  };

  return (
    <div
      className="vault-modal-overlay modal-backdrop"
      onClick={handleClose}
      {...machine.bindProps({ 'data-modal-open': 'true' })}
    >
      <div className="osam-modal-dialog" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <div className="osam-modal-badge">
              <FiZap size={13} />
              <span>COLLECTION ENGINE • DATABASE INGESTION</span>
            </div>
            <h2 className="modal-title">Deep Scrape Social Target</h2>
          </div>
          <button
            type="button"
            className="modal-close-btn"
            onClick={handleClose}
            disabled={isLoading}
            aria-label="Close Modal"
          >
            <FiX size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            {/* Status / Feedback Banners */}
            {isLoading && (
              <div className="osam-status-box loading">
                <FiRefreshCw size={18} className="spin" />
                <div>
                  <div style={{ fontWeight: 700 }}>Deploying Osam Browser Agents...</div>
                  <div style={{ fontSize: '11.5px', opacity: 0.85 }}>
                    Acquiring exclusive cookie lease for {context.platform.toUpperCase()} target @{context.target}. Bypassing bot protections and persisting timeline directly to PostgreSQL.
                  </div>
                </div>
              </div>
            )}

            {context.result && (
              <div className="osam-status-box success">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                  <FiCheckCircle size={16} />
                  <span style={{ fontWeight: 800 }}>Vault Ingestion Successful!</span>
                </div>
                <div style={{ fontSize: '12px' }}>
                  Successfully scraped and saved <strong>{context.result.posts_ingested}</strong> posts and <strong>{context.result.comments_ingested}</strong> comments directly into the PostgreSQL vault for <strong>@{context.result.target}</strong> ({context.result.platform?.toUpperCase()}).
                </div>
              </div>
            )}

            {context.error && (
              <div className="osam-status-box error">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                  <FiAlertTriangle size={16} />
                  <span style={{ fontWeight: 800 }}>Scraping Alert</span>
                </div>
                <div style={{ fontSize: '12px' }}>{context.error}</div>
              </div>
            )}

            {/* Target Platform & Handle */}
            <div className="osam-grid-2col">
              <div className="osam-form-group">
                <label className="osam-label">
                  <FiGlobe size={12} />
                  <span>Target Platform</span>
                </label>
                <select
                  className="osam-select"
                  value={context.platform}
                  onChange={(e) => handleField('platform', e.target.value)}
                  disabled={isLoading}
                >
                  <option value="instagram">Instagram</option>
                  <option value="x">X (Twitter)</option>
                  <option value="reddit">Reddit</option>
                  <option value="facebook">Facebook</option>
                  <option value="telegram">Telegram</option>
                </select>
              </div>

              <div className="osam-form-group">
                <label className="osam-label">
                  <FiUser size={12} />
                  <span>Username / Channel Handle</span>
                </label>
                <input
                  type="text"
                  className="osam-input"
                  placeholder="e.g. narendramodi"
                  value={context.target}
                  onChange={(e) => handleField('target', e.target.value)}
                  required
                  disabled={isLoading}
                />
              </div>
            </div>

            {/* Post Volume Selection */}
            <div className="osam-form-group">
              <label className="osam-label">
                <FiLayers size={12} />
                <span>Post Depth Volume (Default 15-20 minimum)</span>
              </label>
              <input
                type="number"
                className="osam-input"
                min="1"
                max="500"
                value={context.maxPosts}
                onChange={(e) => handleField('maxPosts', e.target.value)}
                disabled={isLoading}
              />
              <div className="osam-chips-row">
                {[15, 20, 50, 100, 200].map((count) => (
                  <button
                    type="button"
                    key={count}
                    className={`osam-chip ${Number(context.maxPosts) === count ? 'active' : ''}`}
                    onClick={() => handleField('maxPosts', count)}
                    disabled={isLoading}
                  >
                    {count} Posts
                  </button>
                ))}
              </div>
            </div>

            {/* Date / Year / Month Filtering */}
            <div className="osam-grid-2col">
              <div className="osam-form-group">
                <label className="osam-label">
                  <FiCalendar size={12} />
                  <span>Year Filter</span>
                </label>
                <select
                  className="osam-select"
                  value={context.yearFilter}
                  onChange={(e) => handleField('yearFilter', e.target.value)}
                  disabled={isLoading}
                >
                  <option value="">All Years (Full Timeline)</option>
                  <option value="2026">2026</option>
                  <option value="2025">2025</option>
                  <option value="2024">2024</option>
                  <option value="2023">2023</option>
                  <option value="2022">2022</option>
                  <option value="2021">2021</option>
                </select>
              </div>

              <div className="osam-form-group">
                <label className="osam-label">
                  <FiClock size={12} />
                  <span>Month Filter</span>
                </label>
                <select
                  className="osam-select"
                  value={context.monthFilter}
                  onChange={(e) => handleField('monthFilter', e.target.value)}
                  disabled={isLoading}
                >
                  <option value="">All Months</option>
                  <option value="1">01 - January</option>
                  <option value="2">02 - February</option>
                  <option value="3">03 - March</option>
                  <option value="4">04 - April</option>
                  <option value="5">05 - May</option>
                  <option value="6">06 - June</option>
                  <option value="7">07 - July</option>
                  <option value="8">08 - August</option>
                  <option value="9">09 - September</option>
                  <option value="10">10 - October</option>
                  <option value="11">11 - November</option>
                  <option value="12">12 - December</option>
                </select>
              </div>
            </div>

            {/* Comments & Media Row */}
            <div className="osam-grid-2col">
              <div className="osam-form-group">
                <label className="osam-label">
                  <FiMessageSquare size={12} />
                  <span>Max Comments per Post</span>
                </label>
                <input
                  type="number"
                  className="osam-input"
                  min="0"
                  max="100"
                  value={context.maxComments}
                  onChange={(e) => handleField('maxComments', e.target.value)}
                  disabled={isLoading}
                />
              </div>

              <div className="osam-form-group" style={{ display: 'flex', alignItems: 'flex-end' }}>
                <label className="osam-checkbox-row" style={{ width: '100%' }}>
                  <input
                    type="checkbox"
                    checked={context.downloadMedia}
                    onChange={(e) => handleField('downloadMedia', e.target.checked)}
                    disabled={isLoading}
                  >
                  </input>
                  <span style={{ fontSize: '12px', color: '#f8fafc' }}>
                    Download Photos & Media Assets
                  </span>
                </label>
              </div>
            </div>
          </div>

          <div className="modal-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleClose}
              disabled={isLoading}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="osam-launch-btn"
              disabled={isLoading || !context.target.trim()}
            >
              {isLoading ? (
                <>
                  <FiRefreshCw size={13} className="spin" />
                  <span>Scraping Pipeline Active...</span>
                </>
              ) : (
                <>
                  <FiZap size={13} />
                  <span>Deploy Scrape Fleet</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
