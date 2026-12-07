import React, { useState, useMemo } from 'react';
import PostCard from '../ui/PostCard';
import Chip from '../ui/Chip';

export default function PostsTab({
  posts = [],
  onInspectPost,
}) {
  const [activePlatform, setActivePlatform] = useState('ALL');
  const [sortOrder, setSortOrder] = useState('recent'); // 'recent' | 'likes' | 'comments'

  // Defensive deduplication by canonical post ID
  const dedupedPosts = useMemo(() => {
    const map = new Map();
    for (const p of posts) {
      if (!p) continue;
      const pid = String(p.post_id || p.id || '');
      const key = pid ? `${p.platform || ''}:${pid}` : `${p.platform || ''}:${(p.content_text || '').slice(0, 50)}`;
      if (!map.has(key)) {
        map.set(key, p);
      }
    }
    return Array.from(map.values());
  }, [posts]);

  // Filter & Sort
  const displayedPosts = useMemo(() => {
    let list = [...dedupedPosts];
    if (activePlatform !== 'ALL') {
      list = list.filter((p) => (p.platform || '').toLowerCase() === activePlatform.toLowerCase());
    }

    if (sortOrder === 'likes') {
      list.sort((a, b) => {
        const aLikes = a.current_metrics?.likes || a.current_metrics?.upvotes || a.likes_count || 0;
        const bLikes = b.current_metrics?.likes || b.current_metrics?.upvotes || b.likes_count || 0;
        return bLikes - aLikes;
      });
    } else if (sortOrder === 'comments') {
      list.sort((a, b) => {
        const aComms = a.current_metrics?.comments || (a.comments && a.comments.length) || a.comments_count || 0;
        const bComms = b.current_metrics?.comments || (b.comments && b.comments.length) || b.comments_count || 0;
        return bComms - aComms;
      });
    } else {
      // most recent
      list.sort((a, b) => {
        const aTime = new Date(a.posted_at || a.scraped_at || 0).getTime();
        const bTime = new Date(b.posted_at || b.scraped_at || 0).getTime();
        return bTime - aTime;
      });
    }

    return list;
  }, [dedupedPosts, activePlatform, sortOrder]);

  const platformOptions = [
    { id: 'ALL', label: 'All Platforms' },
    { id: 'x', label: 'X (Twitter)' },
    { id: 'reddit', label: 'Reddit' },
    { id: 'instagram', label: 'Instagram' },
    { id: 'youtube', label: 'YouTube' },
    { id: 'telegram', label: 'Telegram' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* Filter & Sort Bar */}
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
        {/* Platform filter pills */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '11px', color: 'var(--text-secondary)', marginRight: '4px' }}>
            Platform:
          </span>
          {platformOptions.map((opt) => {
            const isActive = activePlatform === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setActivePlatform(opt.id)}
                className={`ui-btn ui-btn-sm ${isActive ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                style={{ fontSize: '11px', padding: '3px 8px' }}
              >
                {opt.label}
              </button>
            );
          })}
        </div>

        {/* Sort selector + Results count */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
            {displayedPosts.length} posts
          </span>
          <select
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value)}
            style={{
              backgroundColor: 'var(--bg-surface-2)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-sm)',
              padding: '4px 8px',
              fontSize: '11.5px',
              color: 'var(--text-primary)',
              outline: 'none',
              cursor: 'pointer',
            }}
          >
            <option value="recent">Most Recent</option>
            <option value="likes">Most Likes / Upvotes</option>
            <option value="comments">Most Comments</option>
          </select>
        </div>
      </div>

      {/* Posts List */}
      {displayedPosts.length === 0 ? (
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
            No posts found for platform "{activePlatform}".
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {displayedPosts.map((post) => (
            <PostCard
              key={post.post_id || post.id || Math.random()}
              post={post}
              onInspect={onInspectPost}
            />
          ))}
        </div>
      )}
    </div>
  );
}
