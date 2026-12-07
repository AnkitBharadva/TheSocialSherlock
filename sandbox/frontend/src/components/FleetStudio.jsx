import React, { useState, useEffect, useRef, useCallback } from 'react';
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
  FiChevronDown,
  FiChevronUp,
  FiPause,
  FiCheck
} from 'react-icons/fi';
import {
  FaTwitter,
  FaTelegramPlane,
  FaInstagram,
  FaRedditAlien,
  FaFacebook
} from 'react-icons/fa';
import PageHeader from './ui/PageHeader';
import Button from './ui/Button';
import Chip from './ui/Chip';
import DataTable from './ui/DataTable';
import { useMachine } from '../machines/core';
import { fleetJobMachine } from '../machines/fleetJobMachine';

const PLATFORMS = [
  { id: 'telegram', label: 'Telegram', icon: <FaTelegramPlane size={14} />, desc: 'Public channels, intel wires' },
  { id: 'x', label: 'X (Twitter)', icon: <FaTwitter size={14} />, desc: 'Handles, topics, timelines, replies' },
  { id: 'instagram', label: 'Instagram', icon: <FaInstagram size={14} />, desc: 'Profiles, reels, stories, comments' },
  { id: 'reddit', label: 'Reddit', icon: <FaRedditAlien size={14} />, desc: 'Subreddits, users, submissions' },
  { id: 'facebook', label: 'Facebook', icon: <FaFacebook size={14} />, desc: 'Public pages, group posts' },
];

