import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { api } from '../api';
import {
  FiArchive,
  FiSearch,
  FiFilter,
  FiDownload,
  FiExternalLink,
  FiMessageSquare,
  FiHeart,
  FiRepeat,
  FiClock,
  FiUser,
  FiChevronRight,
  FiChevronDown,
  FiImage,
  FiVideo,
  FiShare2,
  FiFileText,
  FiRefreshCw,
  FiCheck,
  FiAlertCircle,
  FiDatabase,
  FiPlay,
  FiCheckCircle,
  FiCopy
} from 'react-icons/fi';
import PageHeader from './ui/PageHeader';
import Button from './ui/Button';
import Chip from './ui/Chip';
import PostCard from './ui/PostCard';
import Inspector from './ui/Inspector';
import { EmptyState } from './ui/States';
import { useMachine } from '../machines/core';
import { fleetVaultMachine } from '../machines/fleetVaultMachine';

const ENTITY_CHIPS = [
  { id: 'phone', label: 'Phone numbers' },
  { id: 'btc', label: 'Bitcoin' },
  { id: 'eth', label: 'Ethereum' },
  { id: 'sol', label: 'Solana' },
  { id: 'tg_invite', label: 'Telegram invites' },
  { id: 'email', label: 'Emails' },
];

export default function FleetDataVault() {
  const machine = useMachine(fleetVaultMachine, {
    id: 'fleet-vault-explorer',
  });
  const { context, state, send } = machine;

  // Local transient UI states for inspector filters & copy animations
  const [copiedRaw, setCopiedRaw] = useState(false);
  const [commentSearch, setCommentSearch] = useState('');
  const requestIdRef = useRef(0);

  const loadPlatforms = useCallback(async () => {
    try {
      send('LOAD_PLATFORMS_START');
      const res = await api.fleetGetPlatforms();
      const plats = Array.isArray(res) ? res : (res?.platforms || []);
      send('PLATFORMS_LOADED', { platforms: plats });
    } catch (e) {
      console.error('Failed to load platforms:', e);
    }
  }, [send]);

  const loadTargets = useCallback(async (plat) => {
    if (!plat) return;
    try {
      const res = await api.fleetGetTargets(plat);
      const rawTgts = Array.isArray(res) ? res : (res?.targets || []);
      const first = rawTgts.length > 0 ? (typeof rawTgts[0] === 'object' ? rawTgts[0].name : rawTgts[0]) : null;
      send('TARGETS_LOADED', { targets: rawTgts, firstTarget: first });
    } catch (e) {
      console.error('Failed to load targets:', e);
      send('TARGETS_LOADED', { targets: [], firstTarget: null });
    }
  }, [send]);

  const loadTargetData = useCallback(async (plat, tgt) => {
    const tgtName = typeof tgt === 'object' ? tgt.name : tgt;
    if (!plat || !tgtName) return;

    requestIdRef.current += 1;
    const currentReqId = requestIdRef.current;

    send('POSTS_FETCH_START', { requestId: currentReqId });

    try {
      const [profRes, postsRes] = await Promise.all([
        api.fleetGetProfile(plat, tgtName).catch(() => null),
        api.fleetGetPosts(plat, tgtName, { limit: 50 }).catch(() => null),
      ]);

      const rawPosts = postsRes?.posts || (Array.isArray(postsRes) ? postsRes : []);
      const normPosts = rawPosts.map(p => ({
        ...p,
        id: p.post_id || p.id,
        author_handle: p.author_handle || p.username || tgtName,
        platform: p.platform || plat,
        posted_at: p.posted_at || p.timestamp || p.created_at,
        content_text: p.caption || p.content_text || p.text || '',
        current_metrics: {
          likes: p.like_count ?? p.likes_count ?? 0,
          comments: p.comment_count ?? p.comments_count ?? 0,
          shares: p.share_count ?? p.shares_count ?? 0,
          views: p.view_count ?? p.play_count ?? 0,
        },
      }));

      send('POSTS_FETCH_SUCCESS', {
        requestId: currentReqId,
        profile: profRes ? (profRes.profile || profRes) : null,
        posts: normPosts,
      });
    } catch (e) {
      console.error('Failed to load target data:', e);
      send('POSTS_FETCH_FAIL');
    }
  }, [send]);

  useEffect(() => {
    loadPlatforms();
  }, [loadPlatforms]);

  useEffect(() => {
    if (context.selectedPlatform) {
      loadTargets(context.selectedPlatform);
    }
  }, [context.selectedPlatform, loadTargets]);

  useEffect(() => {
    if (context.selectedPlatform && context.selectedTarget) {
      loadTargetData(context.selectedPlatform, context.selectedTarget);
    }
  }, [context.selectedPlatform, context.selectedTarget, loadTargetData]);

  const handleInspectPost = async (post) => {
    send('INSPECT_POST', { post });
    const postId = post.post_id || post.id;
    if (!context.postDetails[postId]) {
      try {
        const tgtName = typeof context.selectedTarget === 'object' ? context.selectedTarget.name : context.selectedTarget;
        const details = await api.fleetGetPostDetails(context.selectedPlatform, tgtName, postId);
        send('DETAILS_FETCH_SUCCESS', { postId, details });
      } catch (err) {
        console.error('Failed to load post details:', err);
        send('DETAILS_FETCH_FAIL');
      }
    }
  };

  const handleSyncToVault = async () => {
    if (!context.selectedPlatform || !context.selectedTarget) return;
    const tgtName = typeof context.selectedTarget === 'object' ? context.selectedTarget.name : context.selectedTarget;
    send('SYNC_START');

    try {
      const res = await api.fleetSyncToVault(context.selectedPlatform, tgtName);
      send('SYNC_SUCCESS', {
        message: `Synced ${res.imported_posts || 0} posts & ${res.imported_comments || 0} comments to database vault.`,
      });
    } catch (err) {
      send('SYNC_FAIL', {
        message: `Sync failed: ${err.message}`,
      });
    }
  };

  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    if (!context.searchQuery.trim()) {
      send('CLEAR_SEARCH');
      return;
    }
    send('SEARCH_START', { query: context.searchQuery });
    try {
      const res = await api.fleetSearchVault({ q: context.searchQuery });
      send('SEARCH_SUCCESS', { results: res.results || [] });
    } catch (err) {
      console.error('Vault search failed:', err);
      send('SEARCH_FAIL');
    }
  };

  const handleChipClick = (chip) => {
    if (context.selectedChip === chip.id) {
      send('CLEAR_SEARCH');
    } else {
      send('SEARCH_START', { query: chip.label, chip: chip.id });
      api.fleetSearchVault({ q: chip.label, entity_type: chip.id })
        .then(res => send('SEARCH_SUCCESS', { results: res.results || [] }))
        .catch(() => send('SEARCH_FAIL'));
    }
  };

  const handleCopyRaw = (data) => {
    navigator.clipboard.writeText(JSON.stringify(data, null, 2));
    setCopiedRaw(true);
    setTimeout(() => setCopiedRaw(false), 2000);
  };

  // Inspect details data
  const currentDetails = context.inspectingPost
    ? (context.postDetails[context.inspectingPost.post_id || context.inspectingPost.id] || context.inspectingPost)
    : null;
  const postInfo = currentDetails?.post_details || currentDetails?.post || currentDetails || {};
  const commentsList = currentDetails?.comments || postInfo.comments || [];
  const likersList = postInfo.likers || currentDetails?.likers || [];
  const mediaFiles = currentDetails?.media_files || postInfo.media || [];

  return (
    <div
      style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}
      {...machine.bindProps({
        'data-platform': context.selectedPlatform || 'none',
        'data-target': (typeof context.selectedTarget === 'object' ? context.selectedTarget?.name : context.selectedTarget) || 'none',
      })}
    >
      {/* PageHeader */}
      <PageHeader
        title="Data Vault"
        subtitle="Harvested social submissions, media assets, entity indices and author dossiers"
        actions={
          context.selectedTarget ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={handleSyncToVault}
              disabled={context.syncingVault}
            >
              <FiDatabase size={12} className={context.syncingVault ? 'spin' : ''} style={{ marginRight: 6 }} />
              {context.syncingVault ? 'Syncing to database...' : 'Sync target to database'}
            </Button>
          ) : null
        }
      />

      {/* Sync Feedback Toast */}
      {context.syncFeedback && (
        <div style={{
          padding: '10px 14px',
          borderRadius: 'var(--radius-sm)',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          background: context.syncFeedback.type === 'success' ? 'rgba(35, 133, 81, 0.1)' : 'rgba(205, 66, 70, 0.1)',
          border: `1px solid ${context.syncFeedback.type === 'success' ? 'var(--ok)' : 'var(--critical)'}`,
          color: context.syncFeedback.type === 'success' ? 'var(--ok)' : 'var(--critical)',
          fontSize: 12
        }}>
          {context.syncFeedback.type === 'success' ? <FiCheckCircle size={15} /> : <FiAlertCircle size={15} />}
          <span>{context.syncFeedback.message}</span>
          <button
            onClick={() => send('DISMISS_SYNC_FEEDBACK')}
            style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', fontSize: 14 }}
          >
            ✕
          </button>
        </div>
      )}

      {/* Global Search & Entity Filters */}
      <div style={{
        background: 'var(--bg-surface)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)',
        padding: 14,
        marginBottom: 20
      }}>
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: 10, marginBottom: 10 }}>
          <div style={{ position: 'relative', flex: 1 }}>
            <FiSearch style={{ position: 'absolute', left: 10, top: 10, color: 'var(--text-muted)' }} size={14} />
            <input
              type="text"
              value={context.searchQuery}
              onChange={e => send('SEARCH_START', { query: e.target.value })}
              placeholder="Search across all captured posts, captions, comments and IOC entities..."
              style={{
                width: '100%',
                boxSizing: 'border-box',
                padding: '8px 12px 8px 32px',
                borderRadius: 'var(--radius-sm)',
                background: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                color: 'var(--text-primary)',
                fontSize: 12,
                outline: 'none'
              }}
            />
          </div>
          <Button type="submit" variant="primary" size="sm" disabled={context.searching}>
            {context.searching ? 'Searching...' : 'Search vault'}
          </Button>
        </form>

        {/* Quick Entity Chips */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
          <span style={{ fontSize: 11, color: 'var(--text-muted)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em' }}>
            Entity filters:
          </span>
          {ENTITY_CHIPS.map(chip => (
            <Chip
              key={chip.id}
              variant="filter"
              selected={context.selectedChip === chip.id}
              onClick={() => handleChipClick(chip)}
              label={chip.label}
            />
          ))}
          {context.searchResults && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => send('CLEAR_SEARCH')}
              style={{ marginLeft: 'auto', color: 'var(--critical)' }}
            >
              Clear search
            </Button>
          )}
        </div>
      </div>

      {/* Main Grid: Sidebar Targets Tree (260px) + Content Gallery */}
      <div style={{ display: 'grid', gridTemplateColumns: '260px 1fr', gap: 20, alignItems: 'start' }}>
        {/* Left Sidebar: Platforms & Targets */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: 14,
          maxHeight: 750,
          overflowY: 'auto'
        }}>
          <div style={{
            fontSize: 11,
            fontWeight: 600,
            color: 'var(--text-muted)',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
            marginBottom: 10,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center'
          }}>
            <span>Harvested Targets</span>
            <button
              onClick={() => { loadPlatforms(); if (context.selectedPlatform) loadTargets(context.selectedPlatform); }}
              style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: 2 }}
              title="Refresh targets"
            >
              <FiRefreshCw size={11} />
            </button>
          </div>

          {context.platforms.length === 0 ? (
            <div style={{ color: 'var(--text-muted)', fontSize: 12, textAlign: 'center', padding: '20px 0' }}>
              No targets harvested yet.
            </div>
          ) : (
            context.platforms.map(plat => {
              const isPlatSel = context.selectedPlatform === plat;
              return (
                <div key={plat} style={{ marginBottom: 6 }}>
                  <div
                    onClick={() => send('SELECT_PLATFORM', { platform: plat })}
                    style={{
                      padding: '7px 10px',
                      borderRadius: 'var(--radius-sm)',
                      background: isPlatSel ? 'var(--accent-tint)' : 'transparent',
                      color: isPlatSel ? 'var(--accent)' : 'var(--text-primary)',
                      fontWeight: 600,
                      fontSize: 12,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      cursor: 'pointer'
                    }}
                  >
                    <span style={{ textTransform: 'capitalize' }}>{plat}</span>
                    {isPlatSel ? <FiChevronDown size={12} /> : <FiChevronRight size={12} />}
                  </div>

                  {isPlatSel && (
                    <div style={{ paddingLeft: 8, marginTop: 3 }}>
                      {context.targets.length === 0 ? (
                        <div style={{ fontSize: 11, color: 'var(--text-muted)', padding: '6px 8px' }}>
                          No targets in {plat}
                        </div>
                      ) : (
                        context.targets.map(tgt => {
                          const tgtName = typeof tgt === 'object' ? tgt.name : tgt;
                          const isTgtSel = (typeof context.selectedTarget === 'object' ? context.selectedTarget?.name : context.selectedTarget) === tgtName;
                          return (
                            <div
                              key={tgtName}
                              onClick={() => send('SELECT_TARGET', { target: tgtName })}
                              style={{
                                padding: '6px 8px',
                                borderRadius: 'var(--radius-sm)',
                                margin: '2px 0',
                                background: isTgtSel ? 'var(--bg-surface-2)' : 'transparent',
                                borderLeft: isTgtSel ? '2px solid var(--accent)' : '2px solid transparent',
                                color: isTgtSel ? 'var(--text-primary)' : 'var(--text-secondary)',
                                fontSize: 12,
                                fontWeight: isTgtSel ? 600 : 400,
                                cursor: 'pointer',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'space-between',
                                wordBreak: 'break-all'
                              }}
                            >
                              <div style={{ display: 'flex', alignItems: 'center', gap: 6, overflow: 'hidden' }}>
                                <FiUser size={11} style={{ color: isTgtSel ? 'var(--accent)' : 'var(--text-muted)' }} />
                                <span style={{ textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>
                                  @{tgtName}
                                </span>
                              </div>
                              {typeof tgt === 'object' && tgt.post_count !== undefined && (
                                <span style={{
                                  fontSize: 10,
                                  background: 'var(--bg-surface-2)',
                                  padding: '1px 5px',
                                  borderRadius: 4,
                                  color: 'var(--text-muted)',
                                  fontFamily: 'var(--font-mono)'
                                }}>
                                  {tgt.post_count}
                                </span>
                              )}
                            </div>
                          );
                        })
                      )}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* Right Content Area: Profile Card + Posts Gallery */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Target Profile Card (if exists) */}
          {context.profile && (
            <div style={{
              background: 'var(--bg-surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-md)',
              padding: 16,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <h2 style={{ margin: 0, fontSize: 16, fontWeight: 600, color: 'var(--text-primary)' }}>
                    {context.profile.fullName || context.profile.username || context.selectedTarget}
                  </h2>
                  <span style={{ fontSize: 12, color: 'var(--accent)', fontFamily: 'var(--font-mono)' }}>
                    @{context.profile.username || context.selectedTarget}
                  </span>
                </div>
                {context.profile.bio && (
                  <p style={{ margin: '4px 0 0', fontSize: 12, color: 'var(--text-secondary)', maxWidth: 680 }}>
                    {context.profile.bio}
                  </p>
                )}
              </div>

              <div style={{ display: 'flex', gap: 16, fontSize: 12 }}>
                {context.profile.followers !== undefined && context.profile.followers !== null && (
                  <div>
                    <span style={{ color: 'var(--text-muted)' }}>Followers: </span>
                    <strong style={{ fontFamily: 'var(--font-mono)' }}>{context.profile.followers.toLocaleString()}</strong>
                  </div>
                )}
                {context.profile.following !== undefined && context.profile.following !== null && (
                  <div>
                    <span style={{ color: 'var(--text-muted)' }}>Following: </span>
                    <strong style={{ fontFamily: 'var(--font-mono)' }}>{context.profile.following.toLocaleString()}</strong>
                  </div>
                )}
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>Posts captured: </span>
                  <strong style={{ fontFamily: 'var(--font-mono)', color: 'var(--accent)' }}>{context.posts.length}</strong>
                </div>
              </div>
            </div>
          )}

          {/* Posts Gallery */}
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                Captured Submissions & Posts ({context.posts.length})
              </div>
              <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                Click Inspect on any post to open inspector dossier
              </span>
            </div>

            {context.loadingPosts ? (
              <div style={{ textAlign: 'center', padding: '40px 0', color: 'var(--text-muted)' }}>
                <FiRefreshCw className="spin" size={20} style={{ marginBottom: 6 }} />
                <div style={{ fontSize: 12 }}>Loading harvested posts from vault...</div>
              </div>
            ) : context.posts.length === 0 ? (
              <EmptyState
                title="No posts captured"
                description={`No posts harvested yet for @${(typeof context.selectedTarget === 'object' ? context.selectedTarget?.name : context.selectedTarget) || 'target'}. Run a collection mission from Collection Studio.`}
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {context.posts.map(post => (
                  <PostCard
                    key={post.post_id || post.id}
                    post={post}
                    onInspect={() => handleInspectPost(post)}
                  />
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Inspector Slide-Over for Post Dossier */}
      <Inspector
        isOpen={!!context.inspectingPost}
        onClose={() => send('CLOSE_INSPECTOR')}
        title={context.inspectingPost ? `Post Dossier · ${context.inspectingPost.author_handle}` : 'Post Dossier'}
        subtitle={context.inspectingPost ? `ID: ${context.inspectingPost.post_id || context.inspectingPost.id} · ${context.inspectingPost.platform}` : ''}
        width="560px"
      >
        {context.inspectingPost && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* Post Summary Card */}
            <div style={{
              background: 'var(--bg-surface-2)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-sm)',
              padding: 12
            }}>
              <p style={{ margin: 0, fontSize: 13, lineHeight: 1.5, color: 'var(--text-primary)', whiteSpace: 'pre-wrap' }}>
                {context.inspectingPost.content_text || context.inspectingPost.caption || 'No text content.'}
              </p>
              <div style={{ display: 'flex', gap: 16, marginTop: 10, fontSize: 11, color: 'var(--text-muted)' }}>
                <span>Likes: <strong style={{ color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>{context.inspectingPost.current_metrics?.likes?.toLocaleString()}</strong></span>
                <span>Comments: <strong style={{ color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>{context.inspectingPost.current_metrics?.comments?.toLocaleString()}</strong></span>
                {context.inspectingPost.post_url && (
                  <a
                    href={context.inspectingPost.post_url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ color: 'var(--accent)', display: 'inline-flex', alignItems: 'center', gap: 3, textDecoration: 'none', marginLeft: 'auto' }}
                  >
                    View original <FiExternalLink size={10} />
                  </a>
                )}
              </div>
            </div>

            {/* Sub-Tabs Navigation */}
            <div style={{ display: 'flex', gap: 4, borderBottom: '1px solid var(--border)', paddingBottom: 6 }}>
              {[
                { id: 'comments', label: `Comments (${commentsList.length})`, icon: <FiMessageSquare size={12} /> },
                { id: 'likers', label: `Likers (${likersList.length})`, icon: <FiHeart size={12} /> },
                { id: 'media', label: `Media (${mediaFiles.length})`, icon: <FiVideo size={12} /> },
                { id: 'raw', label: 'Raw data', icon: <FiArchive size={12} /> },
              ].map(tab => (
                <button
                  key={tab.id}
                  onClick={() => send('SET_INSPECTOR_TAB', { tab: tab.id })}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6,
                    padding: '6px 10px',
                    borderRadius: 'var(--radius-sm)',
                    border: 'none',
                    background: context.activeTab === tab.id ? 'var(--accent-tint)' : 'transparent',
                    color: context.activeTab === tab.id ? 'var(--accent)' : 'var(--text-secondary)',
                    fontSize: 12,
                    fontWeight: 500,
                    cursor: 'pointer'
                  }}
                >
                  {tab.icon}
                  <span>{tab.label}</span>
                </button>
              ))}
            </div>

            {/* Sub-Tab 1: Comments */}
            {context.activeTab === 'comments' && (
              <div>
                {commentsList.length > 5 && (
                  <input
                    type="text"
                    placeholder="Filter comments..."
                    value={commentSearch}
                    onChange={e => setCommentSearch(e.target.value)}
                    style={{
                      width: '100%',
                      boxSizing: 'border-box',
                      padding: '6px 10px',
                      borderRadius: 'var(--radius-sm)',
                      background: 'var(--bg-surface-2)',
                      border: '1px solid var(--border)',
                      color: 'var(--text-primary)',
                      fontSize: 12,
                      marginBottom: 10,
                      outline: 'none'
                    }}
                  />
                )}

                {commentsList.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', fontStyle: 'italic', padding: '16px 0' }}>
                    No comments archived for this post.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 400, overflowY: 'auto' }}>
                    {commentsList
                      .filter(c => {
                        if (!commentSearch.trim()) return true;
                        const q = commentSearch.toLowerCase();
                        return (c.username || '').toLowerCase().includes(q) || (c.text || '').toLowerCase().includes(q);
                      })
                      .map((c, idx) => (
                        <div
                          key={idx}
                          style={{
                            padding: '8px 10px',
                            borderRadius: 'var(--radius-sm)',
                            background: 'var(--bg-surface-2)',
                            border: '1px solid var(--border)',
                            fontSize: 12
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 3 }}>
                            <strong style={{ color: 'var(--accent)' }}>@{c.username || c.author || 'user'}</strong>
                            <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{c.posted_at || c.timestamp || ''}</span>
                          </div>
                          <div style={{ color: 'var(--text-secondary)', lineHeight: 1.4 }}>
                            {c.text || c.content}
                          </div>
                        </div>
                      ))}
                  </div>
                )}
              </div>
            )}

            {/* Sub-Tab 2: Likers */}
            {context.activeTab === 'likers' && (
              <div>
                {likersList.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', fontStyle: 'italic', padding: '16px 0' }}>
                    No individual likers list captured. Total recorded likes: {context.inspectingPost.current_metrics?.likes?.toLocaleString()}.
                  </div>
                ) : (
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 8, maxHeight: 400, overflowY: 'auto' }}>
                    {likersList.map((liker, lIdx) => (
                      <div
                        key={lIdx}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: 8,
                          padding: '6px 8px',
                          background: 'var(--bg-surface-2)',
                          border: '1px solid var(--border)',
                          borderRadius: 'var(--radius-sm)',
                          fontSize: 12
                        }}
                      >
                        <div style={{
                          width: 24,
                          height: 24,
                          borderRadius: '50%',
                          background: 'var(--accent-tint)',
                          color: 'var(--accent)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontSize: 11,
                          fontWeight: 600
                        }}>
                          {(liker.username || 'U')[0].toUpperCase()}
                        </div>
                        <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          <span style={{ color: 'var(--text-primary)', fontWeight: 500 }}>@{liker.username}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Sub-Tab 3: Media */}
            {context.activeTab === 'media' && (
              <div>
                {mediaFiles.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', fontStyle: 'italic', padding: '16px 0' }}>
                    No media assets downloaded for this post.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxHeight: 450, overflowY: 'auto' }}>
                    {mediaFiles.map((m, mIdx) => {
                      const tgtName = typeof context.selectedTarget === 'object' ? context.selectedTarget.name : context.selectedTarget;
                      const mUrl = typeof m === 'string' ? m : (m.local_path ? `/api/fleet/media/${context.selectedPlatform}/${tgtName}/${context.inspectingPost.post_id || context.inspectingPost.id}/${m.local_path}` : m.media_url);
                      const resolvedUrl = mUrl?.startsWith('/api/media/') ? mUrl.replace('/api/media/', '/api/fleet/media/') : mUrl;
                      const isVideo = (typeof m === 'object' && m.media_type === 'video') || resolvedUrl?.endsWith('.mp4');

                      return (
                        <div
                          key={mIdx}
                          style={{
                            background: 'var(--bg-surface-2)',
                            border: '1px solid var(--border)',
                            borderRadius: 'var(--radius-sm)',
                            padding: 8
                          }}
                        >
                          {isVideo ? (
                            <video controls src={resolvedUrl} style={{ width: '100%', maxHeight: 260, borderRadius: 4, background: '#000' }} />
                          ) : (
                            <img src={resolvedUrl} alt="" style={{ width: '100%', maxHeight: 260, objectFit: 'contain', borderRadius: 4, background: '#000' }} />
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            {/* Sub-Tab 4: Raw JSON */}
            {context.activeTab === 'raw' && (
              <div>
                <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 6 }}>
                  <Button variant="ghost" size="sm" onClick={() => handleCopyRaw(currentDetails)}>
                    <FiCopy size={11} style={{ marginRight: 4 }} />
                    {copiedRaw ? 'Copied' : 'Copy JSON'}
                  </Button>
                </div>
                <pre style={{
                  background: 'var(--bg-surface-2)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-sm)',
                  padding: 10,
                  fontSize: 11,
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--text-secondary)',
                  maxHeight: 400,
                  overflowY: 'auto',
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-all'
                }}>
                  {JSON.stringify(currentDetails, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}
      </Inspector>
    </div>
  );
}
