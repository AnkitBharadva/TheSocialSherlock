import React, { useState } from 'react';
import { FiChevronDown, FiChevronUp, FiTag, FiFileText } from 'react-icons/fi';
import Chip from '../ui/Chip';
import PostCard from '../ui/PostCard';

export default function TopicsTab({
  thematicClusters = [],
  socialList = [],
  onInspectPost,
}) {
  const [expandedTopics, setExpandedTopics] = useState({});

  const toggleTopic = (id) => {
    setExpandedTopics((prev) => ({
      ...prev,
      [id]: !prev[id],
    }));
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '12px 18px',
        }}
      >
        <div>
          <h3 style={{ margin: 0, fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)' }}>
            Thematic Clusters &amp; Cross-Platform Narratives
          </h3>
          <p style={{ margin: '2px 0 0', fontSize: '12px', color: 'var(--text-secondary)' }}>
            Semantic grouping of narrative vectors, sentiment distribution and post propagation
          </p>
        </div>
        <Chip type="count" label={`${thematicClusters.length} topics`} />
      </div>

      {thematicClusters.length === 0 ? (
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
            No thematic clusters formulated for this investigation yet.
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {thematicClusters.map((cluster, idx) => {
            const clusterId = cluster.cluster_id || cluster.id || `topic-${idx}`;
            const isExpanded = Boolean(expandedTopics[clusterId]);

            const pos = cluster.sentiment_distribution?.positive || cluster.positive_pct || 0;
            const neu = cluster.sentiment_distribution?.neutral || cluster.neutral_pct || 0;
            const neg = cluster.sentiment_distribution?.negative || cluster.negative_pct || 0;
            const evidenceCount = cluster.evidence_points_count || cluster.posts_count || (cluster.evidence && cluster.evidence.length) || 0;

            // Related posts
            const relatedPosts = socialList.filter(
              (p) =>
                p.topic_id === clusterId ||
                (p.thematic_cluster && p.thematic_cluster === cluster.topic_label)
            );

            return (
              <div
                key={clusterId}
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: `1px solid ${isExpanded ? 'var(--border-strong)' : 'var(--border)'}`,
                  borderRadius: 'var(--radius-md)',
                  overflow: 'hidden',
                  transition: 'border-color 0.15s ease',
                }}
              >
                {/* Topic Row Header */}
                <div
                  onClick={() => toggleTopic(clusterId)}
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'minmax(240px, 1fr) 120px 220px 100px 32px',
                    alignItems: 'center',
                    gap: '16px',
                    padding: '14px 18px',
                    cursor: 'pointer',
                    userSelect: 'none',
                    backgroundColor: isExpanded ? 'var(--bg-surface-2)' : 'transparent',
                  }}
                >
                  {/* Topic name + description */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <FiTag size={14} style={{ color: 'var(--accent)', flexShrink: 0 }} />
                    <div>
                      <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>
                        {cluster.topic_label || cluster.name || `Topic Cluster #${idx + 1}`}
                      </div>
                      {cluster.summary && (
                        <div style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: '2px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '400px' }}>
                          {cluster.summary}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Evidence count */}
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)', fontVariantNumeric: 'tabular-nums' }}>
                    {evidenceCount} evidence points
                  </div>

                  {/* Segmented Sentiment Split Bar */}
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px', color: 'var(--text-muted)', marginBottom: '3px', fontVariantNumeric: 'tabular-nums' }}>
                      <span>+{pos}%</span>
                      <span>~{neu}%</span>
                      <span>-{neg}%</span>
                    </div>
                    <div
                      style={{
                        display: 'flex',
                        height: '6px',
                        borderRadius: 'var(--radius-sm)',
                        overflow: 'hidden',
                        backgroundColor: 'var(--bg-surface-2)',
                      }}
                    >
                      <div style={{ width: `${pos}%`, backgroundColor: 'var(--success)' }} title={`Positive: ${pos}%`} />
                      <div style={{ width: `${neu}%`, backgroundColor: 'var(--border-strong)' }} title={`Neutral: ${neu}%`} />
                      <div style={{ width: `${neg}%`, backgroundColor: 'var(--critical)' }} title={`Negative: ${neg}%`} />
                    </div>
                  </div>

                  {/* Trajectory */}
                  <div>
                    <Chip
                      type="status"
                      status={cluster.trajectory === 'surging' ? 'warning' : cluster.trajectory === 'critical' ? 'critical' : 'success'}
                      label={cluster.trajectory || 'Active'}
                    />
                  </div>

                  {/* Expand Chevron */}
                  <div style={{ display: 'flex', justifyContent: 'center', color: 'var(--text-muted)' }}>
                    {isExpanded ? <FiChevronUp size={16} /> : <FiChevronDown size={16} />}
                  </div>
                </div>

                {/* Expanded Drawer: Synthesis & Posts */}
                {isExpanded && (
                  <div style={{ padding: '16px 20px', borderTop: '1px solid var(--border)', backgroundColor: 'var(--bg-surface)' }}>
                    {cluster.synthesis && (
                      <div style={{ marginBottom: '16px' }}>
                        <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '6px' }}>
                          Cluster Narrative Synthesis
                        </div>
                        <p style={{ margin: 0, fontSize: '12.5px', color: 'var(--text-primary)', lineHeight: 1.6, maxWidth: '68ch' }}>
                          {cluster.synthesis}
                        </p>
                      </div>
                    )}

                    {relatedPosts.length > 0 && (
                      <div>
                        <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '8px' }}>
                          Associated Intercepts ({relatedPosts.length})
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                          {relatedPosts.slice(0, 3).map((p) => (
                            <PostCard key={p.post_id || p.id} post={p} onInspect={onInspectPost} />
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
