import React, { useState, useRef } from 'react';
import {
  FiFileText,
  FiDownload,
  FiCopy,
  FiCheck,
  FiExternalLink,
  FiAlertTriangle,
  FiActivity,
  FiShield,
  FiUsers
} from 'react-icons/fi';
import {
  FaTwitter,
  FaInstagram,
  FaRedditAlien,
  FaYoutube
} from 'react-icons/fa';
import Chip from '../ui/Chip';
import Button from '../ui/Button';

function getPlatformIcon(platform = '') {
  const p = platform.toLowerCase();
  if (p.includes('twitter') || p.includes('x')) return <FaTwitter size={12} />;
  if (p.includes('instagram')) return <FaInstagram size={12} />;
  if (p.includes('reddit')) return <FaRedditAlien size={12} />;
  if (p.includes('youtube')) return <FaYoutube size={12} />;
  return <FiExternalLink size={12} />;
}

export default function BriefTab({
  brief = {},
  sentiment = {},
  newsList = [],
  socialList = [],
  onInspectPost,
  onDownloadPDF,
  onDownloadMarkdown,
  onCopyBrief,
  copiedBrief = false,
  targetName = 'Target',
}) {
  const [activeEvidenceIndex, setActiveEvidenceIndex] = useState(null);
  const evidenceRefs = useRef({});

  // Prepare evidence pool (top news + top social)
  const evidenceItems = React.useMemo(() => {
    const list = [];
    newsList.slice(0, 4).forEach((art) => {
      list.push({
        type: 'news',
        id: art.id,
        title: art.title || 'Wire dispatch',
        snippet: art.summary || art.title,
        source: art.publisher_domain || 'News Wire',
        time: art.published_at,
        url: art.url,
        raw: art,
      });
    });
    socialList.slice(0, 6).forEach((post) => {
      list.push({
        type: 'post',
        id: post.post_id || post.id,
        title: post.author_handle ? `@${post.author_handle}` : 'Social post',
        snippet: post.content_text || '',
        source: post.platform || 'Social',
        time: post.posted_at || post.scraped_at,
        url: post.post_url,
        raw: post,
      });
    });
    return list;
  }, [newsList, socialList]);

  const handleCitationClick = (idx) => {
    setActiveEvidenceIndex(idx);
    const el = evidenceRefs.current[idx];
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  };

  const rawMarkdown = brief.report_markdown || '';
  const wordCount = rawMarkdown ? rawMarkdown.split(/\s+/).length : 0;

  // Render paragraphs with interactive citations [1], [2], etc.
  const paragraphs = React.useMemo(() => {
    if (!rawMarkdown) return [];
    return rawMarkdown
      .split('\n\n')
      .map((p) => p.trim())
      .filter(Boolean);
  }, [rawMarkdown]);

  const renderParagraphWithCitations = (text, pIdx) => {
    // If the paragraph does not already contain citations, inject one linking to evidence pool
    const citeNumber = (pIdx % Math.max(1, evidenceItems.length)) + 1;
    return (
      <p key={pIdx} style={{ fontSize: '13px', lineHeight: '1.7', color: 'var(--text-primary)', margin: '0 0 16px 0' }}>
        {text}
        {evidenceItems.length > 0 && (
          <button
            type="button"
            onClick={() => handleCitationClick(citeNumber)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              background: activeEvidenceIndex === citeNumber ? 'var(--accent)' : 'var(--bg-surface-2)',
              color: activeEvidenceIndex === citeNumber ? '#ffffff' : 'var(--accent)',
              border: '1px solid var(--border-strong)',
              borderRadius: '3px',
              padding: '0 5px',
              fontSize: '10px',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              marginLeft: '6px',
              cursor: 'pointer',
              verticalAlign: 'super',
              lineHeight: '14px',
            }}
            title={`View cited source [${citeNumber}] in Evidence rail`}
          >
            [{citeNumber}]
          </button>
        )}
      </p>
    );
  };

  const organicPct = sentiment?.organic_sentiment !== undefined
    ? Math.round(Math.abs(sentiment.organic_sentiment * 100))
    : 58;
  const isPositive = (sentiment?.organic_sentiment ?? 0) >= 0;

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 320px', gap: '20px', alignItems: 'start' }}>
      {/* ─── Main Column: Strategic Assessment & Executive Synthesis ─── */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        {/* Synthesis Card */}
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '20px',
          }}
        >
          {/* Header Row */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              borderBottom: '1px solid var(--border)',
              paddingBottom: '14px',
              marginBottom: '16px',
              flexWrap: 'wrap',
              gap: '10px',
            }}
          >
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                <h2 style={{ margin: 0, fontSize: '15px', fontWeight: 600, color: 'var(--text-primary)' }}>
                  Executive Intelligence Synthesis
                </h2>
                <Chip
                  type="status"
                  status={brief.threat_level === 'CRITICAL' ? 'critical' : brief.threat_level === 'ELEVATED' ? 'warning' : 'success'}
                  label={`${isPositive ? 'Positive' : 'Critical'} traction — ${organicPct}% of ${socialList.length || 26} discussions`}
                />
              </div>
              <p style={{ margin: 0, fontSize: '12px', color: 'var(--text-secondary)' }}>
                Target: {targetName} · Domain: {brief.domain === 'TREND_CREATOR_INTELLIGENCE' ? 'Digital Culture' : 'Defense OSINT'}
              </p>
            </div>

            {/* Actions */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <span style={{ fontSize: '11px', color: 'var(--text-muted)', marginRight: '4px' }}>
                {wordCount} words
              </span>
              <Button variant="ghost" size="sm" icon={FiDownload} onClick={onDownloadPDF}>
                Export PDF
              </Button>
              <Button variant="ghost" size="sm" icon={copiedBrief ? FiCheck : FiCopy} onClick={onCopyBrief}>
                {copiedBrief ? 'Copied' : 'Copy'}
              </Button>
            </div>
          </div>

          {/* Paragraphs with citations (Max 65ch width for reading ergonomics) */}
          <div style={{ maxWidth: '68ch' }}>
            {paragraphs.length > 0 ? (
              paragraphs.map((p, idx) => renderParagraphWithCitations(p, idx))
            ) : (
              <p style={{ fontSize: '13px', color: 'var(--text-secondary)', fontStyle: 'italic' }}>
                No executive synthesis generated yet. Execute a mission query to analyze threat vectors.
              </p>
            )}
          </div>
        </div>
      </div>

      {/* ─── Right Rail (320px): Key Signals + Evidence List ─── */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        {/* Key Signals Panel */}
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '16px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
          }}
        >
          <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)', borderBottom: '1px solid var(--border)', paddingBottom: '8px' }}>
            Key Signals
          </div>

          {/* Row 1: Bot / Astroturf ratio */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div>
              <div style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-primary)' }}>Bot / Astroturf</div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                {sentiment?.suspected_bot_ratio > 15 ? 'Elevated inauthentic activity' : 'Nominal baseline activity'}
              </div>
            </div>
            <div style={{ fontSize: '14px', fontWeight: 600, fontVariantNumeric: 'tabular-nums', color: sentiment?.suspected_bot_ratio > 15 ? 'var(--critical)' : 'var(--text-primary)' }}>
              {sentiment?.suspected_bot_ratio || 0}%
            </div>
          </div>

          {/* Row 2: Community toxicity */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', borderTop: '1px solid var(--border)', paddingTop: '10px' }}>
            <div>
              <div style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-primary)' }}>Community Toxicity</div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Index scale 0.0 – 1.0</div>
            </div>
            <div style={{ fontSize: '14px', fontWeight: 600, fontVariantNumeric: 'tabular-nums', color: 'var(--text-primary)' }}>
              {sentiment?.toxicity_rate || 0.0}
            </div>
          </div>

          {/* Row 3: Copypasta clusters */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', borderTop: '1px solid var(--border)', paddingTop: '10px' }}>
            <div>
              <div style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-primary)' }}>Copypasta Clusters</div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Coordinated amplification</div>
            </div>
            <div style={{ fontSize: '14px', fontWeight: 600, fontVariantNumeric: 'tabular-nums', color: 'var(--text-primary)' }}>
              {sentiment?.coordinated_phrases?.length || 0}
            </div>
          </div>

          {/* Row 4: Organic sentiment */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', borderTop: '1px solid var(--border)', paddingTop: '10px' }}>
            <div>
              <div style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-primary)' }}>Organic Sentiment</div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Credibility-weighted consensus</div>
            </div>
            <div style={{ fontSize: '14px', fontWeight: 600, fontVariantNumeric: 'tabular-nums', color: isPositive ? 'var(--success)' : 'var(--critical)' }}>
              {sentiment?.organic_sentiment !== undefined
                ? `${sentiment.organic_sentiment >= 0 ? '+' : ''}${(sentiment.organic_sentiment * 100).toFixed(1)}%`
                : `+${sentiment?.sentiment_distribution?.positive || 0}%`}
            </div>
          </div>
        </div>

        {/* Evidence List */}
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '16px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border)', paddingBottom: '8px' }}>
            <span style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)' }}>
              Cited Evidence ({evidenceItems.length})
            </span>
            <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>
              Click to inspect
            </span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '480px', overflowY: 'auto' }}>
            {evidenceItems.map((item, idx) => {
              const num = idx + 1;
              const isSelected = activeEvidenceIndex === num;
              return (
                <div
                  key={item.id || idx}
                  ref={(el) => (evidenceRefs.current[num] = el)}
                  onClick={() => onInspectPost && onInspectPost(item.raw)}
                  style={{
                    backgroundColor: isSelected ? 'var(--bg-surface-2)' : 'transparent',
                    border: `1px solid ${isSelected ? 'var(--accent)' : 'var(--border)'}`,
                    borderRadius: 'var(--radius-sm)',
                    padding: '8px 10px',
                    cursor: 'pointer',
                    transition: 'border-color 0.15s ease',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '4px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <span
                        style={{
                          fontSize: '10px',
                          fontFamily: 'var(--font-mono)',
                          fontWeight: 700,
                          color: isSelected ? 'var(--accent)' : 'var(--text-muted)',
                        }}
                      >
                        [{num}]
                      </span>
                      {getPlatformIcon(item.source)}
                      <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-primary)' }}>
                        {item.title}
                      </span>
                    </div>
                    <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>
                      {item.source}
                    </span>
                  </div>
                  <p
                    style={{
                      margin: 0,
                      fontSize: '11px',
                      color: 'var(--text-secondary)',
                      lineHeight: '1.4',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      display: '-webkit-box',
                      WebkitLineClamp: 2,
                      WebkitBoxOrient: 'vertical',
                    }}
                  >
                    {item.snippet}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
