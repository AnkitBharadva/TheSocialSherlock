import React, { useState } from 'react';
import {
  FiHeart,
  FiMessageSquare,
  FiShare2,
  FiEye,
  FiChevronRight,
  FiGlobe
} from 'react-icons/fi';
import {
  FaTwitter,
  FaTelegramPlane,
  FaInstagram,
  FaRedditAlien,
  FaFacebook,
  FaYoutube
} from 'react-icons/fa';
import Chip from './Chip';

function getPlatformIcon(platform = '') {
  const p = platform.toLowerCase();
  if (p.includes('twitter') || p.includes('x')) return <FaTwitter size={13} />;
  if (p.includes('telegram')) return <FaTelegramPlane size={13} />;
  if (p.includes('instagram')) return <FaInstagram size={13} />;
  if (p.includes('reddit')) return <FaRedditAlien size={13} />;
  if (p.includes('facebook')) return <FaFacebook size={13} />;
  if (p.includes('youtube')) return <FaYoutube size={13} />;
  return <FiGlobe size={13} />;
}

export default function PostCard({
  post,
  onInspect,
  className = '',
}) {
  const [expanded, setExpanded] = useState(false);

  const author = post.author_handle || post.author_name || 'Anonymous';
  const platform = post.platform || 'web';
  const timeStr = post.posted_at
    ? new Date(post.posted_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
    : post.scraped_at
    ? new Date(post.scraped_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
    : 'Recent';

  const metrics = post.current_metrics || post.metrics || {};
  const likes = metrics.likes || metrics.upvotes || 0;
  const comments = metrics.comments || 0;
  const shares = metrics.shares || metrics.retweets || 0;
  const views = metrics.views || metrics.impressions || 0;

  const content = post.content_text || post.text || post.title || '';
  const media = post.media_assets?.[0]?.url || post.media_url || null;

  return (
    <article className={`ui-post-card ${className}`.trim()}>
      {/* 1. Header: Platform icon · Author · Platform Name · Relative Time [Status Chip] */}
      <div className="ui-post-header">
        <div className="ui-post-meta">
          <span className="ui-post-platform-icon">{getPlatformIcon(platform)}</span>
          <span className="ui-post-author">{author.startsWith('@') ? author : `@${author}`}</span>
          <span className="ui-post-sep">·</span>
          <span className="ui-post-platform-name">{platform}</span>
          <span className="ui-post-sep">·</span>
          <span className="ui-post-time">{timeStr}</span>
        </div>
        {post.primary_emotion && (
          <Chip variant="status" status="neutral" label={post.primary_emotion} />
        )}
      </div>

      {/* 2. Post Content Text (Clamped to 3 lines, expand in place) */}
      <div className={`ui-post-content ${expanded ? 'expanded' : 'clamped'}`}>
        <p>{content}</p>
        {content.length > 200 && (
          <button
            type="button"
            className="ui-post-expand-btn"
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? 'Show less' : 'Show more'}
          </button>
        )}
      </div>

      {/* 3. Media Thumbnail (if any) */}
      {media && (
        <div className="ui-post-media">
          <img src={media} alt="Media thumbnail" loading="lazy" />
        </div>
      )}

      {/* 4. Footer: Metrics Row + Inspect CTA */}
      <div className="ui-post-footer">
        <div className="ui-post-metrics">
          <span className="ui-metric" title="Likes">
            <FiHeart size={12} /> {likes.toLocaleString()}
          </span>
          <span className="ui-metric" title="Comments">
            <FiMessageSquare size={12} /> {comments.toLocaleString()}
          </span>
          <span className="ui-metric" title="Shares">
            <FiShare2 size={12} /> {shares.toLocaleString()}
          </span>
          {views > 0 && (
            <span className="ui-metric" title="Views">
              <FiEye size={12} /> {views.toLocaleString()}
            </span>
          )}
        </div>

        {onInspect && (
          <button
            type="button"
            className="ui-post-inspect-btn"
            onClick={() => onInspect(post)}
          >
            <span>Inspect</span>
            <FiChevronRight size={13} />
          </button>
        )}
      </div>
    </article>
  );
}
