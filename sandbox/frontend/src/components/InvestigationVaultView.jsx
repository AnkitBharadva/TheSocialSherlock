import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import {
  FiShield,
  FiRefreshCw,
  FiDownload,
  FiDatabase,
  FiAlertTriangle,
  FiLayers,
  FiZap,
  FiShare2,
  FiExternalLink,
  FiX
} from 'react-icons/fi';
import { api } from '../api';
import { useMachine } from '../machines/core';
import { investigationMachine } from '../machines/investigationMachine';
import OsamScrapeModal from './OsamScrapeModal';

// UI Primitives
import PageHeader from './ui/PageHeader';
import KpiStrip from './ui/KpiStrip';
import Tabs from './ui/Tabs';
import Button from './ui/Button';
import Chip from './ui/Chip';

// Investigation Sub-Components
import TargetSwitcher from './investigation/TargetSwitcher';
import BriefTab from './investigation/BriefTab';
import TopicsTab from './investigation/TopicsTab';
import TimelineTab from './investigation/TimelineTab';
import PostsTab from './investigation/PostsTab';
import NewsTab from './investigation/NewsTab';
import ArtifactsTab from './investigation/ArtifactsTab';

// Deep Views
import CytoscapeGraph from './CytoscapeGraph';
import EmotionTimelineChart from './EmotionTimelineChart';
import DemographicsView from './DemographicsView';
import PostDossierModal from './PostDossierModal';

function formatTimestamp(isoStr) {
  if (!isoStr) return null;
  try {
    const d = new Date(isoStr);
    return d.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return isoStr;
  }
}

function timeAgo(isoStr) {
  if (!isoStr) return 'Recently';
  try {
    const diffMs = Date.now() - new Date(isoStr).getTime();
    const diffMin = Math.floor(diffMs / 60000);
    if (diffMin < 1) return 'Just now';
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHrs = Math.floor(diffMin / 60);
    if (diffHrs < 24) return `${diffHrs}h ago`;
    const diffDays = Math.floor(diffHrs / 24);
    return `${diffDays}d ago`;
  } catch {
    return 'Recently';
  }
}

const cleanSnippet = (text) => {
  if (!text) return '';
  return text
    .replace(/<[^>]*>?/gm, '')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .trim();
};

