import React, { useState, useEffect, useRef } from 'react';
import { api } from '../api';
import {
  FiRadio,
  FiPlay,
  FiSquare,
  FiTerminal,
  FiRefreshCw,
  FiSliders,
  FiLayers,
  FiAlertTriangle,
  FiCheckCircle,
  FiClock,
  FiCopy,
  FiTrash2,
  FiShield,
  FiKey,
  FiGlobe,
  FiExternalLink
} from 'react-icons/fi';

const PLATFORMS = [
  { id: 'instagram', label: 'Instagram', icon: '📸', color: '#ec4899', desc: 'Profiles, Reels, Stories, Comments' },
  { id: 'x', label: 'X (Twitter)', icon: '𝕏', color: '#e2e8f0', desc: 'Handles, Topics, Timelines, Replies' },
  { id: 'reddit', label: 'Reddit', icon: '🔴', color: '#f97316', desc: 'Subreddits, Users, Submissions' },
  { id: 'telegram', label: 'Telegram', icon: '✈️', color: '#38bdf8', desc: 'Public Channels, Intel Wires' },
  { id: 'facebook', label: 'Facebook', icon: '📘', color: '#3b82f6', desc: 'Public Pages, Group Posts' },
];

export default function FleetStudio() {
  const [fleetStatus, setFleetStatus] = useState({ online: false, checking: true, error: null });
  const [platform, setPlatform] = useState('telegram');
  const [target, setTarget] = useState('');
  const [isHashtag, setIsHashtag] = useState(false);
  const [maxPosts, setMaxPosts] = useState(15);
  const [maxComments, setMaxComments] = useState(10);
  const [allPosts, setAllPosts] = useState(false);
  const [allComments, setAllComments] = useState(false);
  const [downloadMedia, setDownloadMedia] = useState(true);
  const [scrapeStories, setScrapeStories] = useState(false);
  const [scrapeHighlights, setScrapeHighlights] = useState(false);
  const [concurrency, setConcurrency] = useState(3);
  const [pacing, setPacing] = useState('balanced');
  const [cookieSelection, setCookieSelection] = useState('auto');
  const [availableCookies, setAvailableCookies] = useState([]);

  // Missions & Logs
  const [jobs, setJobs] = useState([]);
  const [activeJobId, setActiveJobId] = useState(null);
  const [logs, setLogs] = useState([]);
  const [logFilter, setLogFilter] = useState('ALL');
  const [autoScroll, setAutoScroll] = useState(true);
  const [launching, setLaunching] = useState(false);
  const [leases, setLeases] = useState([]);

  const terminalEndRef = useRef(null);

  // Health check
  const checkHealth = async () => {
    try {
      setFleetStatus(prev => ({ ...prev, checking: true }));
      const res = await api.fleetHealth();
      if (res.status === 'online') {
        setFleetStatus({ online: true, checking: false, error: null });
      } else {
        setFleetStatus({ online: false, checking: false, error: res.error || 'Server returned offline status' });
      }
    } catch (err) {
      setFleetStatus({ online: false, checking: false, error: err.message });
    }
  };

  const loadJobs = async () => {
    try {
      const res = await api.fleetGetJobs();
      const jobList = res.jobs || [];
      setJobs(jobList);
      if (!activeJobId && jobList.length > 0) {
        // Default to first running or most recent
        const running = jobList.find(j => j.status === 'running');
        setActiveJobId(running ? running.job_id : jobList[0].job_id);
      }
    } catch {
      // Ignored if offline
    }
  };

  const loadCookies = async () => {
    try {
      const res = await api.fleetGetCookies();
      let flat = [];
      if (Array.isArray(res?.cookies)) {
        flat = res.cookies;
      } else if (res && typeof res === 'object') {
        Object.entries(res).forEach(([plat, fileList]) => {
          if (plat !== 'cookies' && Array.isArray(fileList)) {
            fileList.forEach(f => flat.push({ platform: plat, filename: f.name || f.filename, ...f }));
          }
        });
      }
      setAvailableCookies(flat);
    } catch {}
  };

  const loadLeases = async () => {
    try {
      const res = await api.fleetGetCookieLeases();
      let flat = [];
      if (Array.isArray(res?.leases)) {
        flat = res.leases;
      } else if (res && typeof res === 'object') {
        Object.entries(res).forEach(([plat, leaseList]) => {
          if (plat !== 'leases' && Array.isArray(leaseList)) {
            leaseList.forEach(l => flat.push({ platform: plat, filename: l.path || l.name, ...l }));
          }
        });
      }
      setLeases(flat);
    } catch {}
  };

  useEffect(() => {
    checkHealth();
    loadJobs();
    loadCookies();
    loadLeases();

    const interval = setInterval(() => {
      loadJobs();
      loadLeases();
    }, 4000);
    return () => clearInterval(interval);
  }, []);

  // WebSocket for active job log stream
  useEffect(() => {
    if (!activeJobId || !fleetStatus.online) return;

    // Connect to sandbox proxy websocket which relays to Osam
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProto}//${window.location.host}/ws/fleet/${activeJobId}`;
    let ws = null;

    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          setLogs(prev => [...prev, data].slice(-2000));
          if (data.type === 'complete' && data.status === 'completed') {
            const cleanTgt = (target || '').trim().replace(/^[@#]+/, '');
            if (cleanTgt) {
              api.fleetSyncToVault(platform, cleanTgt).then(res => {
                setLogs(prev => [...prev, {
                  level: 'INFO',
                  message: `[PostgreSQL Vault] Auto-ingested ${res.imported_posts || 0} posts & ${res.imported_comments || 0} comments into Database Vault.`,
                  time: new Date().toLocaleTimeString()
                }].slice(-2000));
              }).catch(() => {});
            }
          }
        } catch {
          setLogs(prev => [...prev, { level: 'INFO', message: event.data, time: new Date().toLocaleTimeString() }].slice(-2000));
        }
      };
      ws.onerror = () => {
        // Fallback: fetch historical logs via REST
        api.fleetGetJobLogs(activeJobId).then(res => {
          if (res.logs) setLogs(res.logs);
        }).catch(() => {});
      };
    } catch {
      // Fallback
      api.fleetGetJobLogs(activeJobId).then(res => {
        if (res.logs) setLogs(res.logs);
      }).catch(() => {});
    }

    return () => {
      if (ws) ws.close();
    };
  }, [activeJobId, fleetStatus.online]);

  useEffect(() => {
    if (autoScroll && terminalEndRef.current) {
      terminalEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs, autoScroll]);

  const handleLaunch = async (e) => {
    e.preventDefault();
    if (!target.trim()) return;

    setLaunching(true);
    try {
      const payload = {
        platform,
        target: target.trim(),
        is_hashtag: isHashtag,
        max_posts: allPosts ? 999999 : Number(maxPosts),
        max_comments: allComments ? 999999 : Number(maxComments),
        all_posts: allPosts,
        all_comments: allComments,
        download_media: downloadMedia,
        scrape_stories: scrapeStories,
        scrape_highlights: scrapeHighlights,
        concurrency: Number(concurrency),
        pacing,
        cookies: cookieSelection,
      };

      const res = await api.fleetStartScrape(payload);
      if (res.job_id) {
        setActiveJobId(res.job_id);
        setLogs([{ level: 'INFO', message: `🚀 Mission started for target: ${target}`, time: new Date().toLocaleTimeString() }]);
        await loadJobs();
      }
    } catch (err) {
      alert(`Launch error: ${err.message}`);
    } finally {
      setLaunching(false);
    }
  };

  const handleStopJob = async (jobId) => {
    try {
      await api.fleetStopJob(jobId);
      await loadJobs();
    } catch (err) {
      alert(`Stop failed: ${err.message}`);
    }
  };

  const handleStopAll = async () => {
    if (!window.confirm('Gracefully terminate all running missions in ScrapeFleet?')) return;
    try {
      await api.fleetStopAll();
      await loadJobs();
    } catch (err) {
      alert(`Stop all failed: ${err.message}`);
    }
  };

  const filteredLogs = logs.filter(l => {
    if (logFilter === 'ALL') return true;
    return (l.level || 'INFO').toUpperCase() === logFilter;
  });

  const activeJob = jobs.find(j => j.job_id === activeJobId);

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Header Banner */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 24 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <h1 style={{ fontSize: 26, fontWeight: 800, margin: 0, letterSpacing: '-0.02em', display: 'flex', alignItems: 'center', gap: 10 }}>
              <FiRadio color="#38bdf8" /> Osam ScrapeFleet Studio
            </h1>
            <span style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '4px 10px',
              borderRadius: 20,
              fontSize: 12,
              fontWeight: 600,
              background: fleetStatus.online ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.15)',
              color: fleetStatus.online ? '#10b981' : '#ef4444',
              border: `1px solid ${fleetStatus.online ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'}`
            }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: fleetStatus.online ? '#10b981' : '#ef4444' }}></span>
              {fleetStatus.online ? 'FLEET BACKEND ONLINE (:8080)' : 'FLEET OFFLINE'}
            </span>
          </div>
          <p style={{ margin: '6px 0 0', color: '#94a3b8', fontSize: 14 }}>
            Multi-platform autonomous OSINT harvesting, session rotation, and browser automation command deck.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10 }}>
          <button
            onClick={checkHealth}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '8px 14px',
              borderRadius: 8,
              border: '1px solid rgba(255,255,255,0.1)',
              background: 'rgba(15, 23, 42, 0.6)',
              color: '#cbd5e1',
              cursor: 'pointer',
              fontSize: 13
            }}
          >
            <FiRefreshCw size={14} className={fleetStatus.checking ? 'spin' : ''} />
            <span>Health Check</span>
          </button>
          {jobs.some(j => j.status === 'running') && (
            <button
              onClick={handleStopAll}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                padding: '8px 14px',
                borderRadius: 8,
                border: '1px solid rgba(239, 68, 68, 0.4)',
                background: 'rgba(239, 68, 68, 0.15)',
                color: '#ef4444',
                cursor: 'pointer',
                fontWeight: 600,
                fontSize: 13
              }}
            >
              <FiSquare size={14} /> Stop All Missions
            </button>
          )}
        </div>
      </div>

      {/* Offline Warning Banner if Osam server is down */}
      {!fleetStatus.online && !fleetStatus.checking && (
        <div style={{
          background: 'rgba(239, 68, 68, 0.12)',
          border: '1px solid rgba(239, 68, 68, 0.35)',
          borderRadius: 12,
          padding: '16px 20px',
          marginBottom: 24,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <FiAlertTriangle size={24} color="#ef4444" />
            <div>
              <div style={{ fontWeight: 700, fontSize: 14, color: '#fca5a5' }}>
                Osam ScrapeFleet Backend (:8080) is currently offline
              </div>
              <div style={{ fontSize: 13, color: '#f87171', marginTop: 2 }}>
                To launch missions or stream logs, start Osam GUI server:
                <code style={{ background: 'rgba(0,0,0,0.3)', padding: '2px 6px', borderRadius: 4, marginLeft: 8 }}>
                  python -m gui
                </code> in <code>E:\social_sherlock\scrapper\Osam</code>
              </div>
            </div>
          </div>
          <button
            onClick={checkHealth}
            style={{
              padding: '6px 14px',
              borderRadius: 6,
              background: '#ef4444',
              color: '#fff',
              border: 'none',
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* Main Grid: Mission Launcher (Left) + Terminal & Missions (Right) */}
      <div style={{ display: 'grid', gridTemplateColumns: '440px 1fr', gap: 24 }}>
        {/* Left Column: Mission Launcher Card */}
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 14,
          padding: 24,
          boxShadow: '0 8px 32px rgba(0,0,0,0.37)'
        }}>
          <h2 style={{ fontSize: 17, fontWeight: 700, margin: '0 0 16px', display: 'flex', alignItems: 'center', gap: 8 }}>
            <FiSliders color="#38bdf8" /> Launch Scrape Mission
          </h2>

          <form onSubmit={handleLaunch}>
            {/* Platform Selection */}
            <div style={{ marginBottom: 18 }}>
              <label style={{ fontSize: 12, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase', display: 'block', marginBottom: 8 }}>
                Target Platform
              </label>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
                {PLATFORMS.map(p => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setPlatform(p.id)}
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      gap: 4,
                      padding: '10px 6px',
                      borderRadius: 10,
                      border: platform === p.id ? `2px solid ${p.color}` : '1px solid rgba(255,255,255,0.08)',
                      background: platform === p.id ? 'rgba(56, 189, 248, 0.12)' : 'rgba(255,255,255,0.03)',
                      color: platform === p.id ? '#f8fafc' : '#94a3b8',
                      cursor: 'pointer',
                      transition: 'all 0.2s',
                    }}
                  >
                    <span style={{ fontSize: 20 }}>{p.icon}</span>
                    <span style={{ fontSize: 12, fontWeight: 600 }}>{p.label}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* Target Input */}
            <div style={{ marginBottom: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                <label style={{ fontSize: 12, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>
                  Target Identifier(s)
                </label>
                <label style={{ fontSize: 12, color: '#38bdf8', display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={isHashtag}
                    onChange={e => setIsHashtag(e.target.checked)}
                  />
                  <span>Hashtag / Topic</span>
                </label>
              </div>
              <textarea
                value={target}
                onChange={e => setTarget(e.target.value)}
                placeholder={isHashtag ? "#cybersecurity, #osint" : "Handle, channel, or subreddit (e.g. spectatorindex, r/technology)"}
                rows={3}
                style={{
                  width: '100%',
                  boxSizing: 'border-box',
                  background: 'rgba(10, 14, 26, 0.8)',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: 8,
                  padding: 10,
                  color: '#fff',
                  fontSize: 13,
                  fontFamily: 'inherit',
                  resize: 'vertical'
                }}
              />
            </div>

            {/* Limits & Switches */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
              <div>
                <label style={{ fontSize: 11, color: '#94a3b8', display: 'block', marginBottom: 4 }}>
                  Max Posts
                </label>
                <input
                  type="number"
                  disabled={allPosts}
                  value={maxPosts}
                  onChange={e => setMaxPosts(e.target.value)}
                  min={1}
                  max={10000}
                  style={{
                    width: '100%',
                    boxSizing: 'border-box',
                    background: 'rgba(10, 14, 26, 0.8)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: 6,
                    padding: '8px 10px',
                    color: '#fff',
                    fontSize: 13
                  }}
                />
              </div>

              <div>
                <label style={{ fontSize: 11, color: '#94a3b8', display: 'block', marginBottom: 4 }}>
                  Max Comments/Post
                </label>
                <input
                  type="number"
                  disabled={allComments}
                  value={maxComments}
                  onChange={e => setMaxComments(e.target.value)}
                  min={0}
                  max={5000}
                  style={{
                    width: '100%',
                    boxSizing: 'border-box',
                    background: 'rgba(10, 14, 26, 0.8)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: 6,
                    padding: '8px 10px',
                    color: '#fff',
                    fontSize: 13
                  }}
                />
              </div>
            </div>

            {/* Concurrency & Pacing */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
              <div>
                <label style={{ fontSize: 11, color: '#94a3b8', display: 'block', marginBottom: 4 }}>
                  Workers Concurrency: <strong>{concurrency}</strong>
                </label>
                <input
                  type="range"
                  min={1}
                  max={8}
                  value={concurrency}
                  onChange={e => setConcurrency(e.target.value)}
                  style={{ width: '100%' }}
                />
              </div>

              <div>
                <label style={{ fontSize: 11, color: '#94a3b8', display: 'block', marginBottom: 4 }}>
                  Anti-Detection Pacing
                </label>
                <select
                  value={pacing}
                  onChange={e => setPacing(e.target.value)}
                  style={{
                    width: '100%',
                    background: 'rgba(10, 14, 26, 0.8)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: 6,
                    padding: '8px 10px',
                    color: '#fff',
                    fontSize: 13
                  }}
                >
                  <option value="stealth">Stealth (3-7s delay)</option>
                  <option value="balanced">Balanced (1.5-3s)</option>
                  <option value="turbo">Turbo (0.5s rapid)</option>
                </select>
              </div>
            </div>

            {/* Checkboxes Group */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 20 }}>
              <label style={{ fontSize: 12, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
                <input type="checkbox" checked={downloadMedia} onChange={e => setDownloadMedia(e.target.checked)} />
                <span>Download Media (Photos & Videos)</span>
              </label>

              {(platform === 'instagram') && (
                <>
                  <label style={{ fontSize: 12, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
                    <input type="checkbox" checked={scrapeStories} onChange={e => setScrapeStories(e.target.checked)} />
                    <span>Scrape 24h Active Stories</span>
                  </label>
                  <label style={{ fontSize: 12, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
                    <input type="checkbox" checked={scrapeHighlights} onChange={e => setScrapeHighlights(e.target.checked)} />
                    <span>Scrape Profile Highlights</span>
                  </label>
                </>
              )}
            </div>

            {/* Launch Button */}
            <button
              type="submit"
              disabled={launching || !fleetStatus.online}
              style={{
                width: '100%',
                padding: '12px 20px',
                borderRadius: 10,
                border: 'none',
                background: fleetStatus.online ? 'linear-gradient(135deg, #1f6cc6, #38bdf8)' : '#334155',
                color: '#fff',
                fontSize: 14,
                fontWeight: 700,
                cursor: fleetStatus.online ? 'pointer' : 'not-allowed',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 8,
                boxShadow: fleetStatus.online ? '0 4px 14px rgba(31, 108, 198, 0.4)' : 'none',
                transition: 'all 0.2s'
              }}
            >
              <FiPlay size={16} />
              <span>{launching ? 'Launching Mission...' : 'Deploy Scrape Mission'}</span>
            </button>
          </form>
        </div>

        {/* Right Column: Fleet Deck, Active Terminal & Leases */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Active Missions Deck */}
          <div style={{
            background: 'rgba(15, 20, 34, 0.78)',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            borderRadius: 14,
            padding: 18,
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <div style={{ fontSize: 14, fontWeight: 700, color: '#e2e8f0', display: 'flex', alignItems: 'center', gap: 8 }}>
                <FiLayers color="#38bdf8" /> Active Missions Fleet Deck ({jobs.length})
              </div>
              <button
                onClick={loadJobs}
                style={{ background: 'none', border: 'none', color: '#38bdf8', cursor: 'pointer', fontSize: 12 }}
              >
                Refresh Deck
              </button>
            </div>

            {jobs.length === 0 ? (
              <div style={{ color: '#64748b', fontSize: 13, padding: '16px 0', textAlign: 'center' }}>
                No active missions currently in queue or execution.
              </div>
            ) : (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 10 }}>
                {jobs.slice(0, 6).map(j => {
                  const isSel = j.job_id === activeJobId;
                  const isRunning = j.status === 'running';
                  return (
                    <div
                      key={j.job_id}
                      onClick={() => setActiveJobId(j.job_id)}
                      style={{
                        padding: 12,
                        borderRadius: 10,
                        border: isSel ? '1px solid #38bdf8' : '1px solid rgba(255,255,255,0.06)',
                        background: isSel ? 'rgba(56, 189, 248, 0.1)' : 'rgba(255,255,255,0.02)',
                        cursor: 'pointer',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center'
                      }}
                    >
                      <div>
                        <div style={{ fontWeight: 700, fontSize: 13, color: '#f1f5f9' }}>
                          {j.target || j.targets?.join(', ') || j.job_id}
                        </div>
                        <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2, display: 'flex', gap: 8 }}>
                          <span>Platform: <strong>{j.platform}</strong></span>
                          <span>Posts: <strong>{j.posts_count || 0}</strong></span>
                        </div>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span style={{
                          padding: '3px 8px',
                          borderRadius: 12,
                          fontSize: 10,
                          fontWeight: 700,
                          textTransform: 'uppercase',
                          background: isRunning ? 'rgba(16, 185, 129, 0.2)' : 'rgba(100, 116, 139, 0.2)',
                          color: isRunning ? '#10b981' : '#94a3b8'
                        }}>
                          {j.status}
                        </span>

                        {isRunning && (
                          <button
                            onClick={(e) => { e.stopPropagation(); handleStopJob(j.job_id); }}
                            title="Cancel Job"
                            style={{
                              background: 'rgba(239,68,68,0.2)',
                              border: 'none',
                              color: '#ef4444',
                              borderRadius: 4,
                              padding: '4px 6px',
                              cursor: 'pointer'
                            }}
                          >
                            <FiSquare size={12} />
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Real-Time Terminal Deck */}
          <div style={{
            background: 'rgba(10, 14, 26, 0.95)',
            border: '1px solid rgba(255, 255, 255, 0.1)',
            borderRadius: 14,
            overflow: 'hidden',
            display: 'flex',
            flexDirection: 'column',
            height: 480
          }}>
            {/* Terminal Topbar */}
            <div style={{
              background: 'rgba(15, 23, 42, 0.8)',
              padding: '10px 16px',
              borderBottom: '1px solid rgba(255,255,255,0.08)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <FiTerminal color="#38bdf8" />
                <span style={{ fontSize: 13, fontWeight: 700 }}>
                  Mission Terminal: {activeJob ? `${activeJob.platform.toUpperCase()} // ${activeJob.target}` : 'Live Scrape Stream'}
                </span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                {/* Level filters */}
                <div style={{ display: 'flex', background: 'rgba(0,0,0,0.4)', borderRadius: 6, padding: 2 }}>
                  {['ALL', 'INFO', 'WARN', 'ERR'].map(lvl => (
                    <button
                      key={lvl}
                      onClick={() => setLogFilter(lvl)}
                      style={{
                        padding: '3px 8px',
                        borderRadius: 4,
                        border: 'none',
                        background: logFilter === lvl ? '#1f6cc6' : 'transparent',
                        color: logFilter === lvl ? '#fff' : '#94a3b8',
                        fontSize: 11,
                        fontWeight: 600,
                        cursor: 'pointer'
                      }}
                    >
                      {lvl}
                    </button>
                  ))}
                </div>

                <label style={{ fontSize: 11, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={autoScroll}
                    onChange={e => setAutoScroll(e.target.checked)}
                  />
                  <span>Auto-scroll</span>
                </label>

                <button
                  onClick={() => setLogs([])}
                  title="Clear Terminal"
                  style={{ background: 'none', border: 'none', color: '#64748b', cursor: 'pointer' }}
                >
                  <FiTrash2 size={13} />
                </button>
              </div>
            </div>

            {/* Terminal Body */}
            <div style={{
              flex: 1,
              padding: 14,
              overflowY: 'auto',
              fontFamily: '"JetBrains Mono", "Fira Code", monospace',
              fontSize: 12,
              lineHeight: 1.6,
              color: '#cbd5e1'
            }}>
              {filteredLogs.length === 0 ? (
                <div style={{ color: '#475569', fontStyle: 'italic' }}>
                  Waiting for active job stream telemetry...
                </div>
              ) : (
                filteredLogs.map((log, idx) => {
                  const isErr = (log.level || '').includes('ERR') || (log.message || '').includes('ERROR');
                  const isWarn = (log.level || '').includes('WARN');
                  return (
                    <div key={idx} style={{ display: 'flex', gap: 10, marginBottom: 2 }}>
                      <span style={{ color: '#64748b', userSelect: 'none' }}>[{log.time || '--:--:--'}]</span>
                      <span style={{
                        color: isErr ? '#ef4444' : isWarn ? '#f59e0b' : '#38bdf8',
                        fontWeight: 700
                      }}>
                        [{log.level || 'INFO'}]
                      </span>
                      <span style={{ color: isErr ? '#fca5a5' : '#f1f5f9', wordBreak: 'break-word' }}>
                        {typeof log.message === 'string' ? log.message : JSON.stringify(log.message || log)}
                      </span>
                    </div>
                  );
                })
              )}
              <div ref={terminalEndRef} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
