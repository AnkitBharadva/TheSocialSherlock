import React, { useState, useEffect, useMemo } from 'react';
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
  FiCheckCircle
} from 'react-icons/fi';

const ENTITY_CHIPS = [
  { id: 'phone', label: 'Phone Numbers', icon: '📞' },
  { id: 'btc', label: 'Bitcoin', icon: '₿' },
  { id: 'eth', label: 'Ethereum', icon: 'Ξ' },
  { id: 'sol', label: 'Solana', icon: '◎' },
  { id: 'tg_invite', label: 'Telegram Invites', icon: '✈️' },
  { id: 'email', label: 'Emails', icon: '✉️' },
];

export default function FleetDataVault() {
  const [platforms, setPlatforms] = useState([]);
  const [selectedPlatform, setSelectedPlatform] = useState('');
  const [targets, setTargets] = useState([]);
  const [selectedTarget, setSelectedTarget] = useState(null);

  const [profile, setProfile] = useState(null);
  const [posts, setPosts] = useState([]);
  const [loadingPosts, setLoadingPosts] = useState(false);
  const [expandedPostId, setExpandedPostId] = useState(null);
  const [activePostTab, setActivePostTab] = useState({}); // postId -> 'comments' | 'likers' | 'media' | 'raw'
  const [postDetails, setPostDetails] = useState({});
  const [likerSearch, setLikerSearch] = useState('');
  const [commentSearch, setCommentSearch] = useState('');

  // Sync to PostgreSQL Investigation Vault
  const [syncingVault, setSyncingVault] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState(null);

  // FTS5 Search
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState(null);
  const [searching, setSearching] = useState(false);
  const [selectedChip, setSelectedChip] = useState(null);

  const loadPlatforms = async () => {
    try {
      const res = await api.fleetGetPlatforms();
      const plats = Array.isArray(res) ? res : (res?.platforms || []);
      setPlatforms(plats);
      if (plats.length > 0 && !selectedPlatform) {
        setSelectedPlatform(plats[0]);
      }
    } catch (e) {
      console.error('Failed to load platforms:', e);
    }
  };

  const loadTargets = async (plat) => {
    if (!plat) return;
    try {
      const res = await api.fleetGetTargets(plat);
      const rawTgts = Array.isArray(res) ? res : (res?.targets || []);
      setTargets(rawTgts);
      if (rawTgts.length > 0) {
        const first = typeof rawTgts[0] === 'object' ? rawTgts[0].name : rawTgts[0];
        setSelectedTarget(first);
      } else {
        setSelectedTarget(null);
        setProfile(null);
        setPosts([]);
      }
    } catch (e) {
      console.error('Failed to load targets:', e);
      setTargets([]);
    }
  };

  useEffect(() => {
    loadPlatforms();
  }, []);

  useEffect(() => {
    if (selectedPlatform) {
      loadTargets(selectedPlatform);
    }
  }, [selectedPlatform]);

  useEffect(() => {
    if (selectedPlatform && selectedTarget) {
      loadTargetData(selectedPlatform, selectedTarget);
    }
  }, [selectedPlatform, selectedTarget]);

  const loadTargetData = async (plat, tgt) => {
    const tgtName = typeof tgt === 'object' ? tgt.name : tgt;
    if (!plat || !tgtName) return;
    setLoadingPosts(true);
    setProfile(null);
    setPosts([]);
    setExpandedPostId(null);
    setSyncFeedback(null);
    try {
      const profRes = await api.fleetGetProfile(plat, tgtName).catch(() => null);
      if (profRes) setProfile(profRes.profile || profRes);

      const postsRes = await api.fleetGetPosts(plat, tgtName).catch(() => []);
      const postsArray = Array.isArray(postsRes) ? postsRes : (postsRes?.posts || []);
      setPosts(postsArray);
    } finally {
      setLoadingPosts(false);
    }
  };

  const handleToggleExpandPost = async (postId) => {
    if (expandedPostId === postId) {
      setExpandedPostId(null);
      return;
    }
    setExpandedPostId(postId);
    if (!activePostTab[postId]) {
      setActivePostTab(prev => ({ ...prev, [postId]: 'comments' }));
    }

    if (!postDetails[postId]) {
      try {
        const res = await api.fleetGetPostDetails(selectedPlatform, selectedTarget, postId);
        const detailsObj = res?.post || res;
        setPostDetails(prev => ({ ...prev, [postId]: detailsObj }));
      } catch (err) {
        console.error('Failed to load post details:', err);
      }
    }
  };

  const handleSyncToVault = async () => {
    if (!selectedPlatform || !selectedTarget) return;
    setSyncingVault(true);
    setSyncFeedback(null);
    try {
      const res = await api.fleetSyncToVault(selectedPlatform, selectedTarget);
      setSyncFeedback({
        type: 'success',
        message: res.message || `Successfully synced @${selectedTarget} into PostgreSQL Investigation Vault!`
      });
    } catch (err) {
      setSyncFeedback({
        type: 'error',
        message: err.message || 'Database sync encountered an error. Check server logs.'
      });
    } finally {
      setSyncingVault(false);
    }
  };

  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    if (!searchQuery.trim()) {
      setSearchResults(null);
      return;
    }
    setSearching(true);
    try {
      const res = await api.fleetVaultSearch({ q: searchQuery, platform: selectedPlatform || undefined });
      setSearchResults(Array.isArray(res) ? res : (res?.results || []));
    } catch (err) {
      alert(`Search failed: ${err.message}`);
    } finally {
      setSearching(false);
    }
  };

  const handleChipClick = (chip) => {
    if (selectedChip === chip.id) {
      setSelectedChip(null);
      setSearchQuery('');
      setSearchResults(null);
    } else {
      setSelectedChip(chip.id);
      setSearchQuery(`type:${chip.id}`);
      api.fleetVaultSearch({ entity_type: chip.id }).then(res => {
        setSearchResults(Array.isArray(res) ? res : (res?.results || []));
      }).catch(() => {});
    }
  };

  const handleExportPDF = () => {
    if (!selectedPlatform || !selectedTarget) return;
    const url = `/api/fleet/export/pdf?platform=${selectedPlatform}&target=${selectedTarget}&download=true`;
    window.open(url, '_blank');
  };

  // Normalized Profile Data
  const normProfile = useMemo(() => {
    if (!profile) return null;
    const ident = profile.identity || {};
    const stats = profile.bio_stats || {};
    return {
      username: ident.username || profile.username || selectedTarget,
      fullName: ident.full_name || profile.full_name || selectedTarget,
      bio: stats.bio || profile.biography || profile.bio || '',
      followers: stats.follower_count ?? profile.followers_count ?? profile.follower_count ?? null,
      following: stats.following_count ?? profile.following_count ?? null,
      postsCount: stats.post_count ?? profile.posts_count ?? profile.post_count ?? posts.length,
      isVerified: ident.is_verified ?? profile.is_verified ?? false,
      profilePicLocal: ident.profile_pic_local || 'profile_photo.jpg',
      profilePicUrl: ident.profile_pic_url || profile.profile_pic_url,
      accountType: ident.account_type || profile.account_type || 'personal',
    };
  }, [profile, selectedTarget, posts.length]);

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20, flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiArchive color="#38bdf8" /> Osam Data Vault & Evidence Browser
          </h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Full-text search, verified comment threads, likers lists, downloaded video media, and investigation dossiers.
          </p>
        </div>

        {selectedTarget && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {/* Sync to PostgreSQL Investigation Vault */}
            <button
              onClick={handleSyncToVault}
              disabled={syncingVault}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                padding: '9px 16px',
                borderRadius: 8,
                background: 'rgba(16, 185, 129, 0.15)',
                border: '1px solid #10b981',
                color: '#34d399',
                fontWeight: 600,
                fontSize: 13,
                cursor: syncingVault ? 'wait' : 'pointer',
                transition: 'all 0.2s'
              }}
              title="Sync scraped target posts and comments into central PostgreSQL database"
            >
              {syncingVault ? <FiRefreshCw className="spin" size={15} /> : <FiDatabase size={15} />}
              <span>{syncingVault ? 'Syncing to Database...' : 'Sync to Investigation Vault'}</span>
            </button>

            {/* Export PDF Dossier */}
            <button
              onClick={handleExportPDF}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                padding: '9px 16px',
                borderRadius: 8,
                background: 'linear-gradient(135deg, #1f6cc6, #38bdf8)',
                color: '#fff',
                border: 'none',
                fontWeight: 600,
                fontSize: 13,
                cursor: 'pointer'
              }}
            >
              <FiFileText size={15} /> Export PDF Dossier
            </button>
          </div>
        )}
      </div>

      {/* Sync Feedback Alert */}
      {syncFeedback && (
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          padding: '12px 16px',
          borderRadius: 8,
          marginBottom: 16,
          background: syncFeedback.type === 'success' ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.12)',
          border: `1px solid ${syncFeedback.type === 'success' ? '#10b981' : '#ef4444'}`,
          color: syncFeedback.type === 'success' ? '#34d399' : '#f87171',
          fontSize: 13
        }}>
          {syncFeedback.type === 'success' ? <FiCheckCircle size={18} /> : <FiAlertCircle size={18} />}
          <span>{syncFeedback.message}</span>
          <button
            onClick={() => setSyncFeedback(null)}
            style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', fontSize: 16 }}
          >
            ✕
          </button>
        </div>
      )}

      {/* Global FTS5 Search & Entity Chips */}
      <div style={{
        background: 'rgba(15, 20, 34, 0.78)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: 12,
        padding: 16,
        marginBottom: 20
      }}>
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
          <div style={{ position: 'relative', flex: 1 }}>
            <FiSearch style={{ position: 'absolute', left: 12, top: 12, color: '#64748b' }} size={16} />
            <input
              type="text"
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              placeholder="Search across all posts, captions, comments, and IOC entities..."
              style={{
                width: '100%',
                boxSizing: 'border-box',
                padding: '10px 14px 10px 38px',
                borderRadius: 8,
                background: 'rgba(10, 14, 26, 0.8)',
                border: '1px solid rgba(255,255,255,0.1)',
                color: '#fff',
                fontSize: 13
              }}
            />
          </div>
          <button
            type="submit"
            disabled={searching}
            style={{
              padding: '0 20px',
              borderRadius: 8,
              background: '#1f6cc6',
              color: '#fff',
              border: 'none',
              fontWeight: 600,
              fontSize: 13,
              cursor: 'pointer'
            }}
          >
            {searching ? 'Searching...' : 'Search Vault'}
          </button>
        </form>

        {/* Quick Entity Chips */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
          <span style={{ fontSize: 11, color: '#64748b', fontWeight: 700, textTransform: 'uppercase' }}>
            Quick Entity Filters:
          </span>
          {ENTITY_CHIPS.map(chip => (
            <button
              key={chip.id}
              onClick={() => handleChipClick(chip)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '4px 10px',
                borderRadius: 20,
                border: selectedChip === chip.id ? '1px solid #38bdf8' : '1px solid rgba(255,255,255,0.08)',
                background: selectedChip === chip.id ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255,255,255,0.03)',
                color: selectedChip === chip.id ? '#38bdf8' : '#cbd5e1',
                fontSize: 12,
                cursor: 'pointer'
              }}
            >
              <span>{chip.icon}</span>
              <span>{chip.label}</span>
            </button>
          ))}
          {searchResults && (
            <button
              onClick={() => { setSearchResults(null); setSearchQuery(''); setSelectedChip(null); }}
              style={{
                marginLeft: 'auto',
                background: 'none',
                border: 'none',
                color: '#ef4444',
                fontSize: 12,
                cursor: 'pointer'
              }}
            >
              Clear Search Results
            </button>
          )}
        </div>
      </div>

      {/* Main Layout: Sidebar Tree + Content Gallery */}
      <div style={{ display: 'grid', gridTemplateColumns: '290px 1fr', gap: 20, alignItems: 'start' }}>
        {/* Left Sidebar: Platforms & Targets Tree */}
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 12,
          padding: 16,
          maxHeight: 800,
          overflowY: 'auto'
        }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase', marginBottom: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>Harvested Targets</span>
            <button
              onClick={() => { loadPlatforms(); if (selectedPlatform) loadTargets(selectedPlatform); }}
              style={{ background: 'none', border: 'none', color: '#38bdf8', cursor: 'pointer', padding: 2 }}
              title="Refresh targets list"
            >
              <FiRefreshCw size={13} />
            </button>
          </div>

          {platforms.length === 0 ? (
            <div style={{ color: '#64748b', fontSize: 13, textAlign: 'center', padding: '24px 0' }}>
              No platform targets scraped yet.
            </div>
          ) : (
            platforms.map(plat => {
              const isPlatSel = selectedPlatform === plat;
              return (
                <div key={plat} style={{ marginBottom: 10 }}>
                  <div
                    onClick={() => setSelectedPlatform(plat)}
                    style={{
                      padding: '9px 12px',
                      borderRadius: 8,
                      background: isPlatSel ? 'rgba(56, 189, 248, 0.15)' : 'rgba(255,255,255,0.02)',
                      color: isPlatSel ? '#38bdf8' : '#e2e8f0',
                      fontWeight: 700,
                      fontSize: 13,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      cursor: 'pointer'
                    }}
                  >
                    <span style={{ textTransform: 'capitalize' }}>{plat}</span>
                    {isPlatSel ? <FiChevronDown size={14} /> : <FiChevronRight size={14} />}
                  </div>

                  {isPlatSel && (
                    <div style={{ paddingLeft: 8, marginTop: 4 }}>
                      {targets.length === 0 ? (
                        <div style={{ fontSize: 12, color: '#64748b', padding: '8px 10px' }}>
                          No targets in {plat}
                        </div>
                      ) : (
                        targets.map(tgt => {
                          const tgtName = typeof tgt === 'object' ? tgt.name : tgt;
                          const isTgtSel = selectedTarget === tgtName;
                          return (
                            <div
                              key={tgtName}
                              onClick={() => setSelectedTarget(tgtName)}
                              style={{
                                padding: '8px 10px',
                                borderRadius: 6,
                                margin: '3px 0',
                                background: isTgtSel ? 'linear-gradient(135deg, rgba(31, 108, 198, 0.4), rgba(56, 189, 248, 0.2))' : 'transparent',
                                border: isTgtSel ? '1px solid #38bdf8' : '1px solid transparent',
                                color: isTgtSel ? '#fff' : '#94a3b8',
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
                                <FiUser size={12} color={isTgtSel ? '#38bdf8' : '#64748b'} />
                                <span style={{ textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>
                                  @{tgtName}
                                </span>
                              </div>
                              {typeof tgt === 'object' && tgt.post_count !== undefined && (
                                <span style={{
                                  fontSize: 10,
                                  background: isTgtSel ? 'rgba(56, 189, 248, 0.3)' : 'rgba(255,255,255,0.06)',
                                  padding: '1px 6px',
                                  borderRadius: 10,
                                  color: isTgtSel ? '#fff' : '#38bdf8',
                                  fontWeight: 600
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

        {/* Right Content Area: Profile Banner & Posts */}
        <div>
          {/* If Search Active, Show Search Results */}
          {searchResults ? (
            <div style={{
              background: 'rgba(15, 20, 34, 0.78)',
              border: '1px solid rgba(255, 255, 255, 0.08)',
              borderRadius: 12,
              padding: 20
            }}>
              <h3 style={{ fontSize: 16, margin: '0 0 16px' }}>
                Search Results ({searchResults.length} matches)
              </h3>
              {searchResults.length === 0 ? (
                <div style={{ color: '#64748b', padding: '20px 0', textAlign: 'center' }}>
                  No matches found in FTS5 index.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  {searchResults.map((res, i) => (
                    <div key={i} style={{
                      padding: 14,
                      background: 'rgba(10, 14, 26, 0.7)',
                      border: '1px solid rgba(255,255,255,0.06)',
                      borderRadius: 8
                    }}>
                      <div style={{ fontSize: 11, color: '#38bdf8', fontWeight: 700, textTransform: 'uppercase' }}>
                        {res.platform} // {res.target} • {res.content_type || 'post'}
                      </div>
                      <div style={{ fontSize: 13, color: '#f1f5f9', marginTop: 6, lineHeight: 1.5 }}>
                        {res.snippet || res.content_text || res.matched_text}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <>
              {/* Profile Header Card */}
              {normProfile && (
                <div style={{
                  background: 'rgba(15, 20, 34, 0.78)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  borderRadius: 12,
                  padding: 20,
                  marginBottom: 20,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 20
                }}>
                  {/* Avatar with local/remote/letter fallbacks */}
                  <div style={{ position: 'relative' }}>
                    <img
                      src={`/api/fleet/media/${selectedPlatform}/${selectedTarget}/${normProfile.profilePicLocal}`}
                      onError={(e) => {
                        if (normProfile.profilePicUrl && e.target.src !== normProfile.profilePicUrl) {
                          e.target.src = normProfile.profilePicUrl;
                        } else {
                          e.target.style.display = 'none';
                          const fallbackEl = document.getElementById('avatar-fallback');
                          if (fallbackEl) fallbackEl.style.display = 'flex';
                        }
                      }}
                      alt=""
                      style={{ width: 72, height: 72, borderRadius: '50%', objectFit: 'cover', border: '2px solid #38bdf8' }}
                    />
                    <div
                      id="avatar-fallback"
                      style={{
                        display: 'none',
                        width: 72,
                        height: 72,
                        borderRadius: '50%',
                        background: 'rgba(56, 189, 248, 0.2)',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: 24,
                        fontWeight: 700,
                        color: '#38bdf8',
                        border: '2px solid #38bdf8'
                      }}
                    >
                      {(selectedTarget || 'T')[0].toUpperCase()}
                    </div>
                  </div>

                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800 }}>
                        {normProfile.fullName}
                      </h2>
                      {normProfile.isVerified && (
                        <span title="Verified Account" style={{ color: '#38bdf8', fontSize: 16 }}>✓</span>
                      )}
                      <span style={{ fontSize: 13, color: '#38bdf8' }}>@{normProfile.username}</span>
                    </div>

                    {normProfile.bio && (
                      <p style={{ margin: '6px 0', fontSize: 13, color: '#cbd5e1', lineHeight: 1.4 }}>
                        {normProfile.bio}
                      </p>
                    )}

                    <div style={{ display: 'flex', gap: 20, marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
                      {normProfile.followers !== null && (
                        <span>Followers: <strong style={{ color: '#f8fafc' }}>{normProfile.followers.toLocaleString()}</strong></span>
                      )}
                      {normProfile.following !== null && (
                        <span>Following: <strong style={{ color: '#f8fafc' }}>{normProfile.following.toLocaleString()}</strong></span>
                      )}
                      {normProfile.postsCount !== null && (
                        <span>Harvested Posts: <strong style={{ color: '#38bdf8' }}>{normProfile.postsCount.toLocaleString()}</strong></span>
                      )}
                      <span>Platform: <strong style={{ color: '#f8fafc', textTransform: 'capitalize' }}>{selectedPlatform}</strong></span>
                    </div>
                  </div>
                </div>
              )}

              {/* Posts Gallery */}
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
                  <h3 style={{ fontSize: 16, fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
                    Captured Submissions & Posts ({posts.length})
                  </h3>
                  <span style={{ fontSize: 12, color: '#64748b' }}>
                    Click "Inspect Discussion & Likers" on any post to inspect full metadata
                  </span>
                </div>

                {loadingPosts ? (
                  <div style={{ textAlign: 'center', padding: '40px 0', color: '#94a3b8' }}>
                    <FiRefreshCw className="spin" size={24} style={{ marginBottom: 8 }} />
                    <div>Loading harvested posts from vault...</div>
                  </div>
                ) : posts.length === 0 ? (
                  <div style={{
                    padding: 40,
                    textAlign: 'center',
                    background: 'rgba(15, 20, 34, 0.5)',
                    borderRadius: 12,
                    border: '1px dashed rgba(255,255,255,0.1)',
                    color: '#64748b'
                  }}>
                    No posts harvested yet for @{selectedTarget}. Run a scrape mission from Fleet Studio.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                    {posts.map(post => {
                      const isExp = expandedPostId === post.post_id;
                      const details = postDetails[post.post_id] || {};
                      const postInfo = details.post_details || details.post || details;
                      const commentsList = details.comments || postInfo.comments || [];
                      const likersList = postInfo.likers || details.likers || [];
                      const mediaFiles = details.media_files || postInfo.media || [];
                      const currentTab = activePostTab[post.post_id] || 'comments';

                      // Engagement stats
                      const likeCount = post.like_count ?? post.likes_count ?? postInfo.engagement?.like_count ?? 0;
                      const commentCount = post.comment_count ?? post.comments_count ?? postInfo.engagement?.comment_count ?? commentsList.length;
                      const shareCount = post.share_count ?? post.shares_count ?? postInfo.engagement?.share_count ?? null;
                      const playCount = postInfo.engagement?.play_count ?? postInfo.engagement?.view_count ?? null;
                      const postDate = post.posted_at || post.timestamp || post.created_at || 'Recent';

                      return (
                        <div
                          key={post.post_id}
                          style={{
                            background: 'rgba(15, 20, 34, 0.78)',
                            border: isExp ? '1px solid #38bdf8' : '1px solid rgba(255, 255, 255, 0.08)',
                            borderRadius: 12,
                            padding: 18,
                            transition: 'all 0.2s'
                          }}
                        >
                          {/* Post Meta Header */}
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 10 }}>
                            <div style={{ fontSize: 12, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                              <span style={{
                                padding: '2px 8px',
                                borderRadius: 4,
                                background: post.post_type === 'video' ? 'rgba(239, 68, 68, 0.2)' : 'rgba(56, 189, 248, 0.2)',
                                color: post.post_type === 'video' ? '#f87171' : '#38bdf8',
                                fontWeight: 700,
                                fontSize: 11,
                                textTransform: 'uppercase'
                              }}>
                                {post.post_type || 'POST'}
                              </span>
                              <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                                <FiClock size={12} />
                                <span>{postDate}</span>
                              </div>
                              <span style={{ color: '#475569' }}>•</span>
                              <span style={{ fontFamily: 'monospace', color: '#64748b' }}>ID: {post.post_id}</span>
                            </div>

                            {post.post_url && (
                              <a
                                href={post.post_url}
                                target="_blank"
                                rel="noreferrer"
                                style={{ color: '#38bdf8', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4, textDecoration: 'none' }}
                              >
                                View on Instagram <FiExternalLink size={12} />
                              </a>
                            )}
                          </div>

                          {/* Post Caption */}
                          <div style={{ fontSize: 14, color: '#f1f5f9', lineHeight: 1.55, marginBottom: 14, whiteSpace: 'pre-wrap' }}>
                            {post.caption || post.content_text || post.text || 'No text content'}
                          </div>

                          {/* Metrics & Expand Trigger */}
                          <div style={{ display: 'flex', alignItems: 'center', gap: 18, fontSize: 12, color: '#94a3b8', flexWrap: 'wrap' }}>
                            <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                              <FiHeart size={14} color="#f43f5e" /> <strong style={{ color: '#f8fafc' }}>{likeCount.toLocaleString()}</strong> likes
                            </span>
                            <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                              <FiMessageSquare size={14} color="#38bdf8" /> <strong style={{ color: '#f8fafc' }}>{commentCount.toLocaleString()}</strong> comments
                            </span>
                            {playCount !== null && (
                              <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                                <FiPlay size={14} color="#a855f7" /> <strong style={{ color: '#f8fafc' }}>{playCount.toLocaleString()}</strong> plays
                              </span>
                            )}
                            {shareCount !== null && (
                              <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                                <FiRepeat size={14} color="#10b981" /> <strong style={{ color: '#f8fafc' }}>{shareCount.toLocaleString()}</strong> shares
                              </span>
                            )}

                            <button
                              onClick={() => handleToggleExpandPost(post.post_id)}
                              style={{
                                marginLeft: 'auto',
                                background: isExp ? '#1f6cc6' : 'rgba(56, 189, 248, 0.12)',
                                border: isExp ? 'none' : '1px solid rgba(56, 189, 248, 0.3)',
                                color: isExp ? '#fff' : '#38bdf8',
                                padding: '6px 14px',
                                borderRadius: 6,
                                fontSize: 12,
                                fontWeight: 600,
                                cursor: 'pointer',
                                display: 'flex',
                                alignItems: 'center',
                                gap: 6,
                                transition: 'all 0.15s'
                              }}
                            >
                              <span>{isExp ? 'Collapse Post Dossier' : 'Inspect Discussion & Likers'}</span>
                              {isExp ? <FiChevronDown size={14} /> : <FiChevronRight size={14} />}
                            </button>
                          </div>

                          {/* Expanded Full Dossier View */}
                          {isExp && (
                            <div style={{
                              marginTop: 18,
                              paddingTop: 16,
                              borderTop: '1px solid rgba(255,255,255,0.08)'
                            }}>
                              {/* Sub-Tabs Navigation */}
                              <div style={{ display: 'flex', gap: 10, borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: 10, marginBottom: 16 }}>
                                <button
                                  onClick={() => setActivePostTab(prev => ({ ...prev, [post.post_id]: 'comments' }))}
                                  style={{
                                    padding: '6px 14px',
                                    borderRadius: 6,
                                    border: 'none',
                                    background: currentTab === 'comments' ? '#1f6cc6' : 'rgba(255,255,255,0.04)',
                                    color: currentTab === 'comments' ? '#fff' : '#94a3b8',
                                    fontSize: 12,
                                    fontWeight: 600,
                                    cursor: 'pointer',
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: 6
                                  }}
                                >
                                  <FiMessageSquare size={13} />
                                  <span>Thread Comments ({commentsList.length})</span>
                                </button>

                                <button
                                  onClick={() => setActivePostTab(prev => ({ ...prev, [post.post_id]: 'likers' }))}
                                  style={{
                                    padding: '6px 14px',
                                    borderRadius: 6,
                                    border: 'none',
                                    background: currentTab === 'likers' ? '#1f6cc6' : 'rgba(255,255,255,0.04)',
                                    color: currentTab === 'likers' ? '#fff' : '#94a3b8',
                                    fontSize: 12,
                                    fontWeight: 600,
                                    cursor: 'pointer',
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: 6
                                  }}
                                >
                                  <FiHeart size={13} />
                                  <span>Likers List ({likersList.length})</span>
                                </button>

                                <button
                                  onClick={() => setActivePostTab(prev => ({ ...prev, [post.post_id]: 'media' }))}
                                  style={{
                                    padding: '6px 14px',
                                    borderRadius: 6,
                                    border: 'none',
                                    background: currentTab === 'media' ? '#1f6cc6' : 'rgba(255,255,255,0.04)',
                                    color: currentTab === 'media' ? '#fff' : '#94a3b8',
                                    fontSize: 12,
                                    fontWeight: 600,
                                    cursor: 'pointer',
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: 6
                                  }}
                                >
                                  <FiVideo size={13} />
                                  <span>Media & Videos ({mediaFiles.length})</span>
                                </button>

                                <button
                                  onClick={() => setActivePostTab(prev => ({ ...prev, [post.post_id]: 'raw' }))}
                                  style={{
                                    padding: '6px 14px',
                                    borderRadius: 6,
                                    border: 'none',
                                    background: currentTab === 'raw' ? '#1f6cc6' : 'rgba(255,255,255,0.04)',
                                    color: currentTab === 'raw' ? '#fff' : '#94a3b8',
                                    fontSize: 12,
                                    fontWeight: 600,
                                    cursor: 'pointer',
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: 6
                                  }}
                                >
                                  <FiArchive size={13} />
                                  <span>Raw Forensics JSON</span>
                                </button>
                              </div>

                              {/* TAB 1: COMMENTS */}
                              {currentTab === 'comments' && (
                                <div>
                                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                                    <div style={{ fontSize: 13, fontWeight: 700, color: '#f1f5f9' }}>
                                      Scraped Discussion Thread ({commentsList.length} comments verified)
                                    </div>
                                    {commentsList.length > 5 && (
                                      <input
                                        type="text"
                                        placeholder="Filter comments by author or keyword..."
                                        value={commentSearch}
                                        onChange={e => setCommentSearch(e.target.value)}
                                        style={{
                                          padding: '5px 10px',
                                          borderRadius: 6,
                                          background: 'rgba(10, 14, 26, 0.7)',
                                          border: '1px solid rgba(255,255,255,0.1)',
                                          color: '#fff',
                                          fontSize: 12,
                                          width: 250
                                        }}
                                      />
                                    )}
                                  </div>

                                  {commentsList.length === 0 ? (
                                    <div style={{ fontSize: 13, color: '#64748b', fontStyle: 'italic', padding: '16px 0' }}>
                                      No comments archived for this post.
                                    </div>
                                  ) : (
                                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, maxHeight: 450, overflowY: 'auto' }}>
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
                                              padding: '10px 14px',
                                              borderRadius: 8,
                                              background: 'rgba(10, 14, 26, 0.6)',
                                              border: '1px solid rgba(255,255,255,0.05)',
                                              fontSize: 13
                                            }}
                                          >
                                            {/* Commenter Bar */}
                                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                                              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                                                {c.profile_pic_url ? (
                                                  <img
                                                    src={c.profile_pic_url}
                                                    alt=""
                                                    style={{ width: 22, height: 22, borderRadius: '50%', objectFit: 'cover' }}
                                                    onError={e => { e.target.style.display = 'none'; }}
                                                  />
                                                ) : (
                                                  <FiUser size={14} color="#38bdf8" />
                                                )}
                                                <strong style={{ color: '#38bdf8' }}>@{c.username || c.author || 'user'}</strong>
                                                {c.is_verified && <span title="Verified" style={{ color: '#38bdf8', fontSize: 11 }}>✓</span>}
                                              </div>
                                              <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: '#64748b', fontSize: 11 }}>
                                                {c.like_count !== undefined && c.like_count > 0 && (
                                                  <span style={{ color: '#f43f5e', display: 'flex', alignItems: 'center', gap: 3 }}>
                                                    <FiHeart size={11} /> {c.like_count.toLocaleString()}
                                                  </span>
                                                )}
                                                <span>{c.posted_at || c.timestamp || ''}</span>
                                              </div>
                                            </div>

                                            {/* Comment Text */}
                                            <div style={{ color: '#cbd5e1', lineHeight: 1.45, whiteSpace: 'pre-wrap' }}>
                                              {c.text || c.content}
                                            </div>

                                            {/* Nested Replies */}
                                            {c.replies && c.replies.length > 0 && (
                                              <div style={{ marginTop: 8, paddingLeft: 14, borderLeft: '2px solid rgba(56, 189, 248, 0.3)', display: 'flex', flexDirection: 'column', gap: 6 }}>
                                                {c.replies.map((r, rIdx) => (
                                                  <div key={rIdx} style={{ fontSize: 12, background: 'rgba(255,255,255,0.02)', padding: '6px 10px', borderRadius: 6 }}>
                                                    <div style={{ display: 'flex', justifyContent: 'space-between', color: '#94a3b8', marginBottom: 2 }}>
                                                      <span style={{ color: '#38bdf8', fontWeight: 600 }}>@{r.username}</span>
                                                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                                                        {r.like_count > 0 && <span style={{ color: '#f43f5e' }}>❤️ {r.like_count}</span>}
                                                        <span>{r.posted_at || ''}</span>
                                                      </div>
                                                    </div>
                                                    <div style={{ color: '#e2e8f0' }}>{r.text}</div>
                                                  </div>
                                                ))}
                                              </div>
                                            )}
                                          </div>
                                        ))}
                                    </div>
                                  )}
                                </div>
                              )}

                              {/* TAB 2: LIKERS LIST */}
                              {currentTab === 'likers' && (
                                <div>
                                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, flexWrap: 'wrap', gap: 10 }}>
                                    <div style={{ fontSize: 13, fontWeight: 700, color: '#f1f5f9' }}>
                                      Captured Likers & Reacters ({likersList.length} user profiles scraped)
                                    </div>
                                    {likersList.length > 0 && (
                                      <input
                                        type="text"
                                        placeholder="Filter likers by handle or name..."
                                        value={likerSearch}
                                        onChange={e => setLikerSearch(e.target.value)}
                                        style={{
                                          padding: '5px 10px',
                                          borderRadius: 6,
                                          background: 'rgba(10, 14, 26, 0.7)',
                                          border: '1px solid rgba(255,255,255,0.1)',
                                          color: '#fff',
                                          fontSize: 12,
                                          width: 250
                                        }}
                                      />
                                    )}
                                  </div>

                                  {likersList.length === 0 ? (
                                    <div style={{ fontSize: 13, color: '#64748b', fontStyle: 'italic', padding: '16px 0' }}>
                                      No individual likers list captured for this post. Total recorded likes: {likeCount.toLocaleString()}.
                                    </div>
                                  ) : (
                                    <div style={{
                                      display: 'grid',
                                      gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
                                      gap: 10,
                                      maxHeight: 450,
                                      overflowY: 'auto'
                                    }}>
                                      {likersList
                                        .filter(l => {
                                          if (!likerSearch.trim()) return true;
                                          const q = likerSearch.toLowerCase();
                                          return (l.username || '').toLowerCase().includes(q) || (l.full_name || '').toLowerCase().includes(q);
                                        })
                                        .map((liker, lIdx) => (
                                          <div
                                            key={lIdx}
                                            style={{
                                              display: 'flex',
                                              alignItems: 'center',
                                              gap: 10,
                                              padding: '8px 12px',
                                              background: 'rgba(10, 14, 26, 0.6)',
                                              border: '1px solid rgba(255,255,255,0.06)',
                                              borderRadius: 8
                                            }}
                                          >
                                            {liker.profile_pic_url ? (
                                              <img
                                                src={liker.profile_pic_url}
                                                alt=""
                                                style={{ width: 34, height: 34, borderRadius: '50%', objectFit: 'cover', border: '1px solid #38bdf8' }}
                                                onError={e => { e.target.style.display = 'none'; }}
                                              />
                                            ) : (
                                              <div style={{
                                                width: 34,
                                                height: 34,
                                                borderRadius: '50%',
                                                background: 'rgba(56, 189, 248, 0.2)',
                                                display: 'flex',
                                                alignItems: 'center',
                                                justifyContent: 'center',
                                                fontSize: 14,
                                                color: '#38bdf8',
                                                fontWeight: 700
                                              }}>
                                                {(liker.username || 'U')[0].toUpperCase()}
                                              </div>
                                            )}

                                            <div style={{ flex: 1, minWidth: 0 }}>
                                              <div style={{ fontSize: 13, fontWeight: 700, color: '#f1f5f9', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                                                {liker.full_name || liker.username}
                                              </div>
                                              <div style={{ fontSize: 11, color: '#38bdf8', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                                                @{liker.username}
                                              </div>
                                              {liker.user_id && (
                                                <div style={{ fontSize: 10, color: '#64748b' }}>
                                                  ID: {liker.user_id}
                                                </div>
                                              )}
                                            </div>

                                            {liker.username && (
                                              <a
                                                href={`https://instagram.com/${liker.username}`}
                                                target="_blank"
                                                rel="noreferrer"
                                                style={{ color: '#64748b', padding: 4 }}
                                                title={`View @${liker.username} on Instagram`}
                                              >
                                                <FiExternalLink size={13} />
                                              </a>
                                            )}
                                          </div>
                                        ))}
                                    </div>
                                  )}
                                </div>
                              )}

                              {/* TAB 3: MEDIA & VIDEOS */}
                              {currentTab === 'media' && (
                                <div>
                                  <div style={{ fontSize: 13, fontWeight: 700, color: '#f1f5f9', marginBottom: 12 }}>
                                    Downloaded Media Assets & Videos ({mediaFiles.length} files archived)
                                  </div>

                                  {mediaFiles.length === 0 ? (
                                    <div style={{ fontSize: 13, color: '#64748b', fontStyle: 'italic', padding: '16px 0' }}>
                                      No downloaded media files found for this post.
                                    </div>
                                  ) : (
                                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
                                      {mediaFiles.map((m, mIdx) => {
                                        const mUrl = typeof m === 'string' ? m : (m.local_path ? `/api/fleet/media/${selectedPlatform}/${selectedTarget}/${post.post_id}/${m.local_path}` : m.media_url);
                                        const resolvedUrl = mUrl.startsWith('/api/media/') ? mUrl.replace('/api/media/', '/api/fleet/media/') : mUrl;
                                        const isVideo = (typeof m === 'object' && m.media_type === 'video') || resolvedUrl.endsWith('.mp4') || resolvedUrl.endsWith('.webm') || resolvedUrl.endsWith('.mov');

                                        return (
                                          <div
                                            key={mIdx}
                                            style={{
                                              background: 'rgba(10, 14, 26, 0.8)',
                                              border: '1px solid rgba(255,255,255,0.08)',
                                              borderRadius: 10,
                                              padding: 12,
                                              display: 'flex',
                                              flexDirection: 'column',
                                              gap: 10
                                            }}
                                          >
                                            {isVideo ? (
                                              <video
                                                controls
                                                src={resolvedUrl}
                                                style={{
                                                  width: '100%',
                                                  maxHeight: 380,
                                                  borderRadius: 8,
                                                  background: '#000'
                                                }}
                                              />
                                            ) : (
                                              <img
                                                src={resolvedUrl}
                                                alt=""
                                                style={{
                                                  width: '100%',
                                                  maxHeight: 380,
                                                  borderRadius: 8,
                                                  objectFit: 'contain',
                                                  background: '#000'
                                                }}
                                              />
                                            )}

                                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12, color: '#94a3b8' }}>
                                              <span>{isVideo ? '🎬 MP4 Video File' : '📷 Image Asset'}</span>
                                              <a
                                                href={resolvedUrl}
                                                target="_blank"
                                                rel="noreferrer"
                                                download
                                                style={{
                                                  display: 'inline-flex',
                                                  alignItems: 'center',
                                                  gap: 4,
                                                  color: '#38bdf8',
                                                  textDecoration: 'none',
                                                  fontSize: 12,
                                                  fontWeight: 600
                                                }}
                                              >
                                                <FiDownload size={13} /> Download File
                                              </a>
                                            </div>
                                          </div>
                                        );
                                      })}
                                    </div>
                                  )}
                                </div>
                              )}

                              {/* TAB 4: RAW JSON FORENSICS */}
                              {currentTab === 'raw' && (
                                <div>
                                  <div style={{ fontSize: 13, fontWeight: 700, color: '#f1f5f9', marginBottom: 12 }}>
                                    Full Scraped Forensic JSON Object
                                  </div>
                                  <pre style={{
                                    background: 'rgba(10, 14, 26, 0.9)',
                                    border: '1px solid rgba(255,255,255,0.08)',
                                    borderRadius: 8,
                                    padding: 16,
                                    fontSize: 11,
                                    color: '#38bdf8',
                                    maxHeight: 400,
                                    overflowY: 'auto',
                                    whiteSpace: 'pre-wrap',
                                    wordBreak: 'break-all'
                                  }}>
                                    {JSON.stringify(details, null, 2)}
                                  </pre>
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
            </>
          )}
        </div>
      </div>
    </div>
  );
}