export default function FleetStudio() {
  const machine = useMachine(fleetJobMachine, {
    id: 'fleet-job-launcher',
  });
  const { context, state, send } = machine;

  const terminalEndRef = useRef(null);
  const [copiedLogs, setCopiedLogs] = useState(false);
  const [logCollapsed, setLogCollapsed] = useState(false);
  const [notification, setNotification] = useState(null);

  const showNotification = (type, message) => {
    setNotification({ type, message });
    setTimeout(() => setNotification(null), 5000);
  };

  // Health check
  const checkHealth = useCallback(async () => {
    send('RETRY_HEALTH');
    try {
      const res = await api.fleetHealth();
      if (res.status === 'online') {
        send('HEALTH_OK');
      } else {
        send('HEALTH_OFFLINE', { error: res.error || 'Server returned offline status' });
      }
    } catch (err) {
      send('HEALTH_OFFLINE', { error: err.message });
    }
  }, [send]);

  const loadJobs = useCallback(async () => {
    try {
      const res = await api.fleetGetJobs();
      const jobList = res.jobs || [];
      send('UPDATE_STREAM', { jobs: jobList });
      if (!context.activeJobId && jobList.length > 0) {
        const running = jobList.find(j => j.status === 'running');
        send('SELECT_JOB', { jobId: running ? running.job_id : jobList[0].job_id });
      }
    } catch {
      // Ignored if offline
    }
  }, [context.activeJobId, send]);

  const loadCookies = useCallback(async () => {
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
      send('SET_FORM', { availableCookies: flat });
    } catch {}
  }, [send]);

  const loadLeases = useCallback(async () => {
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
      send('SET_FORM', { leases: flat });
    } catch {}
  }, [send]);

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
  }, [checkHealth, loadJobs, loadCookies, loadLeases]);

  // WebSocket for active job log stream
  useEffect(() => {
    if (!context.activeJobId || !context.fleetStatus.online) return;

    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProto}//${window.location.host}/ws/fleet/${context.activeJobId}`;
    let ws = null;

    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (event) => {
        if (context.isPaused) return;
        try {
          const data = JSON.parse(event.data);
          send('UPDATE_LOGS', { logs: [...context.logs, data].slice(-2000) });
          if (data.type === 'complete' && data.status === 'completed') {
            send('JOB_COMPLETED');
            const cleanTgt = (context.target || '').trim().replace(/^[@#]+/, '');
            if (cleanTgt) {
              api.fleetSyncToVault(context.platform, cleanTgt).then(res => {
                send('UPDATE_LOGS', {
                  logs: [...context.logs, {
                    level: 'INFO',
                    message: `[PostgreSQL Vault] Auto-ingested ${res.imported_posts || 0} posts & ${res.imported_comments || 0} comments into Database Vault.`,
                    time: new Date().toLocaleTimeString()
                  }].slice(-2000)
                });
              }).catch(() => {});
            }
          }
        } catch {
          send('UPDATE_LOGS', {
            logs: [...context.logs, { level: 'INFO', message: event.data, time: new Date().toLocaleTimeString() }].slice(-2000)
          });
        }
      };
      ws.onerror = () => {
        send('SET_STREAM_MODE', { mode: 'polling' });
        api.fleetGetJobLogs(context.activeJobId).then(res => {
          if (res.logs) send('UPDATE_LOGS', { logs: res.logs });
        }).catch(() => {});
      };
    } catch {
      send('SET_STREAM_MODE', { mode: 'polling' });
      api.fleetGetJobLogs(context.activeJobId).then(res => {
        if (res.logs) send('UPDATE_LOGS', { logs: res.logs });
      }).catch(() => {});
    }

    return () => {
      if (ws) ws.close();
    };
  }, [context.activeJobId, context.fleetStatus.online, context.isPaused, context.target, context.platform, context.logs, send]);

  useEffect(() => {
    if (context.autoScroll && terminalEndRef.current && !context.isPaused) {
      terminalEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [context.logs, context.autoScroll, context.isPaused]);

  const handleLaunch = async (e) => {
    e.preventDefault();
    if (!context.target.trim()) return;

    send('START_LAUNCH');
    try {
      const payload = {
        platform: context.platform,
        target: context.target.trim(),
        is_hashtag: context.isHashtag,
        max_posts: context.allPosts ? 999999 : Number(context.maxPosts),
        max_comments: context.allComments ? 999999 : Number(context.maxComments),
        all_posts: context.allPosts,
        all_comments: context.allComments,
        download_media: context.downloadMedia,
        scrape_stories: context.scrapeStories,
        scrape_highlights: context.scrapeHighlights,
        concurrency: Number(context.concurrency),
        pacing: context.pacing,
        cookies: context.cookieSelection,
      };

      const res = await api.fleetStartScrape(payload);
      if (res.job_id) {
        send('LAUNCH_SUCCESS', { job_id: res.job_id });
        send('UPDATE_LOGS', {
          logs: [{ level: 'INFO', message: `Collection started for target: ${context.target}`, time: new Date().toLocaleTimeString() }]
        });
        showNotification('success', `Collection mission launched for ${context.target} (ID: ${res.job_id.slice(0, 8)})`);
        await loadJobs();
      } else {
        send('LAUNCH_ERROR', { error: 'No job ID returned from collection engine' });
      }
    } catch (err) {
      send('LAUNCH_ERROR', { error: err.message });
      showNotification('error', `Launch failed: ${err.message}`);
    }
  };

  const handleStopJob = async (jobId) => {
    try {
      await api.fleetStopJob(jobId);
      send('JOB_STOPPED');
      showNotification('success', `Terminated job ${jobId.slice(0, 8)}`);
      await loadJobs();
    } catch (err) {
      showNotification('error', `Stop failed: ${err.message}`);
    }
  };

  const handleStopAll = async () => {
    try {
      await api.fleetStopAll();
      send('JOB_STOPPED');
      showNotification('success', 'Terminated all active collection missions');
      await loadJobs();
    } catch (err) {
      showNotification('error', `Stop all failed: ${err.message}`);
    }
  };

  const handleCopyLogs = () => {
    const text = context.logs.map(l => `[${l.time || ''}] [${l.level || 'INFO'}] ${typeof l.message === 'string' ? l.message : JSON.stringify(l.message)}`).join('\n');
    navigator.clipboard.writeText(text);
    setCopiedLogs(true);
    setTimeout(() => setCopiedLogs(false), 2000);
  };

  const filteredLogs = context.logs.filter(l => {
    if (context.logFilter === 'ALL') return true;
    return (l.level || 'INFO').toUpperCase() === context.logFilter;
  });

  const activeJob = context.jobs.find(j => j.job_id === context.activeJobId);
  const isLaunching = state === 'launching';

  // Table columns for Active Missions
  const missionColumns = [
    {
      key: 'target',
      label: 'Target',
      sortable: true,
      render: (row) => (
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
            {row.target || row.targets?.join(', ') || row.job_id}
          </span>
          <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            ID: {row.job_id.slice(0, 8)}...
          </span>
        </div>
      )
    },
    {
      key: 'platform',
      label: 'Platform',
      sortable: true,
      render: (row) => {
        const platItem = PLATFORMS.find(p => p.id === row.platform);
        return (
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ color: 'var(--text-muted)' }}>{platItem ? platItem.icon : null}</span>
            <span style={{ textTransform: 'capitalize' }}>{row.platform}</span>
          </div>
        );
      }
    },
    {
      key: 'progress',
      label: 'Harvest Progress',
      render: (row) => {
        const posts = row.posts_count || 0;
        const targetPosts = row.max_posts || 15;
        const pct = targetPosts > 0 ? Math.min(100, Math.round((posts / targetPosts) * 100)) : 0;
        return (
          <div style={{ width: '100%', maxWidth: 160 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, marginBottom: 3 }}>
              <span>{posts} posts</span>
              <span style={{ color: 'var(--text-muted)' }}>{pct}%</span>
            </div>
            <div style={{ height: 4, background: 'var(--bg-surface-2)', borderRadius: 2, overflow: 'hidden' }}>
              <div style={{ width: `${pct}%`, height: '100%', background: 'var(--accent)' }} />
            </div>
          </div>
        );
      }
    },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (row) => {
        const isRunning = row.status === 'running';
        const isCompleted = row.status === 'completed';
        const statusType = isRunning ? 'running' : isCompleted ? 'ok' : 'neutral';
        return <Chip variant="status" status={statusType} label={row.status} />;
      }
    },
    {
      key: 'actions',
      label: '',
      align: 'right',
      render: (row) => {
        const isRunning = row.status === 'running';
        return isRunning ? (
          <Button
            variant="danger"
            size="sm"
            onClick={(e) => { e.stopPropagation(); handleStopJob(row.job_id); }}
            title="Cancel collection mission"
          >
            <FiSquare size={11} style={{ marginRight: 4 }} /> Stop
          </Button>
        ) : null;
      }
    }
  ];

  return (
    <div
      style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}
      {...machine.bindProps({
        'data-active-job': context.activeJobId || 'none',
        'data-fleet-online': context.fleetStatus.online ? 'true' : 'false',
      })}
    >
      {/* Canonical PageHeader */}
      <PageHeader
        title="Collection Studio"
        subtitle="Multi-platform autonomous OSINT harvesting, session rotation, and browser automation"
        badge={
          <Chip
            variant="status"
            status={context.fleetStatus.online ? 'ok' : 'critical'}
            label={context.fleetStatus.online ? 'Backend online (:8080)' : 'Backend offline'}
          />
        }
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <Button
              variant="secondary"
              size="sm"
              onClick={checkHealth}
              disabled={context.fleetStatus.checking}
            >
              <FiRefreshCw size={12} className={context.fleetStatus.checking ? 'spin' : ''} style={{ marginRight: 6 }} />
              Health check
            </Button>
            {context.jobs.some(j => j.status === 'running') && (
              <Button
                variant="danger"
                size="sm"
                onClick={handleStopAll}
              >
                <FiSquare size={12} style={{ marginRight: 6 }} />
                Stop all missions
              </Button>
            )}
          </div>
        }
      />

      {/* Notification Toast / Feedback Banner */}
      {notification && (
        <div style={{
          background: notification.type === 'error' ? 'var(--critical-tint)' : 'rgba(34, 197, 94, 0.1)',
          border: `1px solid ${notification.type === 'error' ? 'var(--critical)' : 'rgba(34, 197, 94, 0.4)'}`,
          borderRadius: 'var(--radius-sm)',
          padding: '10px 14px',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          fontSize: 12,
          color: notification.type === 'error' ? 'var(--critical)' : '#4ade80'
        }}>
          {notification.type === 'error' ? <FiAlertTriangle size={14} /> : <FiCheckCircle size={14} />}
          <span>{notification.message}</span>
        </div>
      )}

      {/* Offline Alert Banner */}
      {!context.fleetStatus.online && !context.fleetStatus.checking && (
        <div style={{
          background: 'rgba(205, 66, 70, 0.08)',
          border: '1px solid rgba(205, 66, 70, 0.3)',
          borderRadius: 'var(--radius-md)',
          padding: '14px 18px',
          marginBottom: 20,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <FiAlertTriangle size={18} style={{ color: 'var(--critical)' }} />
            <div>
              <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--text-primary)' }}>
                Collection engine backend (:8080) is currently offline
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 2 }}>
                To launch missions or stream logs, start the Osam server:
                <code style={{ background: 'var(--bg-surface-2)', padding: '2px 6px', borderRadius: 4, marginLeft: 8, fontFamily: 'var(--font-mono)' }}>
                  python -m gui
                </code> in <code>E:\social_sherlock\scrapper\Osam</code>
              </div>
            </div>
          </div>
          <Button variant="secondary" size="sm" onClick={checkHealth}>
            Retry connection
          </Button>
        </div>
      )}

      {/* Main Grid: Launch Form (Left) + Missions & Log (Right) */}
      <div style={{ display: 'grid', gridTemplateColumns: '420px 1fr', gap: 24 }}>
        {/* Left Column: Settings-style Launch Form */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: 20,
          display: 'flex',
          flexDirection: 'column',
          gap: 16
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, borderBottom: '1px solid var(--border)', paddingBottom: 12 }}>
            <FiSliders size={16} style={{ color: 'var(--accent)' }} />
            <h2 style={{ fontSize: 14, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
              Start Collection Mission
            </h2>
          </div>

          <form onSubmit={handleLaunch} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* Target Platform Selection */}
            <div>
              <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', display: 'block', marginBottom: 8 }}>
                Target Platform
              </label>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                {PLATFORMS.map(p => {
                  const isSelected = context.platform === p.id;
                  return (
                    <label
                      key={p.id}
                      onClick={() => send('SET_FORM', { platform: p.id })}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '8px 12px',
                        borderRadius: 'var(--radius-sm)',
                        background: isSelected ? 'var(--accent-tint)' : 'var(--bg-surface-2)',
                        border: `1px solid ${isSelected ? 'var(--accent)' : 'var(--border)'}`,
                        cursor: 'pointer',
                        transition: 'all 0.15s ease'
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <span style={{ color: isSelected ? 'var(--accent)' : 'var(--text-secondary)' }}>
                          {p.icon}
                        </span>
                        <div>
                          <div style={{ fontSize: 13, fontWeight: 500, color: isSelected ? 'var(--text-primary)' : 'var(--text-secondary)' }}>
                            {p.label}
                          </div>
                          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                            {p.desc}
                          </div>
                        </div>
                      </div>
                      <input
                        type="radio"
                        name="platform"
                        checked={isSelected}
                        onChange={() => send('SET_FORM', { platform: p.id })}
                        style={{ accentColor: 'var(--accent)' }}
                      />
                    </label>
                  );
                })}
              </div>
            </div>

            {/* Target Input */}
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                  Target Identifier
                </label>
                <label style={{ fontSize: 11, color: 'var(--accent)', display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={context.isHashtag}
                    onChange={e => send('SET_FORM', { isHashtag: e.target.checked })}
                    style={{ accentColor: 'var(--accent)' }}
                  />
                  <span>Hashtag / Topic</span>
                </label>
              </div>
              <textarea
                value={context.target}
                onChange={e => send('SET_FORM', { target: e.target.value })}
                placeholder={context.isHashtag ? "#cybersecurity, #osint" : "Handle, channel, or subreddit (e.g. spectatorindex, r/technology)"}
                rows={2}
                style={{
                  width: '100%',
                  boxSizing: 'border-box',
                  background: 'var(--bg-surface-2)',
                  border: '1px solid var(--border-strong)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '8px 10px',
                  color: 'var(--text-primary)',
                  fontSize: 13,
                  fontFamily: 'inherit',
                  resize: 'none',
                  outline: 'none'
                }}
              />
            </div>

            {/* Limits */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div>
                <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                  Max posts
                </label>
                <input
                  type="number"
                  disabled={context.allPosts}
                  value={context.maxPosts}
                  onChange={e => send('SET_FORM', { maxPosts: e.target.value })}
                  min={1}
                  max={10000}
                  style={{
                    width: '100%',
                    boxSizing: 'border-box',
                    background: 'var(--bg-surface-2)',
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '6px 8px',
                    color: 'var(--text-primary)',
                    fontSize: 12,
                    fontFamily: 'var(--font-mono)'
                  }}
                />
              </div>

              <div>
                <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                  Max comments / post
                </label>
                <input
                  type="number"
                  disabled={context.allComments}
                  value={context.maxComments}
                  onChange={e => send('SET_FORM', { maxComments: e.target.value })}
                  min={0}
                  max={5000}
                  style={{
                    width: '100%',
                    boxSizing: 'border-box',
                    background: 'var(--bg-surface-2)',
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '6px 8px',
                    color: 'var(--text-primary)',
                    fontSize: 12,
                    fontFamily: 'var(--font-mono)'
                  }}
                />
              </div>
            </div>

            {/* Concurrency & Pacing */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div>
                <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                  Concurrency: <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>{context.concurrency} workers</span>
                </label>
                <input
                  type="range"
                  min={1}
                  max={8}
                  value={context.concurrency}
                  onChange={e => send('SET_FORM', { concurrency: e.target.value })}
                  style={{ width: '100%', accentColor: 'var(--accent)' }}
                />
              </div>

              <div>
                <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4 }}>
                  Anti-detection pacing
                </label>
                <select
                  value={context.pacing}
                  onChange={e => send('SET_FORM', { pacing: e.target.value })}
                  style={{
                    width: '100%',
                    background: 'var(--bg-surface-2)',
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '6px 8px',
                    color: 'var(--text-primary)',
                    fontSize: 12
                  }}
                >
                  <option value="stealth">Stealth (3-7s delay)</option>
                  <option value="balanced">Balanced (1.5-3s delay)</option>
                  <option value="turbo">Turbo (0.5s rapid)</option>
                </select>
              </div>
            </div>

            {/* Options Checkboxes */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 12 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', color: 'var(--text-secondary)' }}>
                <input
                  type="checkbox"
                  checked={context.downloadMedia}
                  onChange={e => send('SET_FORM', { downloadMedia: e.target.checked })}
                  style={{ accentColor: 'var(--accent)' }}
                />
                <span>Download media assets (images, video previews)</span>
              </label>

              {context.platform === 'instagram' && (
                <>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', color: 'var(--text-secondary)' }}>
                    <input
                      type="checkbox"
                      checked={context.scrapeStories}
                      onChange={e => send('SET_FORM', { scrapeStories: e.target.checked })}
                      style={{ accentColor: 'var(--accent)' }}
                    />
                    <span>Scrape 24h active stories</span>
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', color: 'var(--text-secondary)' }}>
                    <input
                      type="checkbox"
                      checked={context.scrapeHighlights}
                      onChange={e => send('SET_FORM', { scrapeHighlights: e.target.checked })}
                      style={{ accentColor: 'var(--accent)' }}
                    />
                    <span>Scrape profile highlights</span>
                  </label>
                </>
              )}
            </div>

            {/* Single Primary Action */}
            <Button
              type="submit"
              variant="primary"
              disabled={isLaunching || !context.fleetStatus.online || !context.target.trim()}
              style={{ width: '100%', marginTop: 8 }}
            >
              <FiPlay size={13} style={{ marginRight: 6 }} />
              {isLaunching ? 'Starting collection...' : 'Start collection'}
            </Button>
          </form>
        </div>

        {/* Right Column: Missions Table + Collapsible Collection Log */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Active Missions DataTable */}
          <div style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            overflow: 'hidden'
          }}>
            <div style={{
              padding: '12px 16px',
              borderBottom: '1px solid var(--border)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <FiLayers size={14} style={{ color: 'var(--accent)' }} />
                <h3 style={{ fontSize: 13, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                  Active Collection Missions
                </h3>
              </div>
              <Button variant="ghost" size="sm" onClick={loadJobs}>
                <FiRefreshCw size={11} style={{ marginRight: 4 }} /> Refresh
              </Button>
            </div>

            <DataTable
              columns={missionColumns}
              data={context.jobs}
              keyField="job_id"
              emptyMessage="No active collection missions in queue or execution."
              onRowClick={(row) => send('SELECT_JOB', { jobId: row.job_id })}
            />
          </div>

          {/* Collection Log Panel */}
          <div style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            overflow: 'hidden',
            display: 'flex',
            flexDirection: 'column'
          }}>
            {/* Header / Toolbar */}
            <div style={{
              padding: '10px 16px',
              background: 'var(--bg-surface-2)',
              borderBottom: '1px solid var(--border)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <FiTerminal size={14} style={{ color: 'var(--accent)' }} />
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>
                  Collection log {activeJob ? `· ${activeJob.platform} // ${activeJob.target}` : ''}
                </span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                {/* Level filters */}
                <div style={{ display: 'flex', background: 'var(--bg-app)', borderRadius: 'var(--radius-sm)', padding: 2 }}>
                  {['ALL', 'INFO', 'WARN', 'ERR'].map(lvl => (
                    <button
                      key={lvl}
                      type="button"
                      onClick={() => send('UPDATE_STREAM', { logFilter: lvl })}
                      style={{
                        padding: '2px 8px',
                        borderRadius: 3,
                        border: 'none',
                        background: context.logFilter === lvl ? 'var(--accent-tint)' : 'transparent',
                        color: context.logFilter === lvl ? 'var(--accent)' : 'var(--text-muted)',
                        fontSize: 11,
                        fontWeight: 600,
                        cursor: 'pointer'
                      }}
                    >
                      {lvl}
                    </button>
                  ))}
                </div>

                {/* Pause Button */}
                <button
                  type="button"
                  onClick={() => send('UPDATE_STREAM', { isPaused: !context.isPaused })}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: context.isPaused ? 'var(--warning)' : 'var(--text-muted)',
                    fontSize: 11,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                    cursor: 'pointer'
                  }}
                  title={context.isPaused ? 'Resume log stream' : 'Pause log stream'}
                >
                  <FiPause size={12} />
                  <span>{context.isPaused ? 'Paused' : 'Pause'}</span>
                </button>

                {/* Auto-scroll toggle */}
                <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={context.autoScroll}
                    onChange={e => send('UPDATE_STREAM', { autoScroll: e.target.checked })}
                    style={{ accentColor: 'var(--accent)' }}
                  />
                  <span>Auto-scroll</span>
                </label>

                {/* Copy logs */}
                <button
                  type="button"
                  onClick={handleCopyLogs}
                  style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
                  title="Copy logs to clipboard"
                >
                  {copiedLogs ? <FiCheck size={12} style={{ color: 'var(--ok)' }} /> : <FiCopy size={12} />}
                </button>

                {/* Clear logs */}
                <button
                  type="button"
                  onClick={() => send('UPDATE_LOGS', { logs: [] })}
                  style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
                  title="Clear logs"
                >
                  <FiTrash2 size={12} />
                </button>

                {/* Collapse toggle */}
                <button
                  type="button"
                  onClick={() => setLogCollapsed(!logCollapsed)}
                  style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
                  title={logCollapsed ? 'Expand log panel' : 'Collapse log panel'}
                >
                  {logCollapsed ? <FiChevronDown size={14} /> : <FiChevronUp size={14} />}
                </button>
              </div>
            </div>

            {/* Terminal Body */}
            {!logCollapsed && (
              <div style={{
                height: 380,
                overflowY: 'auto',
                padding: '12px 16px',
                background: 'var(--bg-app)',
                fontFamily: 'var(--font-mono)',
                fontSize: 12,
                lineHeight: 1.6,
                color: 'var(--text-secondary)'
              }}>
                {filteredLogs.length === 0 ? (
                  <div style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>
                    Waiting for active collection telemetry...
                  </div>
                ) : (
                  filteredLogs.map((log, idx) => {
                    const isErr = (log.level || '').includes('ERR') || (log.message || '').includes('ERROR');
                    const isWarn = (log.level || '').includes('WARN');
                    return (
                      <div key={idx} style={{ display: 'flex', gap: 8, marginBottom: 2 }}>
                        <span style={{ color: 'var(--text-muted)', userSelect: 'none' }}>
                          [{log.time || '--:--:--'}]
                        </span>
                        <span style={{
                          color: isErr ? 'var(--critical)' : isWarn ? 'var(--warning)' : 'var(--accent)',
                          fontWeight: 600
                        }}>
                          [{log.level || 'INFO'}]
                        </span>
                        <span style={{ color: isErr ? '#fca5a5' : 'var(--text-primary)', wordBreak: 'break-word' }}>
                          {typeof log.message === 'string' ? log.message : JSON.stringify(log.message || log)}
                        </span>
                      </div>
                    );
                  })
                )}
                <div ref={terminalEndRef} />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
