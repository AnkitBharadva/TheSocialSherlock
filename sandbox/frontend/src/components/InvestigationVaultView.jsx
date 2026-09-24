import React, { useState, useEffect, useLayoutEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
  AreaChart,
  Area,
} from 'recharts';
import {
  Search,
  RefreshCw,
  Database,
  Cpu,
  Radio,
  ExternalLink,
  Clock,
  Shield,
  AlertTriangle,
  Users,
  MessageSquare,
  Share2,
  ThumbsUp,
  Activity,
  Layers,
  ChevronDown,
  ChevronUp,
  Bot,
  Zap,
  Terminal,
  Tag,
  Copy,
  Check,
  FileText,
  Download,
  Filter,
  Globe,
  CornerDownRight,
  TrendingUp,
  X,
  CheckCircle,
  Calendar,
  Smile,
} from 'lucide-react';
import { api } from '../api';
import CytoscapeGraph from './CytoscapeGraph';
import EmotionTimelineChart from './EmotionTimelineChart';
import DemographicsView from './DemographicsView';

const getPlatformProfileUrl = (platform, handle) => {
  const clean = (handle || '').replace(/^[@u/]+/, '');
  if (!clean) return '#';
  const p = (platform || '').toLowerCase();
  if (p === 'reddit') return `https://reddit.com/user/${clean}`;
  if (p === 'x' || p === 'twitter') return `https://x.com/${clean}`;
  if (p === 'instagram') return `https://instagram.com/${clean}`;
  if (p === 'facebook') return `https://facebook.com/${clean}`;
  if (p === 'youtube') return `https://youtube.com/@${clean}`;
  return `https://duckduckgo.com/?q=${encodeURIComponent(clean)}`;
};

const getPostDirectUrl = (post) => {
  if (!post) return '#';
  const p = (post.platform || '').toLowerCase();
  const rawUrl = post.post_url || '';
  const cleanHandle = (post.author_handle || '').replace(/^[@u/]+/, '').trim();
  const id = String(post.post_id || '').trim();

  // Direct platform URL takes precedence if not a search/news aggregator link
  if (rawUrl && rawUrl.startsWith('http') && !rawUrl.includes('news.google.com')) {
    return rawUrl;
  }

  if (p === 'reddit') {
    if (rawUrl && rawUrl.includes('reddit.com')) return rawUrl;
    if (id.startsWith('/r/') || id.startsWith('r/')) return `https://www.reddit.com/${id.replace(/^\//, '')}`;
    if (id && !id.startsWith('rd_')) return `https://www.reddit.com/comments/${id}`;
    if (cleanHandle) return `https://www.reddit.com/user/${cleanHandle}`;
    return 'https://www.reddit.com';
  }

  if (p === 'x' || p === 'twitter') {
    if (rawUrl && (rawUrl.includes('x.com') || rawUrl.includes('twitter.com'))) return rawUrl;
    if (id && !id.startsWith('x_') && /^\d+$/.test(id)) {
      return `https://x.com/${cleanHandle || 'i'}/status/${id}`;
    }
    if (cleanHandle && cleanHandle !== 'x_analyst') {
      return `https://x.com/${cleanHandle}`;
    }
    return `https://x.com/search?q=${encodeURIComponent(cleanSnippet(post.content_text || '').slice(0, 50))}`;
  }

  if (p === 'instagram') {
    if (rawUrl && (rawUrl.includes('instagram.com/p/') || rawUrl.includes('instagram.com/reel/'))) return rawUrl;
    if (id && !id.startsWith('ig_prof_') && !id.startsWith('ig_')) {
      return `https://www.instagram.com/p/${id}/`;
    }
    if (cleanHandle) {
      return `https://www.instagram.com/${cleanHandle}/`;
    }
    return 'https://www.instagram.com';
  }

  if (p === 'youtube') {
    if (rawUrl && rawUrl.includes('youtube.com')) return rawUrl;
    if (cleanHandle) return `https://www.youtube.com/@${cleanHandle}`;
    return 'https://www.youtube.com';
  }

  if (p === 'facebook') {
    if (rawUrl && rawUrl.includes('facebook.com')) return rawUrl;
    if (cleanHandle) return `https://www.facebook.com/${cleanHandle}`;
    return 'https://www.facebook.com';
  }

  if (rawUrl && rawUrl.startsWith('http')) return rawUrl;
  return '#';
};

const cleanSnippet = (text) => {
  if (!text) return '';
  let cleaned = text.replace(/<[^>]*>?/gm, '');
  cleaned = cleaned
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>');
  return cleaned.trim();
};

