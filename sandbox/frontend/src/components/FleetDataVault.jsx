import React, { useState, useEffect } from 'react';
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
  FiRefreshCw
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
  const [postDetails, setPostDetails] = useState({});

  // FTS5 Search
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState(null);
  const [searching, setSearching] = useState(false);
  const [selectedChip, setSelectedChip] = useState(null);

  const loadPlatforms = async () => {
    try {
      const res = await api.fleetGetPlatforms();
      const plats = res.platforms || [];
      setPlatforms(plats);
      if (plats.length > 0 && !selectedPlatform) {
        setSelectedPlatform(plats[0]);
      }
    } catch {}
  };

  const loadTargets = async (plat) => {
    if (!plat) return;
    try {
      const res = await api.fleetGetTargets(plat);
      const tgts = res.targets || [];
      setTargets(tgts);
      if (tgts.length > 0) {
        setSelectedTarget(tgts[0]);
      } else {
        setSelectedTarget(null);
        setProfile(null);
        setPosts([]);
      }
    } catch {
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
    setLoadingPosts(true);
    setProfile(null);
    setPosts([]);
    setExpandedPostId(null);
    try {
      const profRes = await api.fleetGetProfile(plat, tgt).catch(() => null);
      if (profRes && profRes.profile) setProfile(profRes.profile);

      const postsRes = await api.fleetGetPosts(plat, tgt).catch(() => ({ posts: [] }));
      setPosts(postsRes.posts || []);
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

    if (!postDetails[postId]) {
      try {
        const res = await api.fleetGetPostDetails(selectedPlatform, selectedTarget, postId);
        if (res.post) {
          setPostDetails(prev => ({ ...prev, [postId]: res.post }));
        }
      } catch {}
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
      setSearchResults(res.results || []);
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
        setSearchResults(res.results || []);
      }).catch(() => {});
    }
  };

  const handleExportPDF = () => {
    if (!selectedPlatform || !selectedTarget) return;
    const url = `/api/fleet/export/pdf?platform=${selectedPlatform}&target=${selectedTarget}&download=true`;
    window.open(url, '_blank');
  };

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiArchive color="#38bdf8" /> Osam Data Vault & Evidence Browser
          </h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Full-text search, extracted IOC entities, verified comment threads, and publication dossiers.
          </p>
        </div>

        {selectedTarget && (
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
        )}
      </div>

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
      <div style={{ display: 'grid', gridTemplateColumns: '280px 1fr', gap: 20 }}>
        {/* Left Sidebar: Platforms & Targets Tree */}
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 12,
          padding: 16,
          height: 'fit-content',
          maxHeight: 750,
          overflowY: 'auto'
        }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase', marginBottom: 12 }}>
            Harvested Targets
          </div>

          {platforms.length === 0 ? (
            <div style={{ color: '#64748b', fontSize: 13, textAlign: 'center', padding: '20px 0' }}>
              No targets scraped yet.
            </div>
          ) : (
            platforms.map(plat => {
              const isPlatSel = selectedPlatform === plat;
              return (
                <div key={plat} style={{ marginBottom: 10 }}>
                  <div
                    onClick={() => setSelectedPlatform(plat)}
                    style={{
                      padding: '8px 10px',
                      borderRadius: 6,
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
                    <div style={{ paddingLeft: 12, marginTop: 4 }}>
                      {targets.length === 0 ? (
                        <div style={{ fontSize: 12, color: '#64748b', padding: '6px 0' }}>
                          No profiles in {plat}
                        </div>
                      ) : (
                        targets.map(tgt => {
                          const isTgtSel = selectedTarget === tgt;
                          return (
                            <div
                              key={tgt}
                              onClick={() => setSelectedTarget(tgt)}
                              style={{
                                padding: '6px 10px',
                                borderRadius: 6,
                                margin: '2px 0',
                                background: isTgtSel ? '#1f6cc6' : 'transparent',
                                color: isTgtSel ? '#fff' : '#94a3b8',
                                fontSize: 12,
                                fontWeight: isTgtSel ? 600 : 400,
                                cursor: 'pointer',
                                wordBreak: 'break-all'
                              }}
                            >
                              {tgt}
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
              {profile && (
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
                  {profile.profile_pic_url ? (
                    <img
                      src={`/api/fleet/media/${selectedPlatform}/${selectedTarget}/profile_pic.jpg`}
                      onError={(e) => { e.target.style.display = 'none'; }}
                      alt=""
                      style={{ width: 72, height: 72, borderRadius: '50%', objectFit: 'cover', border: '2px solid #38bdf8' }}
                    />
                  ) : (
                    <div style={{
                      width: 72,
                      height: 72,
                      borderRadius: '50%',
                      background: 'rgba(56, 189, 248, 0.2)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: 24,
                      fontWeight: 700,
                      color: '#38bdf8'
                    }}>
                      {(selectedTarget || 'T')[0].toUpperCase()}
                    </div>
                  )}

                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800 }}>
                        {profile.full_name || profile.username || selectedTarget}
                      </h2>
                      <span style={{ fontSize: 12, color: '#38bdf8' }}>@{selectedTarget}</span>
                    </div>

                    {profile.biography && (
                      <p style={{ margin: '6px 0', fontSize: 13, color: '#cbd5e1', lineHeight: 1.4 }}>
                        {profile.biography}
                      </p>
                    )}

                    <div style={{ display: 'flex', gap: 16, marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
                      {profile.followers_count !== undefined && (
                        <span>Followers: <strong style={{ color: '#f8fafc' }}>{profile.followers_count.toLocaleString()}</strong></span>
                      )}
                      {profile.following_count !== undefined && (
                        <span>Following: <strong style={{ color: '#f8fafc' }}>{profile.following_count.toLocaleString()}</strong></span>
                      )}
                      {profile.posts_count !== undefined && (
                        <span>Posts: <strong style={{ color: '#f8fafc' }}>{profile.posts_count.toLocaleString()}</strong></span>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* Posts Gallery */}
              <div>
                <h3 style={{ fontSize: 16, fontWeight: 700, margin: '0 0 14px', display: 'flex', alignItems: 'center', gap: 8 }}>
                  Captured Posts & Submissions ({posts.length})
                </h3>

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
                      const details = postDetails[post.post_id];
                      return (
                        <div
                          key={post.post_id}
                          style={{
                            background: 'rgba(15, 20, 34, 0.78)',
                            border: '1px solid rgba(255, 255, 255, 0.08)',
                            borderRadius: 12,
                            padding: 16,
                            transition: 'border 0.2s'
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 8 }}>
                            <div style={{ fontSize: 11, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: 6 }}>
                              <FiClock size={12} />
                              <span>{post.timestamp || post.created_at || 'Recent'}</span>
                            </div>

                            {post.url && (
                              <a
                                href={post.url}
                                target="_blank"
                                rel="noreferrer"
                                style={{ color: '#38bdf8', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4, textDecoration: 'none' }}
                              >
                                View Source <FiExternalLink size={12} />
                              </a>
                            )}
                          </div>

                          <div style={{ fontSize: 14, color: '#f1f5f9', lineHeight: 1.5, marginBottom: 12, whiteSpace: 'pre-wrap' }}>
                            {post.caption || post.content_text || post.text || 'No text content'}
                          </div>

                          {/* Engagement metrics */}
                          <div style={{ display: 'flex', alignItems: 'center', gap: 16, fontSize: 12, color: '#94a3b8' }}>
                            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                              <FiHeart size={13} color="#f43f5e" /> {post.likes_count || 0}
                            </span>
                            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                              <FiMessageSquare size={13} color="#38bdf8" /> {post.comments_count || 0}
                            </span>
                            {post.shares_count !== undefined && (
                              <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                                <FiRepeat size={13} color="#10b981" /> {post.shares_count}
                              </span>
                            )}

                            <button
                              onClick={() => handleToggleExpandPost(post.post_id)}
                              style={{
                                marginLeft: 'auto',
                                background: 'none',
                                border: 'none',
                                color: '#38bdf8',
                                fontSize: 12,
                                fontWeight: 600,
                                cursor: 'pointer',
                                display: 'flex',
                                alignItems: 'center',
                                gap: 4
                              }}
                            >
                              <span>{isExp ? 'Hide Comments' : 'Inspect Discussion'}</span>
                              {isExp ? <FiChevronDown size={14} /> : <FiChevronRight size={14} />}
                            </button>
                          </div>

                          {/* Expanded Comments Drawer */}
                          {isExp && (
                            <div style={{
                              marginTop: 14,
                              paddingTop: 14,
                              borderTop: '1px solid rgba(255,255,255,0.08)'
                            }}>
                              <h4 style={{ fontSize: 12, color: '#94a3b8', textTransform: 'uppercase', margin: '0 0 10px' }}>
                                Verified Thread Comments
                              </h4>
                              {details?.comments?.length > 0 ? (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                                  {details.comments.map((c, idx) => (
                                    <div key={idx} style={{
                                      padding: '8px 12px',
                                      borderRadius: 6,
                                      background: 'rgba(10, 14, 26, 0.6)',
                                      border: '1px solid rgba(255,255,255,0.04)',
                                      fontSize: 12
                                    }}>
                                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 2 }}>
                                        <strong style={{ color: '#38bdf8' }}>@{c.author || c.username || 'user'}</strong>
                                        <span style={{ color: '#64748b', fontSize: 10 }}>{c.timestamp || ''}</span>
                                      </div>
                                      <div style={{ color: '#cbd5e1' }}>{c.text || c.content}</div>
                                    </div>
                                  ))}
                                </div>
                              ) : (
                                <div style={{ fontSize: 12, color: '#64748b', fontStyle: 'italic' }}>
                                  No comments archived for this post.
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