export default function InvestigationVaultView() {
  const [searchParams, setSearchParams] = useSearchParams();

  // URL-synced active tab with aliases support
  const rawTabParam = searchParams.get('tab') || 'brief';
  const tabAliases = {
    temporal: 'timeline',
    dorks: 'artifacts',
    social: 'posts',
    emotions: 'emotion',
    demographics: 'audience',
  };
  const activeTab = tabAliases[rawTabParam] || rawTabParam;

  const handleTabChange = (tabId) => {
    setSearchParams({ tab: tabId });
  };

  // Explicit Investigation State Machine
  const machine = useMachine(investigationMachine, {
    id: 'investigation-lifecycle',
  });
  const { context, state, send } = machine;

  // OSAM Deep Scrape Modal launcher state
  const [osamModalOpen, setOsamModalOpen] = useState(false);
  const [osamModalTarget, setOsamModalTarget] = useState('');
  const [osamModalPlatform, setOsamModalPlatform] = useState('instagram');

  // Polling ref to guarantee zero interval leaks
  const pollingRef = useRef(null);
  const abortControllerRef = useRef(null);

  const clearActivePolling = useCallback(() => {
    if (pollingRef.current) {
      clearInterval(pollingRef.current);
      pollingRef.current = null;
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => clearActivePolling();
  }, [clearActivePolling]);

  // Harvesting Engine Configuration helpers
  const toggleOsamPlatform = (plat) => {
    const prev = context.selectedOsamPlatforms || [];
    let next;
    if (prev.includes(plat)) {
      if (prev.length === 1) return;
      next = prev.filter((p) => p !== plat);
    } else {
      next = [...prev, plat];
    }
    send('SET_CONFIG', { selectedOsamPlatforms: next });
  };

  const handleSearch = async (searchQuery = context.query, bypassCache = context.forceRefresh) => {
    if (!searchQuery || !searchQuery.trim()) return;
    clearActivePolling();

    send('START_SEARCH', {
      query: searchQuery.trim(),
      forceRefresh: bypassCache,
    });

    try {
      const payload = {
        query: searchQuery.trim(),
        force_refresh: bypassCache,
        engine: context.scrapeEngine,
        historical_days: parseInt(context.historicalDays, 10) || 90,
        download_media: context.cockpitOsamDownloadMedia,
        max_comments: parseInt(context.cockpitOsamMaxComments, 10) || 10,
        osam_platforms: context.selectedOsamPlatforms,
      };

      const resp = await api.investigate(payload);

      if (resp.cache_hit && resp.dossier) {
        send('CACHE_HIT', {
          dossier: resp.dossier,
          investigation_id: resp.investigation_id,
        });

        // Background refresh of recent investigations and summary
        api.getVaultRecords({ table: 'investigations', page: 1, page_size: 30 })
          .then((r) => { if (r?.records) send('SET_VAULT_DATA', { recentInvestigations: r.records }); })
          .catch(() => {});
        api.getVaultSummary()
          .then((s) => { if (s) send('SET_VAULT_DATA', { vaultSummary: s }); })
          .catch(() => {});
      } else if (resp.investigation_id) {
        send('POLL_START', { investigationId: resp.investigation_id });
        pollMission(resp.investigation_id);
      } else {
        send('FAIL', { error: 'Invalid response from intelligence pipeline' });
      }
    } catch (err) {
      send('FAIL', { error: err.message || 'Failed to run investigation' });
    }
  };

  const pollMission = (invId) => {
    clearActivePolling();

    pollingRef.current = setInterval(async () => {
      try {
        const resp = await api.getInvestigation(invId);
        send('POLL_UPDATE', { status: resp.status });

        if (resp.status === 'COMPLETED' && resp.dossier) {
          clearActivePolling();
          send('COMPLETE', { dossier: resp.dossier });

          api.getVaultRecords({ table: 'investigations', page: 1, page_size: 30 })
            .then((r) => { if (r?.records) send('SET_VAULT_DATA', { recentInvestigations: r.records }); })
            .catch(() => {});
          api.getVaultSummary()
            .then((s) => { if (s) send('SET_VAULT_DATA', { vaultSummary: s }); })
            .catch(() => {});
        } else if (resp.status === 'FAILED') {
          clearActivePolling();
          send('FAIL', { error: 'Investigation pipeline encountered an execution failure.' });
        }
      } catch (err) {
        clearActivePolling();
        send('FAIL', { error: err.message || 'Connection lost to investigation pipeline.' });
      }
    }, 2000);
  };

  const loadInvestigationById = async (invId, rawQueryLabel) => {
    if (!invId) return;
    clearActivePolling();

    send('LOAD_INVESTIGATION', {
      id: invId,
      query: rawQueryLabel || context.query,
    });

    try {
      const resp = await api.getInvestigation(invId);
      if (resp && resp.dossier) {
        send('COMPLETE', { dossier: resp.dossier });
        if (resp.dossier.investigation?.raw_query) {
          send('SET_CONFIG', { query: resp.dossier.investigation.raw_query });
        }
      } else {
        if (rawQueryLabel) {
          await handleSearch(rawQueryLabel, false);
        } else {
          send('FAIL', { error: 'Dossier not found for specified investigation ID' });
        }
      }
    } catch (err) {
      send('FAIL', { error: err.message || 'Failed to load investigation dossier' });
    }
  };

  // Initial mount: load recent investigations & auto-load latest active investigation
  useEffect(() => {
    let isMounted = true;
    send('SET_VAULT_DATA', { loadingRecent: true });

    const loadVaultData = async () => {
      try {
        const [sumRes, invRes] = await Promise.allSettled([
          api.getVaultSummary(),
          api.getVaultRecords({ table: 'investigations', page: 1, page_size: 30 }),
        ]);
        if (!isMounted) return;

        const patch = { loadingRecent: false };
        if (sumRes.status === 'fulfilled' && sumRes.value) {
          patch.vaultSummary = sumRes.value;
        }
        if (invRes.status === 'fulfilled' && invRes.value?.records) {
          const recs = invRes.value.records;
          patch.recentInvestigations = recs;
          send('SET_VAULT_DATA', patch);

          if (!context.missionData && recs.length > 0) {
            const defaultTarget = recs.find(
              (r) => r.status === 'COMPLETED' && (r.posts_count > 0 || r.comments_count > 0 || r.news_count > 0)
            ) || recs[0];
            if (defaultTarget?.id) {
              loadInvestigationById(defaultTarget.id, defaultTarget.raw_query);
            }
          }
        } else {
          send('SET_VAULT_DATA', patch);
        }
      } catch (err) {
        console.warn('Failed to load initial vault investigations:', err);
        if (isMounted) send('SET_VAULT_DATA', { loadingRecent: false });
      }
    };

    loadVaultData();
    return () => { isMounted = false; };
  }, []);

  // Fetch Emotion Timeline & Demographics on tab change
  useEffect(() => {
    const invId = context.missionData?.investigation?.id;
    if (!invId) return;

    if (activeTab === 'emotion' && !context.emotionData && !context.emotionLoading) {
      const rawEt = context.missionData?.emotion_timeline;
      if (Array.isArray(rawEt) && rawEt.length > 0) {
        send('UPDATE_ANALYTICS', { emotionData: { timeline: rawEt } });
      } else {
        send('UPDATE_ANALYTICS', { emotionLoading: true });
        api.getEmotionTimeline(invId)
          .then((res) => {
            if (res && (res.timeline || Array.isArray(res))) {
              send('UPDATE_ANALYTICS', { emotionData: res, emotionLoading: false });
            } else {
              send('UPDATE_ANALYTICS', { emotionLoading: false });
            }
          })
          .catch((err) => {
            console.warn('Failed to load emotion timeline:', err);
            send('UPDATE_ANALYTICS', { emotionLoading: false });
          });
      }
    }

    if (activeTab === 'audience' && !context.demographicsData && !context.demographicsLoading) {
      if (context.missionData?.demographic_summary && Object.keys(context.missionData.demographic_summary).length > 0) {
        send('UPDATE_ANALYTICS', { demographicsData: context.missionData.demographic_summary });
      } else {
        send('UPDATE_ANALYTICS', { demographicsLoading: true });
        api.getDemographics(invId)
          .then((res) => {
            send('UPDATE_ANALYTICS', { demographicsData: res, demographicsLoading: false });
          })
          .catch((err) => {
            console.warn('Failed to load demographics:', err);
            send('UPDATE_ANALYTICS', { demographicsLoading: false });
          });
      }
    }
  }, [activeTab, context.missionData]);

  const [copiedBrief, setCopiedBrief] = useState(false);
  const copyBriefToClipboard = (text) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedBrief(true);
    setTimeout(() => setCopiedBrief(false), 2000);
  };

  const dossier = context.missionData || {};
  const inv = dossier.investigation || {};
  const brief = dossier.executive_brief || {};
  const temporal = dossier.temporal_dynamics || {};
  const newsList = dossier.news_articles || [];
  const rawSocialList = dossier.social_posts || [];

  // Defensive cross-platform deduplication
  const socialList = useMemo(() => {
    const seen = new Set();
    const unique = [];
    for (const post of rawSocialList) {
      if (!post) continue;
      const pid = String(post.post_id || post.id || '');
      const key = pid ? `${post.platform || ''}:${pid}` : `${post.platform || ''}:${(post.content_text || '').slice(0, 40)}`;
      if (!seen.has(key)) {
        seen.add(key);
        unique.push(post);
      }
    }
    return unique;
  }, [rawSocialList]);

  const rawGraph = dossier.knowledge_graph;
  const graph = useMemo(() => {
    if (!rawGraph) return { nodes: [], edges: [] };
    if (typeof rawGraph === 'string') {
      try {
        const parsed = JSON.parse(rawGraph);
        return (parsed && parsed.nodes) ? parsed : { nodes: [], edges: [] };
      } catch {
        return { nodes: [], edges: [] };
      }
    }
    return (rawGraph && rawGraph.nodes) ? rawGraph : { nodes: [], edges: [] };
  }, [rawGraph]);

  const sentiment = dossier.sentiment_overview || {};
  const timelineMeta = dossier.dissemination_timeline || {};
  const slicerMeta = inv.timeline_meta?.temporal_slicer || dossier.timeline_meta?.temporal_slicer || timelineMeta.temporal_slicer || null;
  const dorkList = dossier.dork_artifacts || timelineMeta.dork_artifacts || [];
  const thematicClusters = dossier.thematic_clusters || timelineMeta.thematic_clusters || [];
  const dorkQueries = timelineMeta.dork_queries || [
    `"${inv.raw_query || context.query}" filetype:pdf`,
    `"${inv.raw_query || context.query}" site:gov OR site:nic.in`,
    `intitle:"${(inv.raw_query || context.query).split(' ').slice(0, 3).join(' ')}" "report" OR "investigation"`,
  ];

  const tabs = [
    { id: 'brief', label: 'Brief' },
    { id: 'topics', label: 'Topics', count: thematicClusters.length },
    { id: 'timeline', label: 'Timeline' },
    { id: 'emotion', label: 'Emotion' },
    { id: 'audience', label: 'Audience' },
    { id: 'graph', label: 'Graph' },
    { id: 'news', label: 'News', count: newsList.length },
    { id: 'posts', label: 'Posts', count: socialList.length },
    { id: 'artifacts', label: 'Artifacts', count: dorkList.length },
  ];

  const downloadDossierAsPDF = () => {
    const rawMarkdown = brief.report_markdown || '';
    if (!rawMarkdown) {
      alert('No intelligence brief available to export.');
      return;
    }
    const win = window.open('', '_blank');
    if (win) {
      win.document.write(`
        <html>
          <head>
            <title>Social Sherlock Brief — ${inv.raw_query || context.query}</title>
            <style>
              body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; padding: 40px; color: #1e293b; line-height: 1.6; max-width: 800px; margin: 0 auto; }
              h1 { font-size: 22px; border-bottom: 2px solid #0f172a; padding-bottom: 8px; margin-bottom: 12px; }
              h2 { font-size: 16px; margin-top: 24px; color: #0f172a; }
              p { margin-bottom: 14px; font-size: 13px; }
              .meta { font-size: 11px; color: #64748b; margin-bottom: 24px; }
            </style>
          </head>
          <body>
            <h1>Social Sherlock — Intelligence Brief</h1>
            <div class="meta">Target: ${inv.raw_query || context.query} · Date: ${new Date().toLocaleString()} · Security: Confidential</div>
            <div>${rawMarkdown.replace(/\n\n/g, '<br/><br/>')}</div>
          </body>
        </html>
      `);
      win.document.close();
      win.print();
    }
  };

  const targetTitle = inv.raw_query || context.query || 'Investigation Vault';
  const isOperating = state === 'submitting' || state === 'polling';

  return (
    <div
      className="investigation-vault-view"
      style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}
      {...machine.bindProps({
        'data-operating': isOperating ? 'true' : 'false',
        'data-mission-status': context.missionStatus || 'IDLE',
      })}
    >
      {/* ─── Canonical Object PageHeader (§8.2) ─── */}
      <PageHeader
        icon={<FiShield size={18} style={{ color: 'var(--accent)' }} />}
        title={targetTitle}
        typeChip={<Chip type="type" label={inv.target_type || 'Person'} />}
        subtitle={`Investigation · ${context.recentInvestigations.length || 1} missions indexed · Updated ${timeAgo(inv.last_scraped_at)}`}
        freshness={inv.last_scraped_at ? formatTimestamp(inv.last_scraped_at) : null}
        onRefresh={() => handleSearch(inv.raw_query || context.query, true)}
        refreshing={isOperating}
        actions={
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Button
              variant="secondary"
              size="sm"
              icon={FiRefreshCw}
              loading={isOperating}
              onClick={() => handleSearch(inv.raw_query || context.query, true)}
            >
              Rescan
            </Button>
            <Button
              variant="ghost"
              size="sm"
              icon={FiDownload}
              onClick={downloadDossierAsPDF}
            >
              Export brief
            </Button>
          </div>
        }
      />

      {/* ─── Simplified Target Switcher & Popover (§8.2) ─── */}
      <TargetSwitcher
        query={context.query}
        setQuery={(q) => send('SET_CONFIG', { query: q })}
        onSearch={handleSearch}
        loading={isOperating}
        recentInvestigations={context.recentInvestigations}
        onSelectInvestigation={loadInvestigationById}
        currentInvId={inv.id}
        scrapeEngine={context.scrapeEngine}
        setScrapeEngine={(e) => send('SET_CONFIG', { scrapeEngine: e })}
        historicalDays={context.historicalDays}
        setHistoricalDays={(d) => send('SET_CONFIG', { historicalDays: d })}
        selectedOsamPlatforms={context.selectedOsamPlatforms}
        toggleOsamPlatform={toggleOsamPlatform}
        cockpitOsamMaxComments={context.cockpitOsamMaxComments}
        setCockpitOsamMaxComments={(c) => send('SET_CONFIG', { cockpitOsamMaxComments: c })}
        cockpitOsamDownloadMedia={context.cockpitOsamDownloadMedia}
        setCockpitOsamDownloadMedia={(m) => send('SET_CONFIG', { cockpitOsamDownloadMedia: m })}
        forceRefresh={context.forceRefresh}
        setForceRefresh={(f) => send('SET_CONFIG', { forceRefresh: f })}
        showOptionsPopover={context.showOptionsPopover}
        setShowOptionsPopover={() => send('TOGGLE_OPTIONS')}
      />

      {/* Micro-Stage Telemetry / Progress Banner */}
      {isOperating && (
        <div
          style={{
            backgroundColor: 'rgba(56, 189, 248, 0.08)',
            border: '1px solid rgba(56, 189, 248, 0.3)',
            borderRadius: 'var(--radius-sm)',
            padding: '10px 14px',
            color: 'var(--accent-blue)',
            fontSize: '12px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FiRefreshCw size={14} className="spin" />
            <span>
              <strong>[PIPELINE ACTIVE]</strong>{' '}
              {state === 'submitting'
                ? 'Contacting harvest fleet and verifying intelligence cache...'
                : `Autonomous scraping in progress (${context.missionStatus || 'COLLECTING'})...`}
            </span>
          </div>
          <button
            type="button"
            onClick={clearActivePolling}
            style={{
              background: 'transparent',
              border: '1px solid rgba(56, 189, 248, 0.4)',
              color: 'var(--accent-blue)',
              borderRadius: '4px',
              padding: '2px 8px',
              fontSize: '11px',
              cursor: 'pointer',
            }}
          >
            Cancel
          </button>
        </div>
      )}

      {/* Error alert banner with Retry & Dismiss */}
      {context.error && (
        <div
          style={{
            backgroundColor: 'var(--critical-tint)',
            border: '1px solid var(--critical)',
            borderRadius: 'var(--radius-sm)',
            padding: '10px 14px',
            color: 'var(--critical)',
            fontSize: '12px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '8px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FiAlertTriangle size={14} />
            <span>[PIPELINE ALERT] {context.error}</span>
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              onClick={() => handleSearch(context.query, true)}
              style={{
                background: 'var(--critical)',
                color: '#fff',
                border: 'none',
                borderRadius: '4px',
                padding: '2px 10px',
                fontSize: '11px',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Retry
            </button>
            <button
              type="button"
              onClick={() => send('DISMISS')}
              style={{
                background: 'transparent',
                color: 'var(--critical)',
                border: '1px solid var(--critical)',
                borderRadius: '4px',
                padding: '2px 8px',
                fontSize: '11px',
                cursor: 'pointer',
              }}
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {/* ─── Canonical KPI Strip (§8.2) ─── */}
      <KpiStrip
        items={[
          {
            label: 'Primary Wire Articles',
            value: newsList.length,
            subtext: 'MinHash Deduplicated',
          },
          {
            label: 'Social Discussions',
            value: socialList.length,
            subtext: 'Multi-Platform Threads',
          },
          {
            label: 'Search Artifacts',
            value: dorkList.length,
            subtext: 'Autonomous Operators',
          },
          {
            label: 'Thematic Topics',
            value: thematicClusters.length,
            subtext: 'Cross-Platform Clusters',
          },
          {
            label: 'Bot Risk',
            value: `${sentiment?.suspected_bot_ratio || 0}%`,
            subtext: `Toxicity index: ${sentiment?.toxicity_rate || 0.0}`,
            statusDot: sentiment?.suspected_bot_ratio > 0 ? 'critical' : 'ok',
          },
        ]}
      />

      {/* ─── URL-Synced Tabs Deck (§8.2) ─── */}
      <Tabs
        tabs={tabs}
        activeTab={activeTab}
        onChange={handleTabChange}
      />

      {/* ─── Tab Content Views ─── */}
      <div className="investigation-tab-pane" style={{ marginTop: '4px' }}>
        {activeTab === 'brief' && (
          <BriefTab
            brief={brief}
            sentiment={sentiment}
            newsList={newsList}
            socialList={socialList}
            onInspectPost={(post) => send('SELECT_POST', { post })}
            onDownloadPDF={downloadDossierAsPDF}
            onDownloadMarkdown={() => {}}
            onCopyBrief={() => copyBriefToClipboard(brief.report_markdown)}
            copiedBrief={copiedBrief}
            targetName={targetTitle}
          />
        )}

        {activeTab === 'topics' && (
          <TopicsTab
            thematicClusters={thematicClusters}
            socialList={socialList}
            onInspectPost={(post) => send('SELECT_POST', { post })}
          />
        )}

        {activeTab === 'timeline' && (
          <TimelineTab
            temporal={temporal}
            slicerMeta={slicerMeta}
            newsList={newsList}
            socialList={socialList}
            cleanSnippet={cleanSnippet}
          />
        )}

        {activeTab === 'emotion' && (
          <EmotionTimelineChart
            timeline={context.emotionData?.timeline || []}
            totalDatapoints={socialList.length + newsList.length}
            comments={dossier.comments || []}
            posts={socialList}
          />
        )}

        {activeTab === 'audience' && (
          <DemographicsView
            demographics={context.demographicsData || dossier.demographic_summary || {}}
            loading={context.demographicsLoading}
          />
        )}

        {activeTab === 'graph' && (
          <div style={{ display: 'grid', gridTemplateColumns: context.selectedNode ? 'minmax(0, 3fr) 300px' : '1fr', gap: '16px' }}>
            <div
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-md)',
                padding: '16px',
                minHeight: '520px',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <h3 style={{ margin: 0, fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>
                  Target Intelligence Graph
                </h3>
                <div style={{ display: 'flex', gap: '10px', fontSize: '11px', color: 'var(--text-secondary)' }}>
                  <span>● Target</span>
                  <span>● Entity</span>
                  <span>● Article</span>
                  <span>● Post</span>
                </div>
              </div>

              {graph.nodes && graph.nodes.length > 0 ? (
                <CytoscapeGraph graphData={graph} onNodeClick={(node) => send('SELECT_NODE', { node })} />
              ) : (
                <div style={{ padding: '60px 20px', textAlign: 'center', color: 'var(--text-secondary)' }}>
                  <p style={{ margin: 0, fontSize: '13px' }}>
                    No graph relationships cataloged for this target.
                  </p>
                </div>
              )}
            </div>

            {context.selectedNode && (
              <div
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-md)',
                  padding: '16px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '10px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border)', paddingBottom: '8px' }}>
                  <span style={{ fontSize: '11px', fontWeight: 600, textTransform: 'uppercase', color: 'var(--text-secondary)' }}>
                    Node Details
                  </span>
                  <button
                    type="button"
                    onClick={() => send('SELECT_NODE', { node: null })}
                    style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
                  >
                    <FiX size={14} />
                  </button>
                </div>
                <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)' }}>
                  {context.selectedNode.data?.label || context.selectedNode.id}
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
                  Type: <Chip type="type" label={context.selectedNode.data?.type || 'Entity'} />
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'news' && (
          <NewsTab
            newsList={newsList}
            cleanSnippet={cleanSnippet}
          />
        )}

        {activeTab === 'posts' && (
          <PostsTab
            posts={socialList}
            onInspectPost={(post) => send('SELECT_POST', { post })}
          />
        )}

        {activeTab === 'artifacts' && (
          <ArtifactsTab
            dorkList={dorkList}
            dorkQueries={dorkQueries}
          />
        )}
      </div>

      {/* ─── Post Intelligence Dossier Slide-Over Inspector (§8.3) ─── */}
      {context.selectedPostForDossier && (
        <PostDossierModal
          postId={context.selectedPostForDossier.post_id || context.selectedPostForDossier.id}
          initialPost={context.selectedPostForDossier}
          onClose={() => send('SELECT_POST', { post: null })}
          onOpenOsam={(handle, platform) => {
            send('SELECT_POST', { post: null });
            setOsamModalTarget(handle);
            setOsamModalPlatform(platform);
            setOsamModalOpen(true);
          }}
        />
      )}

      {/* ─── OSAM Deep Scrape Fleet Modal (Now fully functional!) ─── */}
      <OsamScrapeModal
        isOpen={osamModalOpen}
        onClose={() => setOsamModalOpen(false)}
        initialTarget={osamModalTarget}
        initialPlatform={osamModalPlatform}
        investigationId={inv.id}
        onSuccess={() => {
          handleSearch(context.query, true);
        }}
      />
    </div>
  );
}