export default function InvestigationVaultView() {
  const [query, setQuery] = useState('');
  const [forceRefresh, setForceRefresh] = useState(false);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('brief');
  const [missionData, setMissionData] = useState(null);
  const [missionStatus, setMissionStatus] = useState(null);
  const [error, setError] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [expandedComments, setExpandedComments] = useState({});
  const [selectedTopicId, setSelectedTopicId] = useState('ALL');
  const [copiedUrl, setCopiedUrl] = useState(null);
  const [copiedBrief, setCopiedBrief] = useState(false);
  const [socialPlatformFilter, setSocialPlatformFilter] = useState('ALL');
  
  // Osam ScrapeFleet Modal State
  const [showOsamModal, setShowOsamModal] = useState(false);
  const [osamPlatform, setOsamPlatform] = useState('instagram');
  const [osamTarget, setOsamTarget] = useState('');
  const [osamMaxPosts, setOsamMaxPosts] = useState(20);
  const [osamMaxComments, setOsamMaxComments] = useState(10);
  const [osamYearFilter, setOsamYearFilter] = useState('');
  const [osamMonthFilter, setOsamMonthFilter] = useState('');
  const [osamDownloadMedia, setOsamDownloadMedia] = useState(true);
  const [osamPacing, setOsamPacing] = useState('balanced');
  const [osamConcurrency, setOsamConcurrency] = useState(2);
  const [osamSourcePost, setOsamSourcePost] = useState(null);
  const [osamLoading, setOsamLoading] = useState(false);
  const [osamResult, setOsamResult] = useState(null);
  const [osamError, setOsamError] = useState(null);

  // Analytics Framework State (Components B & C)
  const [emotionData, setEmotionData] = useState(null);
  const [emotionLoading, setEmotionLoading] = useState(false);
  const [demographicsData, setDemographicsData] = useState(null);
  const [demographicsLoading, setDemographicsLoading] = useState(false);

  const openOsamForPost = (post) => {
    if (!post) return;
    const rawHandle = post.author_handle || '';
    const clean = rawHandle.replace(/^[@u/]+/, '').trim();
    const fallbackTarget = (inv.raw_query || query || '').replace(/^[@u/]+/, '').trim();
    setOsamTarget(clean || fallbackTarget);
    
    const p = (post.platform || 'instagram').toLowerCase();
    const mappedPlatform = p === 'twitter' ? 'x' : ['instagram', 'x', 'reddit', 'facebook', 'telegram'].includes(p) ? p : 'instagram';
    setOsamPlatform(mappedPlatform);

    // If post indicates high comment volume, pre-set comments parameter
    const commCount = post.current_metrics?.comments || (post.comments || []).length || 10;
    if (commCount > 10) {
      setOsamMaxComments(Math.min(100, Math.max(15, commCount)));
    }

    setOsamSourcePost({
      id: post.id || post.post_id,
      handle: post.author_handle || clean || fallbackTarget,
      platform: post.platform || mappedPlatform,
      snippet: cleanSnippet(post.content_text || ''),
      url: getPostDirectUrl(post),
      comments_count: commCount,
    });

    if (post.posted_at) {
      try {
        const dt = new Date(post.posted_at);
        if (!isNaN(dt.getFullYear())) {
          setOsamYearFilter(String(dt.getFullYear()));
        }
      } catch (e) {}
    }

    setOsamResult(null);
    setOsamError(null);
    setShowOsamModal(true);
  };

  const handleLaunchOsamScrape = async (e) => {
    if (e) e.preventDefault();
    if (!osamTarget.trim()) return;
    setOsamLoading(true);
    setOsamError(null);
    setOsamResult(null);

    try {
      const payload = {
        investigation_id: missionData?.investigation?.id || undefined,
        platform: osamPlatform,
        target: osamTarget.trim(),
        max_posts: parseInt(osamMaxPosts, 10) || 20,
        max_comments: parseInt(osamMaxComments, 10) || 10,
        download_media: osamDownloadMedia,
        pacing: osamPacing || 'balanced',
        concurrency: parseInt(osamConcurrency, 10) || 2,
      };
      if (osamYearFilter) payload.year_filter = parseInt(osamYearFilter, 10);
      if (osamMonthFilter) payload.month_filter = parseInt(osamMonthFilter, 10);

      const res = await api.osamDeepScrape(payload);
      if (res && res.success) {
        setOsamResult(res);
      } else {
        setOsamError(res?.error || 'Scraping mission finished with no results');
      }
    } catch (err) {
      setOsamError(err.message || 'Failed to complete Osam scraping mission');
    } finally {
      setOsamLoading(false);
    }
  };

  // Animated sliding tab indicator state & refs
  const [indicatorStyle, setIndicatorStyle] = useState({ left: 0, width: 0, opacity: 0 });
  const [hasMountedIndicator, setHasMountedIndicator] = useState(false);
  const deckRef = useRef(null);
  const tabRefs = useRef({});

  useLayoutEffect(() => {
    const updateIndicator = () => {
      const currentTabEl = tabRefs.current[activeTab];
      if (currentTabEl) {
        setIndicatorStyle({
          left: currentTabEl.offsetLeft,
          width: currentTabEl.offsetWidth,
          opacity: 1,
        });
      }
    };

    updateIndicator();

    // Enable smooth transition after initial paint
    const timer = setTimeout(() => {
      setHasMountedIndicator(true);
    }, 50);

    let resizeObserver = null;
    if (window.ResizeObserver && deckRef.current) {
      resizeObserver = new ResizeObserver(() => {
        updateIndicator();
      });
      resizeObserver.observe(deckRef.current);
    }

    window.addEventListener('resize', updateIndicator);
    return () => {
      clearTimeout(timer);
      window.removeEventListener('resize', updateIndicator);
      if (resizeObserver) resizeObserver.disconnect();
    };
  }, [activeTab]);

  const handleSearch = async (searchQuery = query, bypassCache = forceRefresh) => {
    if (!searchQuery.trim()) return;
    setLoading(true);
    setError(null);
    setSelectedNode(null);
    setEmotionData(null);
    setDemographicsData(null);

    try {
      const resp = await api.investigate(searchQuery.trim(), bypassCache);
      if (resp.cache_hit && resp.dossier) {
        setMissionData(resp.dossier);
        setMissionStatus('COMPLETED');
        setLoading(false);
      } else {
        // Dispatched background mission -> Poll
        setMissionStatus('STARTED');
        pollMission(resp.investigation_id);
      }
    } catch (err) {
      setError(err.message || 'Failed to dispatch mission');
      setLoading(false);
    }
  };

  const pollMission = (invId) => {
    const interval = setInterval(async () => {
      try {
        const resp = await api.getInvestigation(invId);
        setMissionStatus(resp.status);
        if (resp.status === 'COMPLETED' && resp.dossier) {
          setMissionData(resp.dossier);
          setLoading(false);
          clearInterval(interval);
        } else if (resp.status === 'FAILED') {
          setError('Investigation pipeline failed.');
          setLoading(false);
          clearInterval(interval);
        }
      } catch (err) {
        clearInterval(interval);
        setLoading(false);
      }
    }, 2000);
  };

  // Fetch or initialize Emotion Timeline & Demographics data
  useEffect(() => {
    const invId = missionData?.investigation?.id;
    if (!invId) return;

    if (activeTab === 'emotions' && !emotionData) {
      if (missionData?.emotion_timeline && missionData.emotion_timeline.length > 0) {
        setEmotionData({
          timeline: missionData.emotion_timeline,
          total_analyzed: (missionData.comments || []).length || (missionData.social_posts || []).length,
        });
      } else {
        setEmotionLoading(true);
        api.getEmotionTimeline(invId)
          .then((res) => setEmotionData(res))
          .catch((err) => console.warn('Failed to load emotion timeline:', err))
          .finally(() => setEmotionLoading(false));
      }
    }

    if (activeTab === 'demographics' && !demographicsData) {
      if (missionData?.demographic_summary && Object.keys(missionData.demographic_summary).length > 0) {
        setDemographicsData(missionData.demographic_summary);
      } else {
        setDemographicsLoading(true);
        api.getDemographics(invId)
          .then((res) => setDemographicsData(res))
          .catch((err) => console.warn('Failed to load demographics:', err))
          .finally(() => setDemographicsLoading(false));
      }
    }
  }, [activeTab, missionData]);

  const toggleComments = (postId) => {
    setExpandedComments((prev) => ({
      ...prev,
      [postId]: !prev[postId],
    }));
  };

  const copyBriefToClipboard = (text) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedBrief(true);
    setTimeout(() => setCopiedBrief(false), 2000);
  };

  const dossier = missionData || {};
  const inv = dossier.investigation || {};
  const brief = dossier.executive_brief || {};
  const temporal = dossier.temporal_dynamics || {};
  const graph = dossier.knowledge_graph || { nodes: [], edges: [] };
  const newsList = dossier.news_articles || [];
  const socialList = dossier.social_posts || [];
  const commentList = dossier.comments || [];
  const sentiment = dossier.sentiment_overview || {};
  const timelineMeta = dossier.dissemination_timeline || {};
  const dorkList = dossier.dork_artifacts || timelineMeta.dork_artifacts || [];
  const thematicClusters = dossier.thematic_clusters || timelineMeta.thematic_clusters || [];
  const dorkQueries = timelineMeta.dork_queries || [
    `"${inv.raw_query || query}" filetype:pdf`,
    `"${inv.raw_query || query}" site:gov OR site:nic.in`,
    `intitle:"${(inv.raw_query || query).split(' ').slice(0, 3).join(' ')}" "report" OR "investigation"`,
  ];

  // Filtered social list
  const filteredSocialList = socialPlatformFilter === 'ALL'
    ? socialList
    : socialList.filter((p) => (p.platform || '').toLowerCase() === socialPlatformFilter.toLowerCase());

  // Tabs configuration
  // Tabs configuration - concise, professional enterprise labels
  const tabs = [
    { id: 'brief', label: 'Executive Brief', icon: Shield, count: null },
    { id: 'topics', label: 'Topic Clusters', icon: Tag, count: thematicClusters.length },
    { id: 'dorks', label: 'Dorks & Artifacts', icon: Terminal, count: dorkList.length },
    { id: 'temporal', label: 'Timeline & Velocity', icon: Activity, count: null },
    { id: 'emotions', label: 'Emotion Timeline', icon: Activity, count: null },
    { id: 'demographics', label: 'Audience Demographics', icon: Users, count: null },
    { id: 'graph', label: 'Knowledge Graph', icon: Layers, count: null },
    { id: 'news', label: 'News Wire', icon: ExternalLink, count: newsList.length },
    { id: 'social', label: 'Social Feed', icon: Users, count: socialList.length },
  ];

  // ─── Executive Dossier Download & Formatting Engine ───
  const downloadDossierAsPDF = () => {
    const rawMarkdown = brief.report_markdown || '';
    if (!rawMarkdown) {
      alert('No intelligence brief available to export. Please run a mission query first.');
      return;
    }

    const targetQuery = inv.raw_query || query || 'Intelligence Target';
    const timestamp = brief.generated_at ? new Date(brief.generated_at).toLocaleString() : new Date().toLocaleString();
    const domainLabel = brief.domain === 'TREND_CREATOR_INTELLIGENCE' ? 'CREATOR & TREND INTELLIGENCE' : 'DEFENSE & SECURITY OSINT';
    const threatLevel = brief.threat_level || 'MODERATE';
    const botRatio = sentiment?.suspected_bot_ratio || 0;
    const toxicityRate = sentiment?.toxicity_rate || 0;
    const modelUsed = brief.model_used || 'Qwen 3.5 Synthesis Engine';

    let htmlContent = rawMarkdown
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');

    htmlContent = htmlContent
      .replace(/^### (.*$)/gim, '<h3 class="section-title">$1</h3>')
      .replace(/^## (.*$)/gim, '<h2 class="sub-title">$1</h2>')
      .replace(/^# (.*$)/gim, '<h1 class="main-title">$1</h1>')
      .replace(/\*\*(.*?)\*\*/gim, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/gim, '<em>$1</em>')
      .replace(/^\s*[-*]\s+(.*$)/gim, '<li class="bullet-item">$1</li>')
      .replace(/(<li class="bullet-item">.*?<\/li>)+/gims, '<ul class="bullet-list">$&</ul>')
      .replace(/^\s*(\d+)\.\s+(.*$)/gim, '<li class="num-item"><span class="num-idx">$1.</span> $2</li>')
      .replace(/(<li class="num-item">.*?<\/li>)+/gims, '<ol class="num-list">$&</ol>');

    const blocks = htmlContent.split(/\n\s*\n/);
    const formattedBlocks = blocks.map((block) => {
      const b = block.trim();
      if (!b) return '';
      if (b.startsWith('<h1') || b.startsWith('<h2') || b.startsWith('<h3') || b.startsWith('<ul') || b.startsWith('<ol')) {
        return b;
      }
      return `<p class="report-p">${b.replace(/\n/g, '<br/>')}</p>`;
    }).filter(Boolean).join('\n');

    const printWindow = window.open('', '_blank');
    if (!printWindow) {
      alert('Pop-up was blocked. Please allow pop-ups for this site to export PDF.');
      return;
    }

    const printDoc = `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>SOCIAL_SHERLOCK_DOSSIER_${targetQuery.replace(/[^a-zA-Z0-9]/g, '_').slice(0, 32)}</title>
  <style>
    @page { size: A4 portrait; margin: 18mm 18mm 20mm 18mm; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      color: #0f172a; background: #ffffff; margin: 0; padding: 0; font-size: 10pt; line-height: 1.65;
    }
    .dossier-pdf-header {
      display: flex; justify-content: space-between; align-items: flex-start;
      border-bottom: 2.5px solid #0284c7; padding-bottom: 12px; margin-bottom: 16px;
    }
    .brand-title { font-size: 16pt; font-weight: 800; color: #0369a1; letter-spacing: 0.5px; margin: 0; }
    .brand-sub { font-size: 8.5pt; color: #64748b; margin: 3px 0 0 0; text-transform: uppercase; letter-spacing: 0.6px; }
    .classification-stamp {
      font-size: 8.5pt; font-weight: 800; color: #0284c7; border: 1.5px solid #0284c7;
      padding: 4px 10px; border-radius: 4px; text-transform: uppercase; letter-spacing: 0.8px; white-space: nowrap;
    }
    .meta-grid {
      width: 100%; border-collapse: collapse; margin-bottom: 18px;
      background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; font-size: 8.5pt;
    }
    .meta-grid td { padding: 6px 10px; border: 1px solid #e2e8f0; }
    .meta-lbl { font-weight: 700; color: #475569; width: 22%; background: #f1f5f9; text-transform: uppercase; font-size: 7.5pt; letter-spacing: 0.5px; }
    .meta-val { font-weight: 600; color: #0f172a; }
    .status-badge { display: inline-block; padding: 2px 7px; border-radius: 4px; font-weight: 700; font-size: 8pt; background: #e0f2fe; color: #0369a1; }
    h1.main-title { font-size: 13pt; font-weight: 800; color: #0f172a; border-bottom: 1.5px solid #e2e8f0; padding-bottom: 6px; margin-top: 16px; margin-bottom: 12px; }
    h2.sub-title { font-size: 11pt; font-weight: 700; color: #0369a1; margin-top: 14px; margin-bottom: 8px; }
    h3.section-title {
      font-size: 10.5pt; font-weight: 800; color: #0284c7; background: #f0f9ff;
      border-left: 3.5px solid #0284c7; padding: 5px 10px; margin-top: 16px; margin-bottom: 8px;
      letter-spacing: 0.2px; page-break-after: avoid;
    }
    p.report-p { margin: 0 0 10px 0; text-align: justify; color: #334155; }
    strong { color: #0f172a; font-weight: 700; }
    ul.bullet-list, ol.num-list { margin: 6px 0 12px 0; padding-left: 20px; }
    li.bullet-item, li.num-item { margin-bottom: 5px; color: #334155; }
    .num-idx { font-weight: 700; color: #0284c7; }
    .pdf-footer {
      border-top: 1px solid #cbd5e1; padding-top: 8px; margin-top: 24px;
      display: flex; justify-content: space-between; font-size: 8pt; color: #64748b;
    }
  </style>
</head>
<body>
  <div class="dossier-pdf-header">
    <div>
      <h1 class="brand-title">SOCIAL SHERLOCK INTELLIGENCE PLATFORM</h1>
      <p class="brand-sub">Sentinel Autonomous OSINT Collection &amp; Predictive Analytics</p>
    </div>
    <div class="classification-stamp">OFFICIAL DOSSIER • DECLASSIFIED</div>
  </div>

  <table class="meta-grid">
    <tr>
      <td class="meta-lbl">TARGET QUERY</td>
      <td class="meta-val" colspan="3"><strong>${targetQuery}</strong></td>
    </tr>
    <tr>
      <td class="meta-lbl">MISSION DOMAIN</td>
      <td class="meta-val">${domainLabel}</td>
      <td class="meta-lbl">THREAT LEVEL</td>
      <td class="meta-val"><span class="status-badge">${threatLevel}</span></td>
    </tr>
    <tr>
      <td class="meta-lbl">GENERATED AT</td>
      <td class="meta-val">${timestamp}</td>
      <td class="meta-lbl">TELEMETRY</td>
      <td class="meta-val">Bot Ratio: ${botRatio}% | Toxicity: ${toxicityRate}</td>
    </tr>
    <tr>
      <td class="meta-lbl">SYNTHESIS ENGINE</td>
      <td class="meta-val" colspan="3">${modelUsed}</td>
    </tr>
  </table>

  <div class="report-content">
    ${formattedBlocks}
  </div>

  <div class="pdf-footer">
    <span>SOCIAL SHERLOCK INTELLIGENCE • RESTRICTED DISSEMINATION</span>
    <span>CONFIDENTIAL &bull; FOR AUTHORIZED EYES ONLY</span>
  </div>

  <script>
    window.onload = function() {
      setTimeout(function() {
        window.print();
      }, 250);
    };
  <\/script>
</body>
</html>`;

    printWindow.document.open();
    printWindow.document.write(printDoc);
    printWindow.document.close();
  };

  const downloadDossierAsMarkdown = () => {
    const rawMarkdown = brief.report_markdown || '';
    if (!rawMarkdown) return;
    const targetQuery = inv.raw_query || query || 'Intelligence_Target';
    const blob = new Blob([rawMarkdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `SOCIAL_SHERLOCK_DOSSIER_${targetQuery.replace(/[^a-zA-Z0-9]/g, '_').slice(0, 40)}.md`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };


  return (
    <div className="vault-cockpit-container">
      {/* ─── Enterprise Dashboard Header ─── */}
      <div className="cockpit-header-bar">
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
          <div className="cockpit-shield-icon">
            <Shield size={20} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <h1 className="cockpit-title-text">
                Social Sherlock Intelligence Platform
              </h1>
              <span className="live-status-pill">
                <span className="live-status-dot" />
                Live Monitoring
              </span>
            </div>
            <p className="cockpit-subtitle-text">
              Real-time OSINT collection, predictive analytics &amp; entity intelligence
            </p>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          {/* Telemetry Hardware Badges */}
          <div className="hardware-pill-group">
            <div className="hardware-pill">
              <Database size={13} color="#44f343" />
              <span className="pill-label">Database:</span>
              <span className="pill-val green">PostgreSQL 16</span>
            </div>

            <div className="hardware-pill">
              <Radio size={13} color="#1f6cc6" />
              <span className="pill-label">Network:</span>
              <span className="pill-val cyan">WARP Egress</span>
            </div>

            <div className="hardware-pill">
              <Cpu size={13} color="#b0d1c6" />
              <span className="pill-label">Inference:</span>
              <span className="pill-val purple">Qwen 3.5</span>
            </div>
          </div>

          {/* Quick Launch Osam Button in Header */}
          <button
            type="button"
            className="cockpit-osam-quick-btn"
            onClick={() => {
              setOsamResult(null);
              setOsamError(null);
              setShowOsamModal(true);
            }}
            title="Launch Osam ScrapeFleet on a specific social media account"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 14px',
              borderRadius: '6px',
              fontSize: '11.5px',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              background: 'rgba(245, 158, 11, 0.15)',
              border: '1px solid rgba(245, 158, 11, 0.5)',
              color: '#fbbf24',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
              boxShadow: '0 0 10px rgba(245, 158, 11, 0.15)',
            }}
          >
            <Zap size={13} color="#fbbf24" />
            <span>Launch Osam Scrape</span>
          </button>
        </div>
      </div>

      {/* ─── Search & Query Dispatcher ─── */}
      <div className="cockpit-search-card">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSearch(query, forceRefresh);
          }}
          className="cockpit-search-form"
        >
          <div className="cockpit-input-wrapper">
            <Search size={16} className="cockpit-input-icon" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search target entity, topic, or threat vector (e.g. 'ISRO Gaganyaan', 'Shahzad Bhatti')..."
              className="cockpit-search-input"
            />
          </div>

          <button
            type="button"
            className={`cockpit-rescan-toggle ${forceRefresh ? 'active' : ''}`}
            onClick={() => setForceRefresh(!forceRefresh)}
            title={forceRefresh ? 'Force rescan active: Live web scraping enabled' : 'Enable to bypass cache and run fresh OSINT scrape'}
          >
            <span className="toggle-indicator-track">
              <span className="toggle-indicator-dot" />
            </span>
            <span className="toggle-label-text">Force Rescan</span>
          </button>

          <button
            type="submit"
            disabled={loading}
            className="cockpit-dispatch-btn"
          >
            {loading ? <RefreshCw size={14} className="spin" /> : <Zap size={14} />}
            <span>{loading ? 'Analyzing...' : 'Dispatch Mission'}</span>
          </button>

          <button
            type="button"
            className="cockpit-osam-btn"
            onClick={() => {
              setOsamResult(null);
              setOsamError(null);
              setShowOsamModal(true);
            }}
            title="Deep Scrape target profile via Osam ScrapeFleet"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '9px 15px',
              borderRadius: '6px',
              fontSize: '12px',
              fontWeight: 700,
              cursor: 'pointer',
              background: 'linear-gradient(135deg, rgba(245, 158, 11, 0.2), rgba(217, 119, 6, 0.3))',
              border: '1px solid rgba(245, 158, 11, 0.55)',
              color: '#fbbf24',
              whiteSpace: 'nowrap',
              boxShadow: '0 0 12px rgba(245, 158, 11, 0.15)',
            }}
          >
            <Zap size={14} color="#fbbf24" />
            <span>Deep Scrape (Osam)</span>
          </button>
        </form>

        {/* Live Status Telemetry Ribbon */}
        {inv.raw_query && (
          <div className="target-telemetry-ribbon">
            <div className="telemetry-chip-group">
              <div className="telemetry-chip">
                <span className="telemetry-chip-label">Target:</span>
                <span className="telemetry-chip-value">"{inv.raw_query}"</span>
              </div>
              {inv.normalized_query && inv.normalized_query !== inv.raw_query && (
                <div className="telemetry-chip">
                  <span className="telemetry-chip-label">Vector:</span>
                  <span className="telemetry-chip-value cyan">"{inv.normalized_query}"</span>
                </div>
              )}
            </div>

            <div className="telemetry-chip-group">
              {inv.cache_hit ? (
                <div className="telemetry-chip cache-hit">
                  <span className="telemetry-chip-dot green" />
                  <Zap size={12} />
                  <span>Instant Vault Hit (&lt; 200ms)</span>
                </div>
              ) : (
                <div className="telemetry-chip live-scrape">
                  <span className="telemetry-chip-dot blue" />
                  <Activity size={12} />
                  <span>Live Scrape Completed</span>
                </div>
              )}

              {inv.last_scraped_at && (
                <div className="telemetry-chip timestamp-chip">
                  <Clock size={12} />
                  <span>
                    Indexed: {new Date(inv.last_scraped_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })} ({new Date(inv.last_scraped_at).toLocaleDateString()})
                  </span>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Active Stage Indicator */}
        {loading && (
          <div className="cockpit-progress-container">
            <div className="cockpit-progress-track">
              <div className="cockpit-progress-fill" />
            </div>
            <span className="cockpit-progress-text">
              CURRENT PHASE: {missionStatus || 'ANALYZING THREAT VECTORS & EXTRACTING INTELLIGENCE'}
            </span>
          </div>
        )}
      </div>

      {error && (
        <div
          style={{
            backgroundColor: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.4)',
            color: '#f87171',
            padding: '12px 18px',
            borderRadius: '8px',
            marginBottom: '20px',
            fontSize: '12px',
            fontFamily: 'var(--font-mono)',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <AlertTriangle size={15} color="#ef4444" />
          <span>[PIPELINE ALERT] {error}</span>
        </div>
      )}

      {/* ─── Top Telemetry Metric Cards ─── */}
      <div className="hud-metrics-grid">
        {/* Card 1: News Wire */}
        <div className="hud-metric-card emerald">
          <div className="hud-metric-header">
            <span>PRIMARY WIRE ARTICLES</span>
            <ExternalLink size={13} color="#44f343" />
          </div>
          <div className="hud-metric-val emerald">
            {newsList.length}
          </div>
          <div className="hud-metric-subtext">
            <span>MinHash Deduplicated &amp; Clustered</span>
          </div>
        </div>

        {/* Card 2: Social Discussions */}
        <div className="hud-metric-card amber">
          <div className="hud-metric-header">
            <span>SOCIAL DISCUSSIONS</span>
            <Users size={13} color="#f19d19" />
          </div>
          <div className="hud-metric-val amber">
            {socialList.length}
          </div>
          <div className="hud-metric-subtext">
            <span>Multi-Platform Thread Tracking</span>
          </div>
        </div>

        {/* Card 3: Deep Dorks & Docs */}
        <div className="hud-metric-card cyan">
          <div className="hud-metric-header">
            <span>DEEP DORKS &amp; DOCS</span>
            <Terminal size={13} color="#1f6cc6" />
          </div>
          <div className="hud-metric-val cyan">
            {dorkList.length}
          </div>
          <div className="hud-metric-subtext">
            <span>Autonomous Search Operators</span>
          </div>
        </div>

        {/* Card 4: Thematic Topics */}
        <div className="hud-metric-card purple">
          <div className="hud-metric-header">
            <span>THEMATIC TOPICS</span>
            <Tag size={13} color="#b0d1c6" />
          </div>
          <div className="hud-metric-val purple">
            {thematicClusters.length}
          </div>
          <div className="hud-metric-subtext">
            <span>Cross-Platform Clusters</span>
          </div>
        </div>

        {/* Card 5: Threat / Bot Risk */}
        <div className="hud-metric-card red">
          <div className="hud-metric-header">
            <span>THREAT / BOT RISK</span>
            <Bot size={13} color="#ef4444" />
          </div>
          <div className="hud-metric-val red">
            {sentiment?.suspected_bot_ratio || 0}%
          </div>
          <div className="hud-metric-subtext">
            <span>Toxicity Index: {sentiment?.toxicity_rate || 0}</span>
          </div>
        </div>
      </div>

      {/* ─── Cockpit Segmented HUD Tab Deck ─── */}
      <div className="hud-tabs-deck" ref={deckRef}>
        {/* Animated Smooth Shifting Active Tab Indicator Container */}
        <div
          className={`hud-tab-slider ${hasMountedIndicator ? 'animated' : ''}`}
          style={{
            transform: `translateX(${indicatorStyle.left}px)`,
            width: `${indicatorStyle.width}px`,
            opacity: indicatorStyle.opacity,
          }}
        />

        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              ref={(el) => (tabRefs.current[tab.id] = el)}
              onClick={() => setActiveTab(tab.id)}
              className={`hud-tab-item ${isActive ? 'active' : ''}`}
            >
              <div className="hud-tab-icon-wrapper">
                <Icon size={14} />
              </div>
              <span className="tab-title">{tab.label}</span>
              {tab.count !== null && (
                <span className="hud-tab-badge">
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}

        <Link
          to="/vault"
          className="hud-tab-item db-vault-jump-btn"
          style={{ marginLeft: 'auto', textDecoration: 'none', display: 'inline-flex', alignItems: 'center', gap: '7px' }}
          title="Directly inspect all PostgreSQL tables (Port 5436)"
        >
          <div className="hud-tab-icon-wrapper" style={{ color: '#44f343' }}>
            <Database size={14} />
          </div>
          <span className="tab-title" style={{ color: '#44f343', fontWeight: 700 }}>DB Vault</span>
        </Link>
      </div>

      {/* ─── TAB CONTENT ─── */}
      <div className="hud-tab-pane-anim" key={activeTab}>
        {/* 1. Social Sherlock Intelligence Brief Tab */}
        {activeTab === 'brief' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
          {/* Top Dossier Header Banner */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <Shield size={22} />
              </div>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, fontFamily: 'var(--font-sans)', color: '#fff' }}>
                    {brief.domain === 'TREND_CREATOR_INTELLIGENCE'
                      ? 'Strategic Assessment • Digital Culture & Trend Analysis'
                      : 'Intelligence Assessment • Defense & Security Overview'}
                  </h3>
                  <span
                    style={{
                      fontSize: '9.5px',
                      fontFamily: 'var(--font-sans)',
                      padding: '2px 7px',
                      borderRadius: '4px',
                      backgroundColor: brief.domain === 'TREND_CREATOR_INTELLIGENCE' ? 'rgba(176, 209, 198, 0.15)' : 'rgba(31, 108, 198, 0.15)',
                      color: brief.domain === 'TREND_CREATOR_INTELLIGENCE' ? '#b0d1c6' : '#1f6cc6',
                      border: `1px solid ${brief.domain === 'TREND_CREATOR_INTELLIGENCE' ? 'rgba(176, 209, 198, 0.35)' : 'rgba(31, 108, 198, 0.35)'}`,
                      fontWeight: 700,
                      letterSpacing: '0.4px',
                    }}
                  >
                    {brief.domain === 'TREND_CREATOR_INTELLIGENCE' ? 'CREATOR SECTOR' : 'DEFENSE / OSINT'}
                  </span>
                </div>
                <p style={{ margin: '4px 0 0 0', fontSize: '11.5px', color: '#b0d1c6', fontFamily: 'var(--font-sans)' }}>
                  Target Query: {inv.raw_query || query} | Classification: Official Use Only • Social Sherlock Synthesis
                </p>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
              <span
                style={{
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                  padding: '6px 14px',
                  borderRadius: '6px',
                  backgroundColor:
                    brief.threat_level === 'CRITICAL' || brief.threat_level === 'VIRAL BACKLASH'
                      ? 'rgba(239, 68, 68, 0.15)'
                      : brief.threat_level === 'ELEVATED' || brief.threat_level === 'POLARIZED'
                      ? 'rgba(241, 157, 25, 0.15)'
                      : 'rgba(68, 243, 67, 0.15)',
                  color:
                    brief.threat_level === 'CRITICAL' || brief.threat_level === 'VIRAL BACKLASH'
                      ? '#ef4444'
                      : brief.threat_level === 'ELEVATED' || brief.threat_level === 'POLARIZED'
                      ? '#f19d19'
                      : '#44f343',
                  border: `1px solid ${
                    brief.threat_level === 'CRITICAL' || brief.threat_level === 'VIRAL BACKLASH'
                      ? 'rgba(239, 68, 68, 0.4)'
                      : brief.threat_level === 'ELEVATED' || brief.threat_level === 'POLARIZED'
                      ? 'rgba(241, 157, 25, 0.4)'
                      : 'rgba(68, 243, 67, 0.4)'
                  }`,
                  fontWeight: 800,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  letterSpacing: '0.6px',
                }}
              >
                <AlertTriangle size={13} />
                STATUS: {brief.threat_level || 'MODERATE'}
              </span>
            </div>
          </div>

          {/* Integrated Information Warfare & Bot Telemetry Grid */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))',
              gap: '14px',
              width: '100%',
              boxSizing: 'border-box',
            }}
          >
            {/* Box 1: Bot Ratio */}
            <div
              style={{
                backgroundColor: 'rgba(16, 22, 36, 0.75)',
                border: '1px solid #444444',
                borderRadius: '9px',
                padding: '14px 18px',
                boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
              }}
            >
              <div style={{ fontSize: '10.5px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span>BOT / ASTROTURF RATIO</span>
                <Bot size={14} color="#ef4444" />
              </div>
              <div style={{ fontSize: '20px', fontWeight: 800, color: '#ef4444', marginTop: '6px', fontFamily: 'var(--font-mono)' }}>
                {sentiment?.suspected_bot_ratio || 0}%
              </div>
              <div style={{ marginTop: '8px', height: '4px', backgroundColor: 'rgba(255, 255, 255, 0.08)', borderRadius: '2px', overflow: 'hidden' }}>
                <div style={{ height: '100%', width: `${Math.min(100, (sentiment?.suspected_bot_ratio || 0))}%`, backgroundColor: '#ef4444', boxShadow: '0 0 8px #ef4444' }} />
              </div>
              <div style={{ fontSize: '10px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', marginTop: '6px' }}>
                {sentiment?.suspected_bot_ratio > 15 ? 'ELEVATED INAUTHENTIC' : 'NOMINAL BASELINE'}
              </div>
            </div>

            {/* Box 2: Toxicity */}
            <div
              style={{
                backgroundColor: 'rgba(16, 22, 36, 0.75)',
                border: '1px solid #444444',
                borderRadius: '9px',
                padding: '14px 18px',
                boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
              }}
            >
              <div style={{ fontSize: '10.5px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span>COMMUNITY TOXICITY</span>
                <AlertTriangle size={14} color="#f19d19" />
              </div>
              <div style={{ fontSize: '20px', fontWeight: 800, color: '#f19d19', marginTop: '6px', fontFamily: 'var(--font-mono)' }}>
                {sentiment?.toxicity_rate || 0}
              </div>
              <div style={{ marginTop: '8px', height: '4px', backgroundColor: 'rgba(255, 255, 255, 0.08)', borderRadius: '2px', overflow: 'hidden' }}>
                <div style={{ height: '100%', width: `${Math.min(100, (sentiment?.toxicity_rate || 0) * 100)}%`, backgroundColor: '#f19d19', boxShadow: '0 0 8px #f19d19' }} />
              </div>
              <div style={{ fontSize: '10px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', marginTop: '6px' }}>
                SCALE: 0.0 - 1.0 INDEX
              </div>
            </div>

            {/* Box 3: Copypasta */}
            <div
              style={{
                backgroundColor: 'rgba(16, 22, 36, 0.75)',
                border: '1px solid #444444',
                borderRadius: '9px',
                padding: '14px 18px',
                boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
              }}
            >
              <div style={{ fontSize: '10.5px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span>COPYPASTA REPETITION</span>
                <Share2 size={14} color="#b0d1c6" />
              </div>
              <div style={{ fontSize: '20px', fontWeight: 800, color: '#b0d1c6', marginTop: '6px', fontFamily: 'var(--font-mono)' }}>
                {sentiment?.coordinated_phrases?.length || 0} CLUSTERS
              </div>
              <div style={{ marginTop: '8px', height: '4px', backgroundColor: 'rgba(255, 255, 255, 0.08)', borderRadius: '2px', overflow: 'hidden' }}>
                <div style={{ height: '100%', width: `${Math.min(100, (sentiment?.coordinated_phrases?.length || 0) * 20)}%`, backgroundColor: '#b0d1c6', boxShadow: '0 0 8px #b0d1c6' }} />
              </div>
              <div style={{ fontSize: '10px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', marginTop: '6px' }}>
                COORDINATED AMPLIFICATION
              </div>
            </div>

            {/* Box 4: Sentiment */}
            <div
              style={{
                backgroundColor: 'rgba(16, 22, 36, 0.75)',
                border: '1px solid #444444',
                borderRadius: '9px',
                padding: '14px 18px',
                boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
              }}
            >
              <div style={{ fontSize: '10.5px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span>SENTIMENT SPECTRUM</span>
                <Activity size={14} color="#44f343" />
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '6px' }}>
                <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#44f343', fontWeight: 700 }}>
                  +{sentiment?.sentiment_distribution?.positive || 0}%
                </span>
                <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#b0d1c6' }}>
                  ~{sentiment?.sentiment_distribution?.neutral || 100}%
                </span>
                <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#ef4444', fontWeight: 700 }}>
                  -{sentiment?.sentiment_distribution?.negative || 0}%
                </span>
              </div>
              <div style={{ height: '4px', backgroundColor: '#1e2433', borderRadius: '2px', overflow: 'hidden', marginTop: '8px', display: 'flex' }}>
                <div style={{ height: '100%', width: `${sentiment?.sentiment_distribution?.positive || 0}%`, backgroundColor: '#44f343' }} />
                <div style={{ height: '100%', width: `${sentiment?.sentiment_distribution?.neutral || 100}%`, backgroundColor: '#444444' }} />
                <div style={{ height: '100%', width: `${sentiment?.sentiment_distribution?.negative || 0}%`, backgroundColor: '#ef4444' }} />
              </div>
              <div style={{ fontSize: '10px', color: '#b0d1c6', fontFamily: 'var(--font-mono)', marginTop: '6px' }}>
                NET POLARITY BALANCE
              </div>
            </div>
          </div>

          {/* Dossier Report Frame */}
          <div className="hud-dossier-frame">
            <div className="hud-dossier-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <div className="dossier-header-icon-pill">
                  <FileText size={15} />
                </div>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <h3 className="dossier-header-title">Executive Intelligence Synthesis</h3>
                    <span className="dossier-classification-tag">Declassified • Level 3</span>
                  </div>
                  <p className="dossier-header-sub">Official Intelligence Dossier &amp; Multi-Source OSINT Assessment</p>
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                <span className="dossier-word-count">
                  {brief.report_markdown ? brief.report_markdown.split(/\s+/).length : 0} WORDS
                </span>

                <button
                  onClick={downloadDossierAsPDF}
                  className="dossier-action-btn pdf-btn"
                  title="Download executive intelligence report as publication-ready PDF"
                >
                  <Download size={13} />
                  <span>DOWNLOAD PDF</span>
                </button>

                <button
                  onClick={downloadDossierAsMarkdown}
                  className="dossier-action-btn"
                  title="Export raw Markdown report"
                >
                  <FileText size={13} />
                  <span>EXPORT .MD</span>
                </button>

                <button
                  onClick={() => copyBriefToClipboard(brief.report_markdown)}
                  className={`dossier-action-btn ${copiedBrief ? 'copied' : ''}`}
                  title="Copy intelligence brief to clipboard"
                >
                  {copiedBrief ? <Check size={13} /> : <Copy size={13} />}
                  <span>{copiedBrief ? 'COPIED' : 'COPY'}</span>
                </button>
              </div>
            </div>

            <div className="hud-dossier-body dossier-content">
              {brief.report_markdown || 'No intelligence brief generated yet. Execute a mission to populate synthesis.'}
            </div>
          </div>
        </div>
      )}

      {/* 2. TOPIC-WISE INTEL Tab */}
      {activeTab === 'topics' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
          {/* Header Banner */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <Tag size={22} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                  THEMATIC TOPIC-WISE INTELLIGENCE AGGREGATOR
                </h3>
                <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
                  Cross-Platform Evidence Synthesized into Core Thematic Pillars ({thematicClusters.length} Active Clusters)
                </p>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '8px' }}>
              <span
                style={{
                  backgroundColor: 'rgba(31, 108, 198, 0.12)',
                  border: '1px solid rgba(31, 108, 198, 0.35)',
                  color: '#1f6cc6',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                  letterSpacing: '0.5px',
                }}
              >
                {newsList.length + socialList.length + dorkList.length} TOTAL EVIDENCE POINTS
              </span>
            </div>
          </div>

          {/* Topic Filter Pills */}
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '8px',
              backgroundColor: 'rgba(11, 15, 25, 0.75)',
              padding: '12px 16px',
              borderRadius: '9px',
              border: '1px solid #444444',
              userSelect: 'none',
            }}
          >
            <button
              onClick={() => setSelectedTopicId('ALL')}
              style={{
                backgroundColor: selectedTopicId === 'ALL' ? 'rgba(31, 108, 198, 0.2)' : 'rgba(17, 24, 39, 0.6)',
                border: selectedTopicId === 'ALL' ? '1px solid #1f6cc6' : '1px solid #444444',
                color: selectedTopicId === 'ALL' ? '#1f6cc6' : '#b0d1c6',
                borderRadius: '6px',
                padding: '7px 14px',
                fontSize: '11px',
                fontFamily: 'var(--font-mono)',
                fontWeight: 700,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                transition: 'all 0.15s',
              }}
            >
              <span>ALL TOPICS</span>
              <span
                style={{
                  backgroundColor: selectedTopicId === 'ALL' ? 'rgba(31, 108, 198, 0.3)' : 'rgba(255, 255, 255, 0.08)',
                  padding: '1px 6px',
                  borderRadius: '10px',
                  fontSize: '10px',
                }}
              >
                {thematicClusters.length}
              </span>
            </button>

            {thematicClusters.map((cluster) => {
              const isSel = selectedTopicId === cluster.cluster_id;
              const accentColor = cluster.badge_color || '#1f6cc6';
              return (
                <button
                  key={cluster.cluster_id}
                  onClick={() => setSelectedTopicId(cluster.cluster_id)}
                  style={{
                    backgroundColor: isSel ? `${accentColor}22` : 'rgba(17, 24, 39, 0.6)',
                    border: isSel ? `1px solid ${accentColor}` : '1px solid #444444',
                    color: isSel ? accentColor : '#b0d1c6',
                    borderRadius: '6px',
                    padding: '7px 14px',
                    fontSize: '11px',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 600,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    transition: 'all 0.15s',
                  }}
                >
                  <span
                    style={{
                      width: '7px',
                      height: '7px',
                      borderRadius: '50%',
                      backgroundColor: accentColor,
                      boxShadow: isSel ? `0 0 6px ${accentColor}` : 'none',
                    }}
                  />
                  <span>{cluster.topic_title}</span>
                  <span
                    style={{
                      backgroundColor: 'rgba(255, 255, 255, 0.08)',
                      color: isSel ? accentColor : '#b0d1c6',
                      padding: '1px 6px',
                      borderRadius: '10px',
                      fontSize: '10px',
                    }}
                  >
                    {cluster.items_count || 0}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Render Cluster Cards */}
          {thematicClusters.length === 0 ? (
            <div
              style={{
                backgroundColor: 'rgba(16, 22, 36, 0.6)',
                border: '1px dashed rgba(31, 108, 198, 0.3)',
                borderRadius: '10px',
                padding: '50px 20px',
                textAlign: 'center',
                color: '#b0d1c6',
                fontFamily: 'var(--font-mono)',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: '12px',
              }}
            >
              <Tag size={32} color="#b0d1c6" />
              <div style={{ fontSize: '13px', color: '#b0d1c6' }}>
                [AWAITING CLUSTER SYNTHESIS]
              </div>
              <div style={{ fontSize: '11px' }}>
                Run or refresh investigation to generate dynamic cross-platform thematic clusters.
              </div>
            </div>
          ) : (
            thematicClusters
              .filter((c) => selectedTopicId === 'ALL' || selectedTopicId === c.cluster_id)
              .map((cluster, idx) => {
                const accentColor = cluster.badge_color || '#1f6cc6';
                const dist = cluster.sentiment_distribution || { positive: 50, neutral: 40, negative: 10 };
                const associatedNews = cluster.associated_news || [];
                const associatedSocial = cluster.associated_social || [];
                const associatedDorks = cluster.associated_dorks || [];

                return (
                  <div
                    key={cluster.cluster_id || idx}
                    style={{
                      backgroundColor: 'linear-gradient(180deg, rgba(16, 22, 36, 0.85) 0%, rgba(10, 14, 24, 0.92) 100%)',
                      border: '1px solid #444444',
                      borderRadius: '10px',
                      padding: '22px 26px',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '18px',
                      boxShadow: '0 4px 20px rgba(0,0,0,0.4)',
                    }}
                  >
                    {/* Cluster Header */}
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '14px' }}>
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                          <span
                            style={{
                              fontSize: '10px',
                              fontFamily: 'var(--font-mono)',
                              fontWeight: 800,
                              color: accentColor,
                              backgroundColor: `${accentColor}18`,
                              border: `1px solid ${accentColor}44`,
                              padding: '2px 7px',
                              borderRadius: '4px',
                            }}
                          >
                            TOPIC // 0{idx + 1}
                          </span>
                          <span
                            style={{
                              fontSize: '10px',
                              fontFamily: 'var(--font-mono)',
                              color: '#b0d1c6',
                              backgroundColor: 'rgba(255, 255, 255, 0.08)',
                              padding: '2px 7px',
                              borderRadius: '4px',
                            }}
                          >
                            {cluster.category_tag || 'THEMATIC INTEL'}
                          </span>
                          <span
                            style={{
                              fontSize: '10px',
                              fontFamily: 'var(--font-mono)',
                              fontWeight: 700,
                              color: cluster.threat_level === 'CRITICAL' ? '#ef4444' : cluster.threat_level === 'ELEVATED' ? '#f19d19' : '#44f343',
                              backgroundColor: cluster.threat_level === 'CRITICAL' ? 'rgba(239, 68, 68, 0.15)' : cluster.threat_level === 'ELEVATED' ? 'rgba(241, 157, 25, 0.15)' : 'rgba(68, 243, 67, 0.15)',
                              border: `1px solid ${cluster.threat_level === 'CRITICAL' ? 'rgba(239, 68, 68, 0.4)' : cluster.threat_level === 'ELEVATED' ? 'rgba(241, 157, 25, 0.4)' : 'rgba(68, 243, 67, 0.4)'}`,
                              padding: '2px 7px',
                              borderRadius: '4px',
                            }}
                          >
                            THREAT: {cluster.threat_level || 'STANDARD'}
                          </span>
                        </div>
                        <h2 style={{ margin: 0, fontSize: '18px', fontWeight: 800, color: '#fff', letterSpacing: '0.5px' }}>
                          {cluster.topic_title}
                        </h2>
                      </div>

                      {/* Cluster Sentiment Mini-Bar */}
                      <div
                        style={{
                          backgroundColor: '#07090e',
                          border: '1px solid #444444',
                          borderRadius: '7px',
                          padding: '8px 14px',
                          minWidth: '200px',
                          fontFamily: 'var(--font-mono)',
                          fontSize: '10px',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '5px' }}>
                          <span style={{ color: '#b0d1c6' }}>SENTIMENT TRAJECTORY</span>
                          <span style={{ color: accentColor, fontWeight: 700 }}>
                            {dist.positive > dist.negative ? 'POSITIVE BIAS' : dist.negative > 30 ? 'NEGATIVE POLARITY' : 'BALANCED'}
                          </span>
                        </div>
                        <div style={{ display: 'flex', height: '6px', borderRadius: '3px', overflow: 'hidden', gap: '2px' }}>
                          <div style={{ width: `${dist.positive}%`, backgroundColor: '#44f343' }} title={`Positive: ${dist.positive}%`} />
                          <div style={{ width: `${dist.neutral}%`, backgroundColor: '#444444' }} title={`Neutral: ${dist.neutral}%`} />
                          <div style={{ width: `${dist.negative}%`, backgroundColor: '#ef4444' }} title={`Negative: ${dist.negative}%`} />
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', color: '#b0d1c6', fontSize: '9px', marginTop: '5px' }}>
                          <span>POS {dist.positive}%</span>
                          <span>NEU {dist.neutral}%</span>
                          <span>NEG {dist.negative}%</span>
                        </div>
                      </div>
                    </div>

                    {/* Thematic Summary Block */}
                    <div
                      style={{
                        backgroundColor: '#070a10',
                        border: '1px solid #444444',
                        borderRadius: '8px',
                        padding: '16px 20px',
                        color: '#cbd5e1',
                        fontSize: '13px',
                        lineHeight: '1.65',
                      }}
                    >
                      <div style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: accentColor, fontWeight: 700, marginBottom: '6px' }}>
                        EXECUTIVE THEMATIC SYNTHESIS:
                      </div>
                      {cluster.summary}
                    </div>

                    {/* Cross-Platform Evidence Sub-Deck */}
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                      <div style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#b0d1c6', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <Database size={13} color={accentColor} />
                        <span>CROSS-PLATFORM EVIDENCE SUB-DECK ({associatedNews.length + associatedSocial.length + associatedDorks.length} RELEVANT ITEMS)</span>
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 280px), 1fr))', gap: '14px', width: '100%', boxSizing: 'border-box' }}>
                        {/* News Wire Deck */}
                        {associatedNews.length > 0 && (
                          <div
                            style={{
                              backgroundColor: 'rgba(10, 14, 24, 0.9)',
                              border: '1px solid rgba(68, 243, 67, 0.25)',
                              borderRadius: '8px',
                              padding: '14px 16px',
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#44f343', fontWeight: 700 }}>
                              <span>PRESS &amp; WIRE CABLES</span>
                              <span style={{ backgroundColor: 'rgba(68, 243, 67, 0.15)', padding: '1px 6px', borderRadius: '4px' }}>{associatedNews.length}</span>
                            </div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                              {associatedNews.slice(0, 4).map((art, aIdx) => (
                                <div key={aIdx} style={{ fontSize: '12px', borderBottom: aIdx < 3 ? '1px solid rgba(255, 255, 255, 0.05)' : 'none', paddingBottom: '8px' }}>
                                  <a
                                    href={art.url}
                                    target="_blank"
                                    rel="noreferrer"
                                    style={{ color: '#e2e8f0', textDecoration: 'none', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '5px' }}
                                    onMouseEnter={(e) => (e.currentTarget.style.color = '#1f6cc6')}
                                    onMouseLeave={(e) => (e.currentTarget.style.color = '#e2e8f0')}
                                  >
                                    <span>{art.title}</span>
                                    <ExternalLink size={11} color="#b0d1c6" />
                                  </a>
                                  <div style={{ display: 'flex', gap: '8px', fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#b0d1c6', marginTop: '4px' }}>
                                    <span>{art.publisher_domain || 'News Wire'}</span>
                                    {art.threat_score > 0 && <span style={{ color: '#f19d19' }}>THREAT: {art.threat_score}</span>}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Social Intercepts Deck */}
                        {associatedSocial.length > 0 && (
                          <div
                            style={{
                              backgroundColor: 'rgba(10, 14, 24, 0.9)',
                              border: '1px solid rgba(241, 157, 25, 0.25)',
                              borderRadius: '8px',
                              padding: '14px 16px',
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#f19d19', fontWeight: 700 }}>
                              <span>SOCIAL MEDIA INTERCEPTS</span>
                              <span style={{ backgroundColor: 'rgba(241, 157, 25, 0.15)', padding: '1px 6px', borderRadius: '4px' }}>{associatedSocial.length}</span>
                            </div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                              {associatedSocial.slice(0, 4).map((post, sIdx) => {
                                const directUrl = getPostDirectUrl(post);
                                return (
                                  <div key={sIdx} style={{ fontSize: '12px', borderBottom: sIdx < 3 ? '1px solid rgba(255, 255, 255, 0.05)' : 'none', paddingBottom: '8px' }}>
                                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '3px' }}>
                                      <a
                                        href={getPlatformProfileUrl(post.platform, post.author_handle)}
                                        target="_blank"
                                        rel="noreferrer"
                                        style={{ color: '#1f6cc6', fontFamily: 'var(--font-mono)', fontSize: '11px', textDecoration: 'none', display: 'inline-flex', alignItems: 'center', gap: '3px' }}
                                      >
                                        @{post.author_handle}
                                        <ExternalLink size={9} />
                                      </a>
                                      {directUrl !== '#' && (
                                        <a href={directUrl} target="_blank" rel="noreferrer" style={{ color: '#b0d1c6', fontSize: '10px', fontFamily: 'var(--font-mono)', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '3px' }}>
                                          POST <ExternalLink size={9} />
                                        </a>
                                      )}
                                    </div>
                                    <div style={{ color: '#94a3b8', fontSize: '11.5px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                      {post.content_text}
                                    </div>
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        )}

                        {/* Deep Dork Artifacts Deck */}
                        {associatedDorks.length > 0 && (
                          <div
                            style={{
                              backgroundColor: 'rgba(10, 14, 24, 0.9)',
                              border: '1px solid rgba(31, 108, 198, 0.3)',
                              borderRadius: '8px',
                              padding: '14px 16px',
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#1f6cc6', fontWeight: 700 }}>
                              <span>DEEP WEB &amp; DORK RECORDS</span>
                              <span style={{ backgroundColor: 'rgba(31, 108, 198, 0.15)', padding: '1px 6px', borderRadius: '4px' }}>{associatedDorks.length}</span>
                            </div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                              {associatedDorks.slice(0, 4).map((doc, dIdx) => (
                                <div key={dIdx} style={{ fontSize: '12px', borderBottom: dIdx < 3 ? '1px solid rgba(255, 255, 255, 0.05)' : 'none', paddingBottom: '8px' }}>
                                  <a
                                    href={doc.url}
                                    target="_blank"
                                    rel="noreferrer"
                                    style={{ color: '#e2e8f0', textDecoration: 'none', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '5px' }}
                                    onMouseEnter={(e) => (e.currentTarget.style.color = '#1f6cc6')}
                                    onMouseLeave={(e) => (e.currentTarget.style.color = '#e2e8f0')}
                                  >
                                    <span style={{ fontSize: '9px', padding: '1px 4px', borderRadius: '2px', backgroundColor: 'rgba(239, 68, 68, 0.15)', color: '#ef4444', fontFamily: 'var(--font-mono)' }}>
                                      {doc.file_type || 'DOC'}
                                    </span>
                                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{doc.title}</span>
                                    <ExternalLink size={10} color="#b0d1c6" />
                                  </a>
                                  <div style={{ color: '#b0d1c6', fontSize: '10px', fontFamily: 'var(--font-mono)', marginTop: '3px' }}>
                                    {doc.domain}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
          )}
        </div>
      )}

      {/* 3. DEEP ARTIFACTS & DORKS Tab */}
      {activeTab === 'dorks' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
          {/* Header Console Banner */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <Terminal size={22} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                  AUTONOMOUS GOOGLE DORKING &amp; DEEP ARTIFACT ENGINE
                </h3>
                <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>
                  Target-Adapted Search Operators via Cloudflare WARP Egress &amp; Multi-Engine Anti-Bot Sniffer
                </p>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '8px' }}>
              <span
                style={{
                  backgroundColor: 'rgba(68, 243, 67, 0.12)',
                  border: '1px solid rgba(68, 243, 67, 0.35)',
                  color: '#44f343',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                }}
              >
                <Radio size={12} /> WARP TUNNEL ACTIVE
              </span>
              <span
                style={{
                  backgroundColor: 'rgba(31, 108, 198, 0.12)',
                  border: '1px solid rgba(31, 108, 198, 0.35)',
                  color: '#1f6cc6',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                }}
              >
                {dorkList.length} ARTIFACTS DISCOVERED
              </span>
            </div>
          </div>

          {/* Formulated Dork Query Terminal */}
          <div className="hud-terminal-box">
            <div className="hud-terminal-titlebar">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <div className="hud-terminal-dots">
                  <span className="hud-terminal-dot red" />
                  <span className="hud-terminal-dot yellow" />
                  <span className="hud-terminal-dot green" />
                </div>
                <span style={{ fontSize: '11px', color: '#1f6cc6', fontWeight: 700, marginLeft: '6px' }}>
                  sherlock@vault-core:~# formulated-dorks
                </span>
              </div>
              <span style={{ fontSize: '10px', color: '#b0d1c6' }}>STATUS: EXECUTED &amp; HARVESTED</span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              {dorkQueries.map((dq, idx) => (
                <div
                  key={idx}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    backgroundColor: 'rgba(15, 23, 42, 0.6)',
                    padding: '8px 12px',
                    borderRadius: '5px',
                    border: '1px solid #444444',
                    fontSize: '12px',
                  }}
                >
                  <span style={{ color: '#44f343' }}>
                    <span style={{ color: '#1f6cc6', marginRight: '8px', fontWeight: 700 }}>&gt;</span>
                    {dq}
                  </span>
                  <span
                    style={{
                      fontSize: '9px',
                      backgroundColor: 'rgba(68, 243, 67, 0.15)',
                      color: '#44f343',
                      border: '1px solid rgba(68, 243, 67, 0.35)',
                      padding: '1px 6px',
                      borderRadius: '3px',
                      fontWeight: 700,
                    }}
                  >
                    SNIFFED
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Artifacts Feed */}
          {dorkList.length === 0 ? (
            <div
              style={{
                backgroundColor: 'rgba(16, 22, 36, 0.6)',
                border: '1px dashed rgba(31, 108, 198, 0.3)',
                borderRadius: '10px',
                padding: '50px 20px',
                textAlign: 'center',
                color: '#b0d1c6',
                fontFamily: 'var(--font-mono)',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: '12px',
              }}
            >
              <Terminal size={32} color="#b0d1c6" />
              <div style={{ fontSize: '13px', color: '#b0d1c6' }}>
                [NO DEEP ARTIFACTS HARVESTED YET]
              </div>
              <div style={{ fontSize: '11px' }}>
                Trigger a new investigation or force rescan to run targeted Google dorking operators.
              </div>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))', gap: '16px', width: '100%', boxSizing: 'border-box' }}>
              {dorkList.map((art, idx) => {
                const isPdf = (art.file_type || '').toLowerCase().includes('pdf') || (art.url || '').toLowerCase().endsWith('.pdf');
                const isGov = (art.file_type || '').includes('GOV') || (art.domain || '').includes('.gov') || (art.domain || '').includes('.nic.in');
                const isLegal = (art.file_type || '').includes('LEGAL') || (art.domain || '').includes('court') || (art.domain || '').includes('judiciary');

                let typeColor = '#1f6cc6';
                let typeLabel = art.file_type || 'DOCUMENT';
                if (isPdf) {
                  typeColor = '#ef4444';
                  typeLabel = 'PDF DOCUMENT';
                } else if (isGov) {
                  typeColor = '#44f343';
                  typeLabel = 'GOV / NIC RECORD';
                } else if (isLegal) {
                  typeColor = '#f19d19';
                  typeLabel = 'LEGAL / COURT DOCKET';
                }

                return (
                  <div
                    key={idx}
                    style={{
                      backgroundColor: 'linear-gradient(180deg, rgba(16, 22, 36, 0.85) 0%, rgba(10, 14, 24, 0.92) 100%)',
                      border: '1px solid #444444',
                      borderRadius: '10px',
                      padding: '18px 20px',
                      display: 'flex',
                      flexDirection: 'column',
                      justifyContent: 'space-between',
                      gap: '14px',
                      boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
                    }}
                  >
                    <div>
                      {/* Top Badges */}
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                        <span
                          style={{
                            fontSize: '9.5px',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 800,
                            backgroundColor: `${typeColor}18`,
                            color: typeColor,
                            border: `1px solid ${typeColor}55`,
                            padding: '2px 7px',
                            borderRadius: '4px',
                          }}
                        >
                          {typeLabel}
                        </span>

                        <span
                          style={{
                            fontSize: '10px',
                            fontFamily: 'var(--font-mono)',
                            color: '#b0d1c6',
                            backgroundColor: '#07090e',
                            border: '1px solid #444444',
                            padding: '2px 8px',
                            borderRadius: '4px',
                          }}
                        >
                          {art.domain || 'DEEP ARCHIVE'}
                        </span>
                      </div>

                      {/* Title */}
                      <a
                        href={art.url}
                        target="_blank"
                        rel="noreferrer"
                        style={{
                          fontSize: '14px',
                          fontWeight: 700,
                          color: '#fff',
                          textDecoration: 'none',
                          lineHeight: '1.4',
                          display: 'block',
                          marginBottom: '8px',
                        }}
                        onMouseEnter={(e) => (e.currentTarget.style.color = '#1f6cc6')}
                        onMouseLeave={(e) => (e.currentTarget.style.color = '#fff')}
                      >
                        {art.title}
                      </a>

                      {/* Snippet */}
                      <div
                        style={{
                          backgroundColor: '#07090e',
                          border: '1px solid #444444',
                          borderRadius: '6px',
                          padding: '10px 14px',
                          color: '#b0d1c6',
                          fontSize: '11.5px',
                          lineHeight: '1.55',
                          fontFamily: 'var(--font-mono)',
                        }}
                      >
                        {art.snippet || 'No plain-text excerpt sniffed.'}
                      </div>
                    </div>

                    {/* Footer Actions */}
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        paddingTop: '10px',
                        borderTop: '1px solid #444444',
                        fontSize: '11px',
                        fontFamily: 'var(--font-mono)',
                      }}
                    >
                      <span style={{ color: '#b0d1c6', fontSize: '10px' }}>
                        SNIFFED: {art.scraped_at ? new Date(art.scraped_at).toLocaleTimeString() : 'RECENT'}
                      </span>

                      <div style={{ display: 'flex', gap: '8px' }}>
                        <button
                          onClick={() => {
                            navigator.clipboard.writeText(art.url);
                            setCopiedUrl(art.url);
                            setTimeout(() => setCopiedUrl(null), 2000);
                          }}
                          style={{
                            backgroundColor: 'rgba(255, 255, 255, 0.06)',
                            border: '1px solid #444444',
                            color: copiedUrl === art.url ? '#44f343' : '#b0d1c6',
                            padding: '4px 8px',
                            borderRadius: '4px',
                            fontSize: '10px',
                            cursor: 'pointer',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '4px',
                          }}
                        >
                          {copiedUrl === art.url ? <Check size={11} /> : <Copy size={11} />}
                          <span>{copiedUrl === art.url ? 'COPIED' : 'COPY'}</span>
                        </button>

                        <a
                          href={art.url}
                          target="_blank"
                          rel="noreferrer"
                          style={{
                            backgroundColor: `${typeColor}22`,
                            border: `1px solid ${typeColor}55`,
                            color: typeColor,
                            padding: '4px 10px',
                            borderRadius: '4px',
                            fontSize: '10px',
                            fontWeight: 700,
                            textDecoration: 'none',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '4px',
                          }}
                        >
                          OPEN DOCUMENT <ExternalLink size={10} />
                        </a>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* 4. TEMPORAL DYNAMICS & VELOCITY Tab */}
      {activeTab === 'temporal' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
          {/* Narrative Trajectory Synthesis Card */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <Activity size={22} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                  CHRONOLOGICAL TRAJECTORY &amp; NARRATIVE VELOCITY
                </h3>
                <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>
                  Propagation Timeline, Velocity Spikes, and Chronological State Shifts
                </p>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '12px', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
              <span
                style={{
                  backgroundColor: 'rgba(31, 108, 198, 0.15)',
                  border: '1px solid rgba(31, 108, 198, 0.4)',
                  color: '#1f6cc6',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontWeight: 700,
                }}
              >
                PEAK VELOCITY: {temporal?.velocity_metrics?.peak_comment_velocity || 0} / window
              </span>
              <span
                style={{
                  backgroundColor: 'rgba(68, 243, 67, 0.15)',
                  border: '1px solid rgba(68, 243, 67, 0.4)',
                  color: '#44f343',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontWeight: 700,
                }}
              >
                SPREAD SPAN: {temporal?.velocity_metrics?.spread_duration_hours || 0} hrs
              </span>
            </div>
          </div>

          {/* Narrative Synthesis Card */}
          <div
            style={{
              backgroundColor: 'rgba(16, 22, 36, 0.75)',
              border: '1px solid #444444',
              borderRadius: '10px',
              padding: '20px 24px',
              boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
            }}
          >
            <div style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#1f6cc6', fontWeight: 700, marginBottom: '8px', display: 'flex', alignItems: 'center', gap: '6px' }}>
              <TrendingUp size={13} />
              <span>PROPAGATION TRAJECTORY SYNTHESIS:</span>
            </div>
            <div
              style={{
                backgroundColor: '#070a10',
                border: '1px solid #444444',
                borderRadius: '8px',
                padding: '16px 20px',
                fontSize: '13px',
                lineHeight: '1.7',
                color: '#cbd5e1',
                whiteSpace: 'pre-line',
              }}
            >
              {temporal?.narrative_synthesis || (
                `Observation of ${newsList.length} press articles and ${socialList.length} community threads indicates chronological progression from formal news releases to active discussion forum debate with a total spread duration of ${temporal?.velocity_metrics?.spread_duration_hours || 0} hours.`
              )}
            </div>
          </div>

          {/* Operational Trajectory Phases */}
          {temporal?.trajectory_phases && temporal.trajectory_phases.length > 0 && (
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))',
                gap: '14px',
                width: '100%',
                boxSizing: 'border-box',
              }}
            >
              {temporal.trajectory_phases.map((p, idx) => (
                <div
                  key={idx}
                  style={{
                    backgroundColor: 'linear-gradient(180deg, rgba(16, 22, 36, 0.85) 0%, rgba(10, 14, 24, 0.92) 100%)',
                    border: '1px solid #444444',
                    borderRadius: '10px',
                    padding: '16px 18px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '8px',
                    boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span
                      style={{
                        backgroundColor: idx === 0 ? 'rgba(31, 108, 198, 0.2)' : idx === 1 ? 'rgba(176, 209, 198, 0.2)' : idx === 2 ? 'rgba(241, 157, 25, 0.2)' : 'rgba(68, 243, 67, 0.2)',
                        color: idx === 0 ? '#1f6cc6' : idx === 1 ? '#b0d1c6' : idx === 2 ? '#f19d19' : '#44f343',
                        fontSize: '9.5px',
                        fontFamily: 'var(--font-mono)',
                        padding: '2px 7px',
                        borderRadius: '4px',
                        fontWeight: 700,
                      }}
                    >
                      {p.phase_id || `PHASE-${idx + 1}`}
                    </span>
                    <span style={{ fontSize: '10px', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
                      {p.event_count} Events
                    </span>
                  </div>

                  <h4 style={{ margin: 0, fontSize: '13px', fontWeight: 700, color: '#fff' }}>
                    {p.name}
                  </h4>

                  <div style={{ fontSize: '10px', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
                    {p.time_window}
                  </div>

                  <p style={{ margin: 0, fontSize: '11.5px', color: '#94a3b8', lineHeight: '1.45' }}>
                    {p.summary}
                  </p>
                </div>
              ))}
            </div>
          )}

          {/* Chronological Event Log Stream */}
          <div
            style={{
              backgroundColor: 'rgba(16, 22, 36, 0.75)',
              border: '1px solid #444444',
              borderRadius: '12px',
              padding: '20px 24px',
              boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
              width: '100%',
              maxWidth: '100%',
              boxSizing: 'border-box',
              minWidth: 0,
              overflow: 'hidden',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '8px' }}>
              <h4 style={{ margin: 0, fontSize: '13.5px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                CHRONOLOGICAL EVENT LOG &amp; VERIFICATION STREAM
              </h4>
              <span style={{ fontSize: '11px', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
                Sorted by Observation Sequence
              </span>
            </div>

            <div className="hud-timeline-stream">
              {(temporal?.chronological_events && temporal.chronological_events.length > 0) ? (
                temporal.chronological_events.map((ev, i) => {
                  const cleanedSnippet = cleanSnippet(ev.snippet);
                  const cleanedTitle = cleanSnippet(ev.title);
                  return (
                    <div key={ev.id || i} className="hud-timeline-item">
                      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '16px', minWidth: 0, width: '100%' }}>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', flex: 1, minWidth: 0, overflow: 'hidden' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', minWidth: 0 }}>
                            <span
                              style={{
                                fontSize: '9.5px',
                                fontFamily: 'var(--font-mono)',
                                padding: '2px 7px',
                                borderRadius: '4px',
                                backgroundColor: ev.event_type === 'NEWS' ? 'rgba(68, 243, 67, 0.15)' : 'rgba(241, 157, 25, 0.15)',
                                color: ev.event_type === 'NEWS' ? '#44f343' : '#f19d19',
                                fontWeight: 700,
                              }}
                            >
                              {ev.badge || ev.event_type}
                            </span>
                            <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#b0d1c6' }}>
                              {ev.timestamp}
                            </span>
                            <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#1f6cc6' }}>
                              {ev.author}
                            </span>
                          </div>

                          <div style={{ fontSize: '13.5px', fontWeight: 600, color: '#f1f5f9', wordBreak: 'break-word', overflowWrap: 'anywhere', minWidth: 0 }}>
                            {cleanedTitle}
                          </div>

                          {cleanedSnippet && !cleanedSnippet.startsWith('http') && (
                            <div style={{ fontSize: '11.5px', color: '#94a3b8', lineHeight: '1.45', marginTop: '2px', wordBreak: 'break-word', overflowWrap: 'anywhere', minWidth: 0 }}>
                              {cleanedSnippet}
                            </div>
                          )}
                        </div>

                        {ev.url && (
                          <a
                            href={ev.url}
                            target="_blank"
                            rel="noreferrer"
                            style={{
                              backgroundColor: 'rgba(31, 108, 198, 0.15)',
                              border: '1px solid rgba(31, 108, 198, 0.4)',
                              padding: '6px 12px',
                              borderRadius: '6px',
                              color: '#1f6cc6',
                              fontSize: '10.5px',
                              fontFamily: 'var(--font-mono)',
                              fontWeight: 700,
                              textDecoration: 'none',
                              display: 'flex',
                              alignItems: 'center',
                              gap: '5px',
                              whiteSpace: 'nowrap',
                              flexShrink: 0,
                            }}
                          >
                            VERIFY <ExternalLink size={11} />
                          </a>
                        )}
                      </div>
                    </div>
                  );
                })
              ) : (
                /* Fallback if chronological events not yet populated */
                newsList.concat(socialList).slice(0, 10).map((item, i) => (
                  <div key={i} className="hud-timeline-item">
                    <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '14px', minWidth: 0, width: '100%' }}>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', flex: 1, minWidth: 0, overflow: 'hidden' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', minWidth: 0 }}>
                          <span style={{ fontSize: '9.5px', fontFamily: 'var(--font-mono)', color: '#44f343', fontWeight: 700 }}>
                            {item.publisher_domain || item.platform?.toUpperCase() || 'WIRE'}
                          </span>
                          <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#b0d1c6' }}>
                            {item.published_at ? new Date(item.published_at).toUTCString() : (item.posted_at ? new Date(item.posted_at).toUTCString() : 'RECORDED')}
                          </span>
                        </div>
                        <div style={{ fontSize: '13px', color: '#e2e8f0', wordBreak: 'break-word', overflowWrap: 'anywhere', minWidth: 0 }}>
                          {cleanSnippet(item.title || item.content_text?.slice(0, 140))}
                        </div>
                      </div>
                      {(item.url || item.post_url) && (
                        <a
                          href={item.url || item.post_url}
                          target="_blank"
                          rel="noreferrer"
                          style={{ color: '#1f6cc6', display: 'flex', alignItems: 'center', gap: '4px', fontSize: '11px', flexShrink: 0 }}
                        >
                          <ExternalLink size={13} />
                        </a>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* 5. KNOWLEDGE GRAPH Tab */}
      {activeTab === 'graph' && (
        <div style={{ display: 'grid', gridTemplateColumns: selectedNode ? 'minmax(0, 3fr) minmax(0, 1fr)' : 'minmax(0, 1fr)', gap: '16px', width: '100%', boxSizing: 'border-box' }}>
          <div
            style={{
              backgroundColor: 'rgba(16, 22, 36, 0.75)',
              border: '1px solid rgba(255, 255, 255, 0.08)',
              borderRadius: '12px',
              padding: '18px',
              boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px', flexWrap: 'wrap', gap: '10px' }}>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, fontFamily: 'var(--font-sans)', color: '#f8fafc' }}>
                  Entity &amp; Target Intelligence Graph
                </h3>
                <p style={{ margin: '3px 0 0 0', fontSize: '12px', color: '#94a3b8', fontFamily: 'var(--font-sans)' }}>
                  Interactive dynamic network with kinetic inertia, elastic clustering &amp; relational discovery
                </p>
              </div>
              <div style={{ display: 'flex', gap: '12px', fontSize: '11px', fontFamily: 'var(--font-sans)', fontWeight: 500 }}>
                <span style={{ color: '#ef4444' }}>● Target</span>
                <span style={{ color: '#1f6cc6' }}>● Entity</span>
                <span style={{ color: '#44f343' }}>● Article</span>
                <span style={{ color: '#b0d1c6' }}>● Publisher</span>
                <span style={{ color: '#f19d19' }}>● Post</span>
                <span style={{ color: '#b0d1c6' }}>● Author</span>
              </div>
            </div>

            <CytoscapeGraph graphData={graph} onNodeClick={setSelectedNode} />
          </div>

          {selectedNode && (
            <div
              style={{
                backgroundColor: 'rgba(16, 22, 36, 0.85)',
                border: '1px solid #1f6cc6',
                borderRadius: '12px',
                padding: '18px',
                fontFamily: 'var(--font-mono)',
                fontSize: '11px',
                boxShadow: '0 6px 24px rgba(0,0,0,0.5)',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <span style={{ color: '#1f6cc6', fontWeight: 700 }}>NODE TELEMETRY</span>
                <button
                  onClick={() => setSelectedNode(null)}
                  style={{ background: 'none', border: 'none', color: '#b0d1c6', cursor: 'pointer', fontSize: '14px' }}
                >
                  ✕
                </button>
              </div>

              <div style={{ marginBottom: '10px' }}>
                <div style={{ color: '#b0d1c6' }}>LABEL:</div>
                <div style={{ color: '#fff', fontSize: '12px', fontWeight: 600, marginTop: '2px' }}>{selectedNode.label}</div>
              </div>

              <div style={{ marginBottom: '10px' }}>
                <div style={{ color: '#b0d1c6' }}>CATEGORY:</div>
                <div style={{ color: '#f19d19', marginTop: '2px' }}>{selectedNode.category.toUpperCase()}</div>
              </div>

              <div style={{ marginBottom: '10px' }}>
                <div style={{ color: '#b0d1c6' }}>NODE ID:</div>
                <div style={{ color: '#94a3b8', wordBreak: 'break-all', marginTop: '2px' }}>{selectedNode.id}</div>
              </div>

              {selectedNode.metadata && Object.keys(selectedNode.metadata).length > 0 && (
                <div>
                  <div style={{ color: '#b0d1c6', marginBottom: '4px' }}>METADATA:</div>
                  <pre
                    style={{
                      backgroundColor: '#07090e',
                      padding: '8px',
                      borderRadius: '6px',
                      overflowX: 'auto',
                      fontSize: '10px',
                      color: '#cbd5e1',
                      border: '1px solid #444444',
                    }}
                  >
                    {JSON.stringify(selectedNode.metadata, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* 6. NEWS WIRE Tab */}
      {activeTab === 'news' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {/* Header Banner */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <ExternalLink size={22} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                  PRESS &amp; MAINSTREAM WIRE ARCHIVE
                </h3>
                <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
                  MinHash Deduplicated Feed Across Global &amp; Regional News Publishers ({newsList.length} Verified Cables)
                </p>
              </div>
            </div>

            <span
              style={{
                backgroundColor: 'rgba(68, 243, 67, 0.12)',
                border: '1px solid rgba(68, 243, 67, 0.35)',
                color: '#44f343',
                padding: '5px 12px',
                borderRadius: '6px',
                fontSize: '11px',
                fontFamily: 'var(--font-mono)',
                fontWeight: 700,
              }}
            >
              {newsList.length} ARTICLES RECORDED
            </span>
          </div>

          {newsList.map((art) => (
            <div
              key={art.id}
              style={{
                backgroundColor: 'linear-gradient(180deg, rgba(16, 22, 36, 0.85) 0%, rgba(10, 14, 24, 0.92) 100%)',
                border: '1px solid #444444',
                borderRadius: '10px',
                padding: '18px 22px',
                transition: 'border-color 0.2s',
                boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '14px' }}>
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                    <span
                      style={{
                        backgroundColor: 'rgba(68, 243, 67, 0.15)',
                        color: '#44f343',
                        fontSize: '10px',
                        fontFamily: 'var(--font-mono)',
                        padding: '2px 7px',
                        borderRadius: '4px',
                        fontWeight: 700,
                      }}
                    >
                      {art.publisher_domain || 'NEWS WIRE'}
                    </span>

                    {art.cluster_id && (
                      <span
                        style={{
                          backgroundColor: 'rgba(176, 209, 198, 0.15)',
                          color: '#b0d1c6',
                          fontSize: '10px',
                          fontFamily: 'var(--font-mono)',
                          padding: '2px 7px',
                          borderRadius: '4px',
                          fontWeight: 700,
                        }}
                      >
                        MINHASH: #{art.cluster_id}
                      </span>
                    )}
                  </div>

                  <a
                    href={art.url}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      fontSize: '15px',
                      fontWeight: 700,
                      color: '#fff',
                      textDecoration: 'none',
                      lineHeight: '1.4',
                      display: 'block',
                      wordBreak: 'break-word',
                      overflowWrap: 'anywhere',
                    }}
                    onMouseEnter={(e) => (e.currentTarget.style.color = '#1f6cc6')}
                    onMouseLeave={(e) => (e.currentTarget.style.color = '#fff')}
                  >
                    {cleanSnippet(art.title)}
                  </a>

                  {art.summary && (
                    <p style={{ margin: '8px 0 0 0', fontSize: '12.5px', color: '#94a3b8', lineHeight: '1.55', wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                      {cleanSnippet(art.summary)}
                    </p>
                  )}
                </div>

                <a
                  href={art.url}
                  target="_blank"
                  rel="noreferrer"
                  style={{
                    backgroundColor: 'rgba(31, 108, 198, 0.12)',
                    border: '1px solid rgba(31, 108, 198, 0.35)',
                    padding: '8px 12px',
                    borderRadius: '6px',
                    color: '#1f6cc6',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '4px',
                    fontSize: '11px',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 700,
                    textDecoration: 'none',
                    whiteSpace: 'nowrap',
                  }}
                >
                  OPEN ARTICLE <ExternalLink size={12} />
                </a>
              </div>

              {/* Source & Scrape Timestamps */}
              <div
                style={{
                  display: 'flex',
                  gap: '20px',
                  marginTop: '14px',
                  paddingTop: '10px',
                  borderTop: '1px solid #444444',
                  fontSize: '10.5px',
                  fontFamily: 'var(--font-mono)',
                  color: '#b0d1c6',
                }}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                  <Clock size={12} color="#44f343" />
                  PUBLISHED AT:{' '}
                  <strong style={{ color: '#cbd5e1' }}>
                    {art.published_at ? new Date(art.published_at).toUTCString() : 'N/A'}
                  </strong>
                </span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                  <Database size={12} color="#1f6cc6" />
                  SCIENTIFICALLY SCRAPED:{' '}
                  <strong style={{ color: '#cbd5e1' }}>
                    {art.scraped_at ? new Date(art.scraped_at).toUTCString() : 'N/A'}
                  </strong>
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* 7. SOCIAL & COMMENTS Tab */}
      {activeTab === 'social' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {/* Header Banner */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <Users size={22} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                  SOCIAL MEDIA DISCUSSION &amp; FORUM INTERCEPTS
                </h3>
                <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
                  Multi-Platform Community Sentiment, Thread Propagation &amp; Comment Tracking ({socialList.length} Threads)
                </p>
              </div>
            </div>

            {/* Platform Filter Pills */}
            <div style={{ display: 'flex', gap: '6px', userSelect: 'none' }}>
              {['ALL', 'reddit', 'x', 'youtube', 'instagram'].map((p) => (
                <button
                  key={p}
                  onClick={() => setSocialPlatformFilter(p)}
                  style={{
                    backgroundColor: socialPlatformFilter === p ? 'rgba(241, 157, 25, 0.2)' : 'rgba(255, 255, 255, 0.05)',
                    border: socialPlatformFilter === p ? '1px solid #f19d19' : '1px solid #444444',
                    color: socialPlatformFilter === p ? '#f19d19' : '#b0d1c6',
                    padding: '4px 10px',
                    borderRadius: '5px',
                    fontSize: '10px',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 700,
                    cursor: 'pointer',
                    textTransform: 'uppercase',
                  }}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>

          {filteredSocialList.map((post) => {
            const postIdKey = post.post_id || post.id;
            const pcomments = (post.comments && post.comments.length > 0)
              ? post.comments
              : commentList.filter((c) => String(c.post_id) === String(post.id) || String(c.post_id) === String(post.post_id));
            const isCommentsOpen = Boolean(expandedComments[postIdKey] || expandedComments[post.id] || expandedComments[post.post_id]);
            const commentsMetric = post.current_metrics?.comments || 0;
            const totalCommentCount = pcomments.length || commentsMetric;
            const profileUrl = getPlatformProfileUrl(post.platform, post.author_handle);
            const directPostUrl = getPostDirectUrl(post);

            return (
              <div
                key={post.id}
                style={{
                  backgroundColor: 'linear-gradient(180deg, rgba(16, 22, 36, 0.85) 0%, rgba(10, 14, 24, 0.92) 100%)',
                  border: '1px solid #444444',
                  borderRadius: '10px',
                  padding: '18px 22px',
                  boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                      <span
                        style={{
                          backgroundColor: 'rgba(241, 157, 25, 0.15)',
                          color: '#f19d19',
                          fontSize: '10px',
                          fontFamily: 'var(--font-mono)',
                          padding: '2px 7px',
                          borderRadius: '4px',
                          fontWeight: 700,
                        }}
                      >
                        {post.platform.toUpperCase()}
                      </span>

                      {/* Clickable Author Handle */}
                      <a
                        href={profileUrl}
                        target="_blank"
                        rel="noreferrer"
                        style={{
                          fontSize: '11px',
                          fontFamily: 'var(--font-mono)',
                          color: '#1f6cc6',
                          textDecoration: 'none',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '3px',
                        }}
                        onMouseEnter={(e) => (e.currentTarget.style.textDecoration = 'underline')}
                        onMouseLeave={(e) => (e.currentTarget.style.textDecoration = 'none')}
                        title={`Verify account on ${post.platform}`}
                      >
                        {post.author_handle}
                        <ExternalLink size={10} />
                      </a>
                    </div>

                    <div style={{ fontSize: '13.5px', color: '#cbd5e1', lineHeight: '1.55', whiteSpace: 'pre-line', wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                      {cleanSnippet(post.content_text)}
                    </div>
                  </div>

                  <div style={{ display: 'flex', gap: '10px', alignItems: 'center', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
                    <span style={{ color: '#b0d1c6', display: 'flex', alignItems: 'center', gap: '4px', backgroundColor: 'rgba(255, 255, 255, 0.05)', padding: '4px 8px', borderRadius: '4px' }}>
                      <ThumbsUp size={12} /> {post.current_metrics?.upvotes || 0}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        if (pcomments.length > 0) {
                          toggleComments(postIdKey);
                        } else {
                          openOsamForPost(post);
                        }
                      }}
                      style={{
                        color: '#b0d1c6',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px',
                        backgroundColor: 'rgba(255, 255, 255, 0.05)',
                        border: '1px solid rgba(255, 255, 255, 0.1)',
                        padding: '4px 8px',
                        borderRadius: '4px',
                        cursor: 'pointer',
                        fontSize: '11px',
                        fontFamily: 'var(--font-mono)',
                      }}
                      title={pcomments.length > 0 ? 'Toggle comments view' : 'Scrape comments with Osam'}
                    >
                      <MessageSquare size={12} /> {totalCommentCount}
                    </button>

                    {/* Direct Post Verification Link */}
                    {directPostUrl && directPostUrl !== '#' && (
                      <a
                        href={directPostUrl}
                        target="_blank"
                        rel="noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        style={{
                          backgroundColor: 'rgba(31, 108, 198, 0.15)',
                          border: '1px solid rgba(31, 108, 198, 0.45)',
                          padding: '5px 10px',
                          borderRadius: '5px',
                          color: '#38bdf8',
                          fontSize: '11px',
                          fontFamily: 'var(--font-mono)',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                          textDecoration: 'none',
                          fontWeight: 700,
                          cursor: 'pointer',
                        }}
                        title={`Open direct verification link: ${directPostUrl}`}
                      >
                        OPEN POST <ExternalLink size={11} />
                      </a>
                    )}

                    {/* Deep Scrape via Osam Button */}
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        openOsamForPost(post);
                      }}
                      style={{
                        backgroundColor: 'rgba(245, 158, 11, 0.18)',
                        border: '1px solid rgba(245, 158, 11, 0.6)',
                        padding: '5px 11px',
                        borderRadius: '5px',
                        color: '#fbbf24',
                        fontSize: '11px',
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                        cursor: 'pointer',
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '5px',
                        transition: 'all 0.15s ease',
                        boxShadow: '0 0 10px rgba(245, 158, 11, 0.15)',
                      }}
                      title={`Deeply scrape @${post.author_handle} timeline, comments, and media using Osam ScrapeFleet`}
                    >
                      <Zap size={11} color="#fbbf24" />
                      <span>DEEP SCRAPE (OSAM)</span>
                    </button>
                  </div>
                </div>

                {/* Timestamps */}
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    marginTop: '14px',
                    paddingTop: '10px',
                    borderTop: '1px solid #444444',
                    fontSize: '10.5px',
                    fontFamily: 'var(--font-mono)',
                    color: '#b0d1c6',
                  }}
                >
                  <div style={{ display: 'flex', gap: '20px' }}>
                    <span>
                      POSTED AT:{' '}
                      <strong style={{ color: '#cbd5e1' }}>
                        {post.posted_at ? new Date(post.posted_at).toUTCString() : 'N/A'}
                      </strong>
                    </span>
                    <span>
                      SCRAPED AT:{' '}
                      <strong style={{ color: '#cbd5e1' }}>
                        {post.scraped_at ? new Date(post.scraped_at).toUTCString() : 'N/A'}
                      </strong>
                    </span>
                  </div>

                  {pcomments.length > 0 ? (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleComments(postIdKey);
                      }}
                      style={{
                        background: 'none',
                        border: 'none',
                        color: '#1f6cc6',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '5px',
                        fontSize: '11px',
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                      }}
                    >
                      {isCommentsOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                      {isCommentsOpen ? 'COLLAPSE COMMENTS' : `VIEW COMMENTS (${pcomments.length})`}
                    </button>
                  ) : (totalCommentCount > 0 ? (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        openOsamForPost(post);
                      }}
                      style={{
                        background: 'none',
                        border: 'none',
                        color: '#fbbf24',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '5px',
                        fontSize: '11px',
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                      }}
                      title="Ingest and scrape full comment thread using Osam"
                    >
                      <Zap size={12} color="#fbbf24" />
                      <span>FETCH {totalCommentCount} COMMENTS (OSAM)</span>
                    </button>
                  ) : null)}
                </div>

                {/* Expanded Comment Thread */}
                {isCommentsOpen && (
                  <div
                    style={{
                      marginTop: '14px',
                      paddingTop: '14px',
                      borderTop: '1px dashed rgba(31, 108, 198, 0.25)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '10px',
                    }}
                  >
                    {pcomments.map((c, idx) => (
                      <div
                        key={c.id || idx}
                        style={{
                          backgroundColor: '#07090e',
                          border: '1px solid #444444',
                          borderRadius: '7px',
                          padding: '12px 16px',
                          fontSize: '12.5px',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}>
                          <a
                            href={getPlatformProfileUrl(post.platform, c.author_handle)}
                            target="_blank"
                            rel="noreferrer"
                            style={{
                              color: '#1f6cc6',
                              fontFamily: 'var(--font-mono)',
                              textDecoration: 'none',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                              fontSize: '11px',
                            }}
                            onMouseEnter={(e) => (e.currentTarget.style.textDecoration = 'underline')}
                            onMouseLeave={(e) => (e.currentTarget.style.textDecoration = 'none')}
                            title={`Verify commenter account on ${post.platform}`}
                          >
                            {c.author_handle}
                            <ExternalLink size={10} />
                          </a>

                          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                            {c.is_bot_suspected && (
                              <span
                                style={{
                                  backgroundColor: 'rgba(239, 68, 68, 0.15)',
                                  color: '#ef4444',
                                  padding: '1px 6px',
                                  borderRadius: '3px',
                                  fontSize: '9px',
                                  fontFamily: 'var(--font-mono)',
                                  fontWeight: 700,
                                }}
                              >
                                BOT SUSPECTED
                              </span>
                            )}
                            <span style={{ color: '#b0d1c6', fontSize: '10px', fontFamily: 'var(--font-mono)' }}>
                              {c.commented_at ? new Date(c.commented_at).toUTCString() : ''}
                            </span>
                          </div>
                        </div>
                        <div style={{ color: '#94a3b8', lineHeight: '1.45', wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                          {cleanSnippet(c.comment_text)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
        )}

      {/* 5. EMOTION TIMELINE Tab */}
      {activeTab === 'emotions' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
          {/* Header Banner */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <Smile size={22} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                  MULTI-DIMENSIONAL EMOTION FLUCTUATION TIMELINE
                </h3>
                <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>
                  Temporal fluctuations across 5 sentiment vectors: Sarcasm, Anxiety, Excitement, Supportive, and Against
                </p>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '12px', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
              <span
                style={{
                  backgroundColor: 'rgba(168, 85, 247, 0.15)',
                  border: '1px solid rgba(168, 85, 247, 0.4)',
                  color: '#c084fc',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontWeight: 700,
                }}
              >
                5-VECTOR EMOTION ENGINE
              </span>
              <span
                style={{
                  backgroundColor: 'rgba(68, 243, 67, 0.15)',
                  border: '1px solid rgba(68, 243, 67, 0.4)',
                  color: '#44f343',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontWeight: 700,
                }}
              >
                TEMPORAL AGGREGATION
              </span>
            </div>
          </div>

          <EmotionTimelineChart
            timeline={emotionData?.timeline || inv.emotion_timeline || dossier.emotion_timeline || []}
            totalDatapoints={emotionData?.total_analyzed || commentList.length || socialList.length}
          />
        </div>
      )}

      {/* 6. AUDIENCE DEMOGRAPHICS Tab */}
      {activeTab === 'demographics' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
          {/* Header Banner */}
          <div className="hud-panel-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div className="hud-banner-icon">
                <Users size={22} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#fff' }}>
                  AUTOMATED AUDIENCE DEMOGRAPHIC PROFILING
                </h3>
                <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>
                  Anonymized demographic inference: Age Brackets, Geographic Gazetteer, Language, and Professional Verticals
                </p>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '12px', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
              <span
                style={{
                  backgroundColor: 'rgba(16, 185, 129, 0.15)',
                  border: '1px solid rgba(16, 185, 129, 0.4)',
                  color: '#34d399',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontWeight: 700,
                }}
              >
                K-ANONYMITY ENFORCED (N ≥ 5)
              </span>
              <span
                style={{
                  backgroundColor: 'rgba(56, 189, 248, 0.15)',
                  border: '1px solid rgba(56, 189, 248, 0.4)',
                  color: '#38bdf8',
                  padding: '5px 12px',
                  borderRadius: '6px',
                  fontWeight: 700,
                }}
              >
                GAZETTEER RESOLVED
              </span>
            </div>
          </div>

          <DemographicsView
            demographics={demographicsData || inv.demographic_summary || dossier.demographic_summary || {}}
            loading={demographicsLoading}
          />
        </div>
      )}
      </div>

      {/* ─── OSAM SCRAPEFLEET DEEP SCRAPE MODAL ───────────────────────── */}
      {showOsamModal && (
        <div
          className="vault-modal-overlay modal-backdrop"
          onClick={() => { if (!osamLoading) { setShowOsamModal(false); setOsamSourcePost(null); } }}
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 99999,
            backgroundColor: 'rgba(5, 8, 15, 0.82)',
            backdropFilter: 'blur(8px)',
            WebkitBackdropFilter: 'blur(8px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '24px',
            overflowY: 'auto',
          }}
        >
          <div
            className="osam-modal-dialog"
            onClick={(e) => e.stopPropagation()}
            style={{
              maxHeight: '90vh',
              display: 'flex',
              flexDirection: 'column',
              position: 'relative',
              zIndex: 100000,
            }}
          >
            <div className="modal-header">
              <div>
                <div className="osam-modal-badge">
                  <Zap size={13} />
                  <span>OSAM SCRAPEFLEET • POSTGRESQL INGESTION</span>
                </div>
                <h2 className="modal-title">
                  {osamSourcePost ? `Deep Scrape Post & Author @${osamTarget}` : 'Deep Scrape Social Target'}
                </h2>
              </div>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => { if (!osamLoading) { setShowOsamModal(false); setOsamSourcePost(null); } }}
                disabled={osamLoading}
              >
                <X size={18} />
              </button>
            </div>

            <form
              onSubmit={handleLaunchOsamScrape}
              style={{ display: 'flex', flexDirection: 'column', overflow: 'hidden' }}
            >
              <div
                className="modal-body"
                style={{
                  overflowY: 'auto',
                  maxHeight: 'calc(90vh - 140px)',
                  padding: '20px 24px',
                }}
              >
                {/* Targeted Post Intercept Card */}
                {osamSourcePost && (
                  <div style={{
                    backgroundColor: 'rgba(245, 158, 11, 0.08)',
                    border: '1px solid rgba(245, 158, 11, 0.35)',
                    borderRadius: '8px',
                    padding: '10px 14px',
                    marginBottom: '14px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '4px',
                  }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#fbbf24', fontWeight: 800 }}>
                        TARGETED POST INTERCEPT • {osamSourcePost.platform.toUpperCase()}
                      </span>
                      <span style={{ fontSize: '11px', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
                        {osamSourcePost.handle}
                      </span>
                    </div>
                    <div style={{ fontSize: '12px', color: '#cbd5e1', fontStyle: 'italic', lineHeight: '1.45', wordBreak: 'break-word' }}>
                      "{osamSourcePost.snippet.slice(0, 160)}..."
                    </div>
                  </div>
                )}

                {/* Status / Feedback Banners */}
                {osamLoading && (
                  <div className="osam-status-box loading">
                    <RefreshCw size={18} className="spin" />
                    <div>
                      <div style={{ fontWeight: 700 }}>Deploying Osam Browser Agents...</div>
                      <div style={{ fontSize: '11.5px', opacity: 0.85 }}>
                        Acquiring exclusive cookie lease for {osamPlatform.toUpperCase()} target @{osamTarget}. Pacing mode: <strong>{osamPacing.toUpperCase()}</strong>. Bypassing bot protections and persisting timeline directly to PostgreSQL.
                      </div>
                    </div>
                  </div>
                )}

                {osamResult && (
                  <div className="osam-status-box success">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                      <CheckCircle size={16} />
                      <span style={{ fontWeight: 800 }}>Vault Ingestion Successful!</span>
                    </div>
                    <div style={{ fontSize: '12px' }}>
                      Successfully scraped and saved <strong>{osamResult.posts_ingested}</strong> posts and <strong>{osamResult.comments_ingested}</strong> comments directly into the PostgreSQL vault for <strong>@{osamResult.target}</strong> ({osamResult.platform.toUpperCase()}).
                    </div>
                    <div style={{ display: 'flex', gap: '8px', marginTop: '10px', flexWrap: 'wrap' }}>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => {
                          setShowOsamModal(false);
                          setOsamSourcePost(null);
                          handleSearch(query || osamResult.target, false);
                        }}
                        style={{ fontSize: '11.5px', padding: '5px 12px', display: 'inline-flex', alignItems: 'center', gap: '6px' }}
                      >
                        <RefreshCw size={12} />
                        <span>🔄 Refresh Social Feed with Ingested Intel</span>
                      </button>
                    </div>
                  </div>
                )}

                {osamError && (
                  <div className="osam-status-box error">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                      <AlertTriangle size={16} />
                      <span style={{ fontWeight: 800 }}>Scraping Alert</span>
                    </div>
                    <div style={{ fontSize: '12px' }}>{osamError}</div>
                  </div>
                )}

                {/* Target Platform & Handle */}
                <div className="osam-grid-2col">
                  <div className="osam-form-group">
                    <label className="osam-label">
                      <Globe size={12} />
                      <span>Target Platform</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamPlatform}
                      onChange={(e) => setOsamPlatform(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="instagram">Instagram</option>
                      <option value="x">X (Twitter)</option>
                      <option value="reddit">Reddit</option>
                      <option value="facebook">Facebook</option>
                      <option value="telegram">Telegram</option>
                    </select>
                  </div>

                  <div className="osam-form-group">
                    <label className="osam-label">
                      <Users size={12} />
                      <span>Username / Channel Handle</span>
                    </label>
                    <input
                      type="text"
                      className="osam-input"
                      placeholder="e.g. narendramodi"
                      value={osamTarget}
                      onChange={(e) => setOsamTarget(e.target.value)}
                      required
                      disabled={osamLoading}
                    />
                  </div>
                </div>

                {/* Post Volume Selection */}
                <div className="osam-form-group">
                  <label className="osam-label">
                    <Layers size={12} />
                    <span>Post Depth Volume (Default 15-20 minimum)</span>
                  </label>
                  <input
                    type="number"
                    className="osam-input"
                    min="1"
                    max="500"
                    value={osamMaxPosts}
                    onChange={(e) => setOsamMaxPosts(e.target.value)}
                    disabled={osamLoading}
                  />
                  <div className="osam-chips-row">
                    {[15, 20, 50, 100, 200].map((count) => (
                      <button
                        type="button"
                        key={count}
                        className={`osam-chip ${Number(osamMaxPosts) === count ? 'active' : ''}`}
                        onClick={() => setOsamMaxPosts(count)}
                        disabled={osamLoading}
                      >
                        {count} Posts
                      </button>
                    ))}
                  </div>
                </div>

                {/* Anti-Detection Pacing & Concurrency (Configurable) */}
                <div className="osam-grid-2col">
                  <div className="osam-form-group">
                    <label className="osam-label">
                      <Zap size={12} />
                      <span>Anti-Detection Request Pacing</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamPacing}
                      onChange={(e) => setOsamPacing(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="balanced">Balanced (Recommended • 3-6s jitter)</option>
                      <option value="stealth">Stealth (Slowest • Maximum Anti-Bot Evasion)</option>
                      <option value="turbo">Turbo (Fastest • Low Latency)</option>
                    </select>
                  </div>

                  <div className="osam-form-group">
                    <label className="osam-label">
                      <Cpu size={12} />
                      <span>Parallel Scraping Workers</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamConcurrency}
                      onChange={(e) => setOsamConcurrency(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="1">1 Worker (Strict Sequential)</option>
                      <option value="2">2 Workers (Default Dual Fleet)</option>
                      <option value="3">3 Workers (High Concurrency)</option>
                      <option value="5">5 Workers (Maximum Throughput)</option>
                    </select>
                  </div>
                </div>

                {/* Date / Year / Month Filtering */}
                <div className="osam-grid-2col">
                  <div className="osam-form-group">
                    <label className="osam-label">
                      <Calendar size={12} />
                      <span>Year Filter</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamYearFilter}
                      onChange={(e) => setOsamYearFilter(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="">All Years (Full Timeline)</option>
                      <option value="2026">2026</option>
                      <option value="2025">2025</option>
                      <option value="2024">2024</option>
                      <option value="2023">2023</option>
                      <option value="2022">2022</option>
                      <option value="2021">2021</option>
                    </select>
                  </div>

                  <div className="osam-form-group">
                    <label className="osam-label">
                      <Clock size={12} />
                      <span>Month Filter</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamMonthFilter}
                      onChange={(e) => setOsamMonthFilter(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="">All Months</option>
                      <option value="1">01 - January</option>
                      <option value="2">02 - February</option>
                      <option value="3">03 - March</option>
                      <option value="4">04 - April</option>
                      <option value="5">05 - May</option>
                      <option value="6">06 - June</option>
                      <option value="7">07 - July</option>
                      <option value="8">08 - August</option>
                      <option value="9">09 - September</option>
                      <option value="10">10 - October</option>
                      <option value="11">11 - November</option>
                      <option value="12">12 - December</option>
                    </select>
                  </div>
                </div>

                {/* Comments & Media Row */}
                <div className="osam-grid-2col">
                  <div className="osam-form-group">
                    <label className="osam-label">
                      <MessageSquare size={12} />
                      <span>Max Comments per Post</span>
                    </label>
                    <input
                      type="number"
                      className="osam-input"
                      min="0"
                      max="100"
                      value={osamMaxComments}
                      onChange={(e) => setOsamMaxComments(e.target.value)}
                      disabled={osamLoading}
                    />
                  </div>

                  <div className="osam-form-group" style={{ display: 'flex', alignItems: 'flex-end' }}>
                    <label className="osam-checkbox-row" style={{ width: '100%' }}>
                      <input
                        type="checkbox"
                        checked={osamDownloadMedia}
                        onChange={(e) => setOsamDownloadMedia(e.target.checked)}
                        disabled={osamLoading}
                      />
                      <span style={{ fontSize: '12px', color: '#f8fafc' }}>
                        Download Photos & Media Assets
                      </span>
                    </label>
                  </div>
                </div>
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => { setShowOsamModal(false); setOsamSourcePost(null); }}
                  disabled={osamLoading}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="osam-launch-btn"
                  disabled={osamLoading || !osamTarget.trim()}
                >
                  {osamLoading ? (
                    <>
                      <RefreshCw size={14} className="spin" />
                      <span>Scraping & Ingesting...</span>
                    </>
                  ) : (
                    <>
                      <Zap size={14} />
                      <span>{osamSourcePost ? 'Launch Deep Scrape for Post Author' : 'Launch Osam Scrape'}</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
