import React, { useState, useMemo } from 'react';
import { FiExternalLink, FiClock, FiSearch } from 'react-icons/fi';
import Chip from '../ui/Chip';

export default function NewsTab({
  newsList = [],
  cleanSnippet = (t) => t || '',
}) {
  const [newsSearch, setNewsSearch] = useState('');

  // Deduplicate articles by URL or ID
  const dedupedNews = useMemo(() => {
    const map = new Map();
    for (const art of newsList) {
      if (!art) continue;
      const key = art.url || art.id || art.title;
      if (!map.has(key)) {
        map.set(key, art);
      }
    }
    return Array.from(map.values());
  }, [newsList]);

  const filteredNews = useMemo(() => {
    if (!newsSearch.trim()) return dedupedNews;
    const q = newsSearch.toLowerCase();
    return dedupedNews.filter(
      (a) =>
        (a.title && a.title.toLowerCase().includes(q)) ||
        (a.summary && a.summary.toLowerCase().includes(q)) ||
        (a.publisher_domain && a.publisher_domain.toLowerCase().includes(q))
    );
  }, [dedupedNews, newsSearch]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* Search & Header Bar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '12px',
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '10px 16px',
        }}
      >
        <div style={{ position: 'relative', flex: 1, minWidth: '240px' }}>
          <FiSearch
            size={13}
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
            placeholder="Search news wire cables by title, summary, or publisher..."
            value={newsSearch}
            onChange={(e) => setNewsSearch(e.target.value)}
            style={{
              width: '100%',
              backgroundColor: 'var(--bg-surface-2)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-sm)',
              padding: '6px 12px 6px 30px',
              color: 'var(--text-primary)',
              fontSize: '12px',
              outline: 'none',
            }}
          />
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Chip type="count" label={`${filteredNews.length} verified cables`} />
        </div>
      </div>

      {/* Articles Feed */}
      {filteredNews.length === 0 ? (
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '40px',
            textAlign: 'center',
            color: 'var(--text-secondary)',
          }}
        >
          <p style={{ margin: 0, fontSize: '13px' }}>
            No news articles match query "{newsSearch}".
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {filteredNews.map((art) => (
            <div
              key={art.id || art.url}
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-md)',
                padding: '16px 20px',
                display: 'flex',
                flexDirection: 'column',
                gap: '8px',
              }}
            >
              {/* Header: Publisher + MinHash Cluster + Open Link */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <Chip type="type" label={art.publisher_domain || 'News Wire'} />
                  {art.cluster_id && (
                    <span style={{ fontSize: '10px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                      Cluster #{art.cluster_id}
                    </span>
                  )}
                  {art.published_at && (
                    <span style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                      <FiClock size={11} />
                      {new Date(art.published_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}
                    </span>
                  )}
                </div>

                {art.url && (
                  <a
                    href={art.url}
                    target="_blank"
                    rel="noreferrer"
                    className="ui-btn ui-btn-ghost ui-btn-sm"
                    style={{ textDecoration: 'none', padding: '3px 8px', fontSize: '11px' }}
                  >
                    <span>Read Cable</span>
                    <FiExternalLink size={11} />
                  </a>
                )}
              </div>

              {/* Title */}
              <a
                href={art.url}
                target="_blank"
                rel="noreferrer"
                style={{
                  fontSize: '14px',
                  fontWeight: 600,
                  color: 'var(--text-primary)',
                  textDecoration: 'none',
                  lineHeight: 1.4,
                }}
              >
                {cleanSnippet(art.title)}
              </a>

              {/* Summary */}
              {art.summary && (
                <p style={{ margin: 0, fontSize: '12px', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                  {cleanSnippet(art.summary)}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
