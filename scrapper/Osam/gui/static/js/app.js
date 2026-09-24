/**
 * Social Sherlock Dashboard — Concurrent Multi-Job Fleet Edition (v3.5)
 * Parallel Multi-Terminal Logging, Non-blocking Studio, Active Fleet Missions Deck,
 * Multiplexed Terminal, Data Vault Browser, Cookie Pool, and Proxy Hub.
 */

// ══════════════════════════════════════════════════════
// Application State
// ══════════════════════════════════════════════════════
const state = {
    jobs: new Map(),            // job_id -> Job Object
    sockets: new Map(),         // job_id -> WebSocket instance
    jobLogs: new Map(),         // job_id -> Array of log objects
    fleetLogs: [],              // Aggregated fleet logs
    selectedJobId: 'all',       // 'all' | specific job_id
    viewMode: 'unified',        // 'unified' | 'split'
    activeLogFilter: 'ALL',     // ALL | INFO | WARNING | ERROR
    autoScroll: true,
    userScrolledUp: false,
    startTime: null,
    fleetTimer: null,
    fleetSyncInterval: null,
    leaseInterval: null,
    // Throughput & Lag Optimization State
    pendingLogQueue: [],        // Batched incoming log items waiting for RAF
    logRafScheduled: false,     // Flag for requestAnimationFrame throttling
    maxTerminalDomLines: 400,   // Sliding window cap for #log-feed DOM nodes
    fleetDeckDebounceTimer: null,
    fleetTelemetryDebounceTimer: null,
    lastFleetStateChecksum: null,
};

// ══════════════════════════════════════════════════════
// DOM Cache & Helpers
// ══════════════════════════════════════════════════════
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

function isAtBottom(container, threshold = 45) {
    if (!container) return true;
    return (container.scrollHeight - container.scrollTop - container.clientHeight) <= threshold;
}

let elements = {};

function cacheDom() {
    elements = {
        tabs: $$('.tab-btn'),
        tabContents: $$('.tab-content'),

        // Scraper Form
        scrapeForm: $('#scrape-form'),
        btnStart: $('#btn-start'),
        platformInput: $('#platform'),
        platformCards: $$('.platform-card'),
        target: $('#target'),
        optProfile: $('#opt-profile'),
        optHashtag: $('#opt-hashtag'),
        proxySelect: $('#proxy_select'),
        pacingSelect: $('#pacing_select'),
        posts: $('#posts'),
        comments: $('#comments'),
        allPosts: $('#all_posts'),
        allComments: $('#all_comments'),
        downloadMedia: $('#download_media'),
        forceRescrape: $('#force_rescrape'),
        cookieFile: $('#cookie_file'),
        concurrency: $('#concurrency'),
        concurrencyVal: $('#concurrency-val'),
        maxFollowers: $('#max_followers'),
        maxFollowing: $('#max_following'),
        scrapeStories: $('#scrape_stories'),
        scrapeHighlights: $('#scrape_highlights'),

        // Fleet Deck & Summary Metrics
        fleetCountBadge: $('#fleet-count-badge'),
        btnStopAllJobs: $('#btn-stop-all-jobs'),
        fleetMissionsList: $('#fleet-missions-list'),
        statusDot: $('#status-dot'),
        statusText: $('#status-text'),
        elapsedTime: $('#elapsed-time'),
        headerStatusText: $('#header-status-text'),
        statPosts: $('#stat-posts'),
        statComments: $('#stat-comments'),
        statMedia: $('#stat-media'),
        statWorkers: $('#stat-workers'),
        progressPosts: $('#progress-posts'),

        // Terminal & Multiplexer
        btnModeUnified: $('#btn-mode-unified'),
        btnModeSplit: $('#btn-mode-split'),
        terminalJobTabs: $('#terminal-job-tabs'),
        logFeed: $('#log-feed'),
        splitLogGrid: $('#split-log-grid'),
        autoScrollChk: $('#auto-scroll'),
        btnClearLogs: $('#btn-clear-logs'),
        btnCopyLogs: $('#btn-copy-logs'),
        logFilterBtns: $$('.log-filter-btn'),

        // Cookie Pool Visualizer
        cookieLeasesContainer: $('#cookie-leases-container'),
        cookiePoolRefresh: $('#cookie-pool-refresh'),

        // Data Vault & Global FTS5 Search
        vaultSearchInput: $('#vault-search-input'),
        dataTree: $('#data-tree'),
        dataMainContent: $('#data-main-content'),
        globalFtsInput: $('#global-fts-input'),
        globalFtsPlatform: $('#global-fts-platform'),
        btnGlobalFtsSearch: $('#btn-global-fts-search'),
        btnGlobalFtsClear: $('#btn-global-fts-clear'),
        vaultEntityChips: $('#vault-entity-chips'),

        // Proxy Hub
        proxyTable: $('#proxy-table'),
        btnTestAllProxies: $('#btn-test-all-proxies'),
        btnOpenAddProxy: $('#btn-open-add-proxy'),
        btnCancelAddProxy: $('#btn-cancel-add-proxy'),
        btnSaveProxies: $('#btn-save-proxies'),
        addProxyDrawer: $('#add-proxy-drawer'),
        rawProxiesInput: $('#raw-proxies-input'),
        proxyStatTotal: $('#proxy-stat-total'),
        proxyStatOnline: $('#proxy-stat-online'),
        proxyStatSlow: $('#proxy-stat-slow'),
        proxyStatOffline: $('#proxy-stat-offline'),

        // Cookie Manager
        uploadPlatform: $('#upload-platform'),
        cookieFileInput: $('#cookie-file-input'),
        btnUploadCookie: $('#btn-upload-cookie'),
        cookieTable: $('#cookie-table'),

        // Network Intelligence Graph
        networkGraphTab: $('#network-graph-tab'),
        graphPlatformFilter: $('#graph-platform-filter'),
        graphToggleEntities: $('#graph-toggle-entities'),
        graphTogglePhysics: $('#graph-toggle-physics'),
        btnRefreshGraph: $('#btn-refresh-graph'),
        btnFitGraph: $('#btn-fit-graph'),
        visNetworkCanvas: $('#vis-network-canvas'),
        visGraphLoading: $('#vis-graph-loading'),
        graphStatNodes: $('#graph-stat-nodes'),
        graphStatEdges: $('#graph-stat-edges'),
        graphStatTargets: $('#graph-stat-targets'),
        graphStatBridges: $('#graph-stat-bridges'),
        graphInspectorBody: $('#graph-inspector-body'),

        // Auto-Sync Hub
        autoSyncStatusBadge: $('#auto-sync-status-badge'),
        autoSyncBeacon: $('#auto-sync-beacon'),
        autoSyncStatusLabel: $('#auto-sync-status-label'),
        btnToggleAutoSync: $('#btn-toggle-auto-sync'),
        btnForceScanAll: $('#btn-force-scan-all'),
        btnRefreshTargets: $('#btn-refresh-targets'),
        autoSyncStatTotal: $('#auto-sync-stat-total'),
        autoSyncStatDue: $('#auto-sync-stat-due'),
        autoSyncStatNextDue: $('#auto-sync-stat-next-due'),
        autoSyncStatYield: $('#auto-sync-stat-yield'),
        syncCfgInterval: $('#sync-cfg-interval'),
        syncIntervalPresets: $('#sync-interval-presets'),
        syncCfgActiveWindow: $('#sync-cfg-active-window'),
        syncCfgPacing: $('#sync-cfg-pacing'),
        syncCfgConcurrency: $('#sync-cfg-concurrency'),
        btnSaveSyncConfig: $('#btn-save-sync-config'),
        syncSearchInput: $('#sync-search-input'),
        syncPlatBtns: $$('.sync-plat-btn'),
        syncFilterDueOnly: $('#sync-filter-due-only'),
        autoSyncTargetsTbody: $('#auto-sync-targets-tbody'),
        autoSyncTerminal: $('#auto-sync-terminal'),
        btnClearSyncLogs: $('#btn-clear-sync-logs'),
    };
}

// ══════════════════════════════════════════════════════
// App Initialization
// ══════════════════════════════════════════════════════
function init() {
    cacheDom();
    setupTabs();
    setupPlatformCards();
    setupTargetTypeSwitch();
    setupForm();
    setupLogs();
    setupDataVault();
    setupProxyHub();
    setupCookieManager();
    setupCookieLeaseVisualizer();
    setupAutoSyncHub();
    setupNetworkGraph();
    setupKeyboardShortcuts();
    loadCookiesForDropdown();
    loadProxiesForDropdown();
    syncFleetJobs();

    // Preload all tabs so features and metrics are ready immediately
    loadAutoSyncHub();
    loadDataTree();
    loadProxyTable();
    loadCookieTable();
    initTelemetryUI();

    // Adapt cross-nav links to current host
    const currentHost = window.location.hostname || '127.0.0.1';
    document.querySelectorAll('.cross-nav a').forEach(a => {
        try {
            const u = new URL(a.href);
            u.hostname = currentHost;
            a.href = u.toString();
        } catch {}
    });

    // Start background sync loop for active fleet missions with Page Visibility throttling
    if (state.fleetSyncInterval) clearInterval(state.fleetSyncInterval);
    state.fleetSyncInterval = setInterval(syncFleetJobs, 3000);

    document.addEventListener('visibilitychange', () => {
        if (state.fleetSyncInterval) clearInterval(state.fleetSyncInterval);
        if (document.hidden) {
            // Tab is in background: throttle polling to 15s to reduce CPU and network overhead
            state.fleetSyncInterval = setInterval(syncFleetJobs, 15000);
        } else {
            // Tab is active again: instantly sync and resume 3s interval
            syncFleetJobs();
            state.fleetSyncInterval = setInterval(syncFleetJobs, 3000);
        }
    });
}

// ══════════════════════════════════════════════════════
// Keyboard Shortcuts (1-5 for tabs, Ctrl+Enter to launch)
// ══════════════════════════════════════════════════════
function setupKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
        // Ctrl+Enter or Cmd+Enter to submit scrape form when in form inputs
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            const activeEl = document.activeElement;
            if (activeEl && (activeEl.closest('#scrape-form') || activeEl.id === 'target')) {
                e.preventDefault();
                launchScrapeMission();
                return;
            }
        }

        // Don't trigger tab shortcuts if user is typing in an input/textarea/select
        const tag = (document.activeElement?.tagName || '').toLowerCase();
        if (tag === 'input' || tag === 'textarea' || tag === 'select' || document.activeElement?.isContentEditable) {
            return;
        }

        // Tab shortcuts 1-6
        const tabKeys = {
            '1': 'scrape-panel',
            '2': 'data-browser',
            '3': 'network-graph-tab',
            '4': 'auto-sync-hub',
            '5': 'proxy-hub',
            '6': 'cookie-manager'
        };

        if (tabKeys[e.key]) {
            const tabBtn = document.querySelector(`.tab-btn[data-tab="${tabKeys[e.key]}"]`);
            if (tabBtn) {
                tabBtn.click();
            }
        }
    });
}

// ══════════════════════════════════════════════════════
// Tab Navigation
// ══════════════════════════════════════════════════════
function setupTabs() {
    elements.tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            elements.tabs.forEach(t => t.classList.remove('active'));
            elements.tabContents.forEach(c => c.classList.remove('active'));
            tab.classList.add('active');
            const tabId = tab.dataset.tab;
            const targetContent = document.getElementById(tabId);
            if (targetContent) {
                targetContent.classList.add('active');
            }

            if (tabId === 'data-browser') loadDataTree();
            if (tabId === 'network-graph-tab') loadNetworkGraph();
            if (tabId === 'auto-sync-hub') loadAutoSyncHub();
            if (tabId === 'proxy-hub') loadProxyTable();
            if (tabId === 'cookie-manager') loadCookieTable();
        });
    });
}

// ══════════════════════════════════════════════════════
// Visual Platform Cards Selection & Smart Placeholders
// ══════════════════════════════════════════════════════
const PLATFORM_PLACEHOLDERS = {
    instagram: {
        profile: 'e.g. narendramodi, virat.kohli, bbcnews',
        hashtag: 'e.g. travel, technology, fitness'
    },
    x: {
        profile: 'e.g. elonmusk, OpenAI, BBCWorld',
        hashtag: 'e.g. breakingnews, AI, tech'
    },
    facebook: {
        profile: 'e.g. zuck, NASA, NationalGeographic',
        hashtag: 'e.g. science, photography'
    },
    telegram: {
        profile: 'e.g. durov, telegram or https://t.me/durov',
        hashtag: 'e.g. news, crypto, tech'
    },
    reddit: {
        profile: 'e.g. r/technology, r/Python or user/spez',
        hashtag: 'e.g. python, programming'
    }
};

function updateTargetPlaceholder() {
    if (!elements.target) return;
    const plat = elements.platformInput?.value || 'instagram';
    const isHashtag = document.querySelector('input[name="target_type"]:checked')?.value === 'hashtag';
    const mode = isHashtag ? 'hashtag' : 'profile';
    const ph = PLATFORM_PLACEHOLDERS[plat]?.[mode];
    if (ph) {
        elements.target.placeholder = ph;
    }
}

function setupPlatformCards() {
    elements.platformCards.forEach(card => {
        card.addEventListener('click', () => {
            elements.platformCards.forEach(c => c.classList.remove('active'));
            card.classList.add('active');
            const plat = card.dataset.platform;
            elements.platformInput.value = plat;
            loadCookiesForDropdown(plat);
            updateTargetPlaceholder();
        });
    });
}

// ══════════════════════════════════════════════════════
// Target Mode Segmented Switch
// ══════════════════════════════════════════════════════
function setupTargetTypeSwitch() {
    if (elements.optProfile && elements.optHashtag) {
        elements.optProfile.addEventListener('click', () => {
            elements.optProfile.classList.add('active');
            elements.optHashtag.classList.remove('active');
            elements.optProfile.querySelector('input').checked = true;
            updateTargetPlaceholder();
        });

        elements.optHashtag.addEventListener('click', () => {
            elements.optHashtag.classList.add('active');
            elements.optProfile.classList.remove('active');
            elements.optHashtag.querySelector('input').checked = true;
            updateTargetPlaceholder();
        });
    }

    if (elements.concurrency) {
        elements.concurrency.addEventListener('input', (e) => {
            if (elements.concurrencyVal) {
                elements.concurrencyVal.textContent = `${e.target.value} Workers`;
            }
        });
    }
}

// ══════════════════════════════════════════════════════
// Non-Blocking Studio Form & Mission Launch
// ══════════════════════════════════════════════════════
function setupForm() {
    if (elements.allPosts) {
        elements.allPosts.addEventListener('change', (e) => {
            elements.posts.disabled = e.target.checked;
        });
    }

    if (elements.allComments) {
        elements.allComments.addEventListener('change', (e) => {
            elements.comments.disabled = e.target.checked;
        });
    }

    elements.scrapeForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        e.stopPropagation();
        await launchScrapeMission();
    });

    if (elements.btnStopAllJobs) {
        elements.btnStopAllJobs.addEventListener('click', stopAllMissions);
    }
}

async function launchScrapeMission() {
    const btn = elements.btnStart;
    if (btn && btn.disabled) return;

    const targetVal = elements.target.value.trim();
    if (!targetVal) {
        showToast('Please enter target handle(s), channel(s), or URL(s)', 'error');
        return;
    }

    const origBtnHtml = btn ? btn.innerHTML : '';
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span style="display:inline-block; animation:spin 1s linear infinite; margin-right:6px;">⟳</span> Launching Mission...';
    }

    const platform = elements.platformInput.value || 'instagram';
    const isHashtag = document.querySelector('input[name="target_type"]:checked')?.value === 'hashtag';

    const body = {
        platform: platform,
        target: targetVal,
        is_hashtag: isHashtag,
        max_posts: parseInt(elements.posts.value) || 12,
        max_comments: parseInt(elements.comments.value) || 10,
        all_posts: elements.allPosts.checked,
        all_comments: elements.allComments.checked,
        download_media: elements.downloadMedia.checked,
        force: elements.forceRescrape.checked,
        concurrency: parseInt(elements.concurrency ? elements.concurrency.value : 3) || 3,
        cookies: elements.cookieFile.value === 'auto' ? null : elements.cookieFile.value,
        proxy: elements.proxySelect?.value || null,
        pacing: elements.pacingSelect?.value || 'balanced',
        scrape_stories: elements.scrapeStories?.checked || false,
        scrape_highlights: elements.scrapeHighlights?.checked || false,
        max_followers: parseInt(elements.maxFollowers?.value) || 0,
        max_following: parseInt(elements.maxFollowing?.value) || 0,
    };

    try {
        const resp = await fetch('/api/scrape', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });

        if (!resp.ok) {
            const err = await resp.json();
            showToast(err.detail || 'Failed to launch mission', 'error');
            return;
        }

        const data = await resp.json();
        const jobId = data.job_id;

        // Register job in state
        const jobRecord = data.job || {
            job_id: jobId,
            platform: platform,
            targets: data.targets || [targetVal],
            target_type: isHashtag ? 'hashtag' : 'profile',
            status: 'running',
            started_at: new Date().toISOString(),
            stats: { posts_scraped: 0, comments_scraped: 0, media_downloaded: 0, workers_active: body.concurrency },
            concurrency: body.concurrency,
        };

        state.jobs.set(jobId, jobRecord);
        state.jobLogs.set(jobId, []);

        // Start dedicated WebSocket stream for this job
        connectJobWebSocket(jobId);

        // Update Fleet Deck & Tabs
        renderFleetDeck();
        renderTerminalTabs();
        updateFleetTelemetry();

        // If in split mode, re-render split cards
        if (state.viewMode === 'split') {
            renderSplitTerminals();
        }

        showToast(`Mission #${jobId} launched for ${platform.toUpperCase()} (${jobRecord.targets.join(', ')})!`, 'success');

        // Reset target input so operator can immediately launch another
        elements.target.value = '';
        elements.target.focus();

    } catch (err) {
        showToast(`Network error: ${err.message}`, 'error');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = origBtnHtml;
        }
    }
}

async function stopMission(jobId) {
    try {
        const resp = await fetch(`/api/jobs/${jobId}/stop`, { method: 'POST' });
        if (resp.ok) {
            showToast(`Mission #${jobId} stop requested`, 'warning');
            const job = state.jobs.get(jobId);
            if (job) job.status = 'cancelled';
            renderFleetDeck();
            updateFleetTelemetry();
            if (state.viewMode === 'split') renderSplitTerminals();
        }
    } catch (err) {
        showToast(`Failed to stop mission: ${err.message}`, 'error');
    }
}

async function stopAllMissions() {
    if (!confirm('Cancel all active scraping missions in the fleet?')) return;
    try {
        const resp = await fetch('/api/jobs/stop-all', { method: 'POST' });
        if (resp.ok) {
            showToast('All active missions stopped', 'warning');
            state.jobs.forEach(j => { if (j.status === 'running') j.status = 'cancelled'; });
            renderFleetDeck();
            updateFleetTelemetry();
            if (state.viewMode === 'split') renderSplitTerminals();
        }
    } catch (err) {
        showToast(`Error stopping all: ${err.message}`, 'error');
    }
}
window.stopMission = stopMission;
window.stopAllMissions = stopAllMissions;

// ══════════════════════════════════════════════════════
// Active Fleet Deck & Telemetry Engine
// ══════════════════════════════════════════════════════
function renderFleetDeck() {
    const list = elements.fleetMissionsList;
    if (!list) return;

    const runningJobs = Array.from(state.jobs.values()).filter(j => j.status === 'running');
    const recentJobs = Array.from(state.jobs.values()).filter(j => j.status !== 'running').slice(-3);
    const displayedJobs = [...runningJobs, ...recentJobs];

    if (elements.fleetCountBadge) {
        elements.fleetCountBadge.textContent = `${runningJobs.length} Active`;
    }

    if (elements.btnStopAllJobs) {
        elements.btnStopAllJobs.classList.toggle('hidden', runningJobs.length === 0);
    }

    if (displayedJobs.length === 0) {
        list.innerHTML = `
            <div class="placeholder-view" style="padding: 16px; font-size: 0.8rem; color: var(--text-dim);">
                No missions currently active. Configure and launch a scraping mission from the left panel to begin.
            </div>
        `;
        return;
    }

    list.innerHTML = displayedJobs.map(job => {
        const isRunning = job.status === 'running';
        const isFocused = state.selectedJobId === job.job_id;
        const targetsStr = (job.targets || []).join(', ') || 'Target';
        const stats = job.stats || {};
        const posts = stats.posts_scraped || 0;
        const comments = stats.comments_scraped || 0;
        const media = stats.media_downloaded || 0;

        let accentColor = 'var(--accent-emerald)';
        let statusBadgeClass = 'badge-info';
        let statusStyle = '';
        let statusLabel = 'ACTIVE';

        if (job.status === 'running') {
            accentColor = 'var(--accent-emerald)';
            statusBadgeClass = 'badge-info';
            statusStyle = 'style="background:rgba(16,185,129,0.15); color:var(--accent-emerald); border:1px solid rgba(16,185,129,0.3);"';
            statusLabel = 'RUNNING';
        } else if (job.status === 'completed') {
            accentColor = 'var(--accent-cyan)';
            statusBadgeClass = 'badge-info';
            statusStyle = 'style="background:rgba(56,189,248,0.15); color:var(--accent-cyan); border:1px solid rgba(56,189,248,0.3);"';
            statusLabel = 'COMPLETED';
        } else if (job.status === 'cancelled') {
            accentColor = 'var(--accent-amber)';
            statusBadgeClass = 'badge-warning';
            statusStyle = 'style="background:rgba(245,158,11,0.15); color:var(--accent-amber); border:1px solid rgba(245,158,11,0.3);"';
            statusLabel = 'CANCELLED';
        } else if (job.status === 'failed') {
            accentColor = 'var(--accent-rose)';
            statusBadgeClass = 'badge-error';
            statusStyle = 'style="background:rgba(244,63,94,0.15); color:var(--accent-rose); border:1px solid rgba(244,63,94,0.3);"';
            statusLabel = 'FAILED';
        }

        const platformSvg = getPlatformSvgSmall(job.platform);
        const percent = isRunning ? Math.min(95, Math.max(15, Math.round((posts / Math.max(1, posts + 5)) * 100))) : (job.status === 'completed' ? 100 : 0);

        return `
            <div class="fleet-mission-card ${isFocused ? 'active-focus' : ''}" onclick="focusJobTab('${escapeJs(job.job_id)}')">
                <div style="position:absolute; top:0; left:0; width:4px; height:100%; background:${accentColor}; border-radius:4px 0 0 4px;"></div>
                <div class="fleet-card-top" style="padding-left:4px;">
                    <div class="fleet-card-brand">
                        ${platformSvg}
                        <div style="display:flex; flex-direction:column;">
                            <span style="font-family:var(--font-mono); font-size:0.82rem; font-weight:700; color:var(--text-primary);">
                                ${job.target_type === 'hashtag' ? '#' : '@'}${escapeHtml(targetsStr)}
                            </span>
                            <span style="font-family:var(--font-mono); font-size:0.68rem; color:var(--text-dim);">
                                ID: #${escapeHtml(job.job_id)} // ${escapeHtml(job.platform.toUpperCase())}
                            </span>
                        </div>
                    </div>
                    <span class="log-badge ${statusBadgeClass}" ${statusStyle}>${escapeHtml(statusLabel)}</span>
                </div>

                <div style="display:flex; flex-direction:column; gap:4px; padding-left:4px; margin-top:2px;">
                    <div style="display:flex; justify-content:space-between; font-family:var(--font-mono); font-size:0.72rem; color:var(--text-secondary);">
                        <span>Extracted: ${posts} posts, ${comments} comments</span>
                        <span style="color:${accentColor}; font-weight:700;">${percent}%</span>
                    </div>
                    <div class="progress-bar-container" style="height:5px;">
                        <div class="progress-bar ${isRunning ? 'running' : ''}" style="width:${percent}%; background:${accentColor};"></div>
                    </div>
                </div>

                <div class="fleet-card-actions" style="padding-left:4px; margin-top:4px;">
                    <span style="font-family:var(--font-mono); font-size:0.72rem; color:var(--text-dim);">
                        ⚡ ${job.concurrency || 3} Workers // Media: ${media}
                    </span>
                    <div style="display:flex; gap:6px;">
                        <button type="button" class="btn btn-secondary btn-small" style="padding:2px 8px; font-size:0.7rem;" onclick="event.stopPropagation(); focusJobTab('${escapeJs(job.job_id)}')">Logs</button>
                        ${isRunning ? `<button type="button" class="btn btn-secondary btn-small" style="padding:2px 8px; font-size:0.7rem; color:var(--accent-rose);" onclick="event.stopPropagation(); stopMission('${escapeJs(job.job_id)}')">Stop</button>` : ''}
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

function updateFleetTelemetry() {
    let totalPosts = 0;
    let totalComments = 0;
    let totalMedia = 0;
    let totalActiveWorkers = 0;
    let runningCount = 0;

    state.jobs.forEach(job => {
        const stats = job.stats || {};
        totalPosts += (stats.posts_scraped || 0);
        totalComments += (stats.comments_scraped || 0);
        totalMedia += (stats.media_downloaded || 0);
        if (job.status === 'running') {
            runningCount++;
            totalActiveWorkers += (job.concurrency || 3);
        }
    });

    if (elements.statPosts) elements.statPosts.textContent = formatNumber(totalPosts);
    if (elements.statComments) elements.statComments.textContent = formatNumber(totalComments);
    if (elements.statMedia) elements.statMedia.textContent = formatNumber(totalMedia);
    if (elements.statWorkers) elements.statWorkers.textContent = String(totalActiveWorkers);

    const dot = elements.statusDot;
    const txt = elements.statusText;
    const headerTxt = elements.headerStatusText;

    if (runningCount > 0) {
        if (dot) dot.className = 'status-dot dot-running';
        if (txt) txt.textContent = `FLEET ACTIVE (${runningCount} MISSIONS)`;
        if (headerTxt) headerTxt.textContent = `FLEET ORCHESTRATING (${runningCount} RUNNING)`;
        if (elements.progressPosts) elements.progressPosts.classList.add('running');
    } else {
        if (dot) dot.className = 'status-dot dot-idle';
        if (txt) txt.textContent = 'FLEET READY';
        if (headerTxt) headerTxt.textContent = 'FLEET ORCHESTRATOR ONLINE';
        if (elements.progressPosts) elements.progressPosts.classList.remove('running');
    }
}

async function syncFleetJobs() {
    try {
        const resp = await fetch('/api/jobs');
        if (!resp.ok) return;
        const data = await resp.json();

        const running = data.running_jobs || [];
        const finished = data.finished_jobs || [];

        [...running, ...finished].forEach(job => {
            const existing = state.jobs.get(job.job_id);
            state.jobs.set(job.job_id, { ...(existing || {}), ...job });

            if (job.status === 'running' && !state.sockets.has(job.job_id)) {
                connectJobWebSocket(job.job_id);
            }
        });

        // State diffing: avoid expensive DOM teardown & rebuild if jobs/counts didn't change
        const checksum = running.map(j => `${j.job_id}:${j.status}:${j.stats?.posts_scraped || 0}:${j.stats?.comments_scraped || 0}`).join('|')
            + '::' + finished.map(j => `${j.job_id}:${j.status}`).join('|');
        if (checksum === state.lastFleetStateChecksum) {
            return;
        }
        state.lastFleetStateChecksum = checksum;

        renderFleetDeck();
        renderTerminalTabs();
        updateFleetTelemetry();
        if (state.viewMode === 'split') renderSplitTerminals();
    } catch (e) {
        // Silent sync fail
    }
}

// ══════════════════════════════════════════════════════
// WebSocket Multiplexed Log Streams
// ══════════════════════════════════════════════════════
function connectJobWebSocket(jobId) {
    if (state.sockets.has(jobId)) return;

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/${jobId}`;
    const ws = new WebSocket(wsUrl);

    state.sockets.set(jobId, ws);

    ws.onmessage = (event) => {
        try {
            const msg = JSON.parse(event.data);
            handleJobWsMessage(jobId, msg);
        } catch (e) {
            console.error('WS parse error:', e);
        }
    };

    ws.onclose = () => {
        state.sockets.delete(jobId);
        const job = state.jobs.get(jobId);
        if (job && job.status === 'running') {
            setTimeout(() => {
                const cur = state.jobs.get(jobId);
                if (cur && cur.status === 'running') connectJobWebSocket(jobId);
            }, 2500);
        }
    };
}

function scheduleFleetDeckRender() {
    if (state.fleetDeckDebounceTimer) return;
    state.fleetDeckDebounceTimer = setTimeout(() => {
        state.fleetDeckDebounceTimer = null;
        renderFleetDeck();
    }, 350);
}

function scheduleFleetTelemetryUpdate() {
    if (state.fleetTelemetryDebounceTimer) return;
    state.fleetTelemetryDebounceTimer = setTimeout(() => {
        state.fleetTelemetryDebounceTimer = null;
        updateFleetTelemetry();
    }, 250);
}

function handleJobWsMessage(jobId, msg) {
    const job = state.jobs.get(jobId);
    const platformName = job ? job.platform : '';
    const targetName = job ? (job.targets || [])[0] : '';

    if (msg.type === 'log') {
        const logItem = {
            jobId: jobId,
            platform: platformName,
            target: targetName,
            level: (msg.level || 'INFO').toUpperCase(),
            source: msg.source || 'core',
            message: msg.message || '',
            timestamp: msg.timestamp ? new Date(msg.timestamp).toLocaleTimeString() : new Date().toLocaleTimeString(),
        };

        // Append to specific job log buffer
        let jLogs = state.jobLogs.get(jobId);
        if (!jLogs) { jLogs = []; state.jobLogs.set(jobId, jLogs); }
        jLogs.push(logItem);
        if (jLogs.length > 2000) jLogs.shift();

        // Append to fleet stream
        state.fleetLogs.push(logItem);
        if (state.fleetLogs.length > 3000) state.fleetLogs.shift();

        // Update stats (debounced so rapid logs don't trigger constant layout reflows)
        if (msg.stats && job) {
            job.stats = msg.stats;
            scheduleFleetTelemetryUpdate();
            scheduleFleetDeckRender();
        }

        // Queue log item for high-performance batched rendering via requestAnimationFrame
        state.pendingLogQueue.push({ jobId, logItem });
        if (!state.logRafScheduled) {
            state.logRafScheduled = true;
            requestAnimationFrame(flushPendingLogs);
        }

    } else if (msg.type === 'complete') {
        if (job) {
            job.status = msg.status || 'completed';
            if (msg.stats) job.stats = msg.stats;
        }
        if (state.fleetDeckDebounceTimer) { clearTimeout(state.fleetDeckDebounceTimer); state.fleetDeckDebounceTimer = null; }
        if (state.fleetTelemetryDebounceTimer) { clearTimeout(state.fleetTelemetryDebounceTimer); state.fleetTelemetryDebounceTimer = null; }
        renderFleetDeck();
        updateFleetTelemetry();
        renderTerminalTabs();
        if (state.viewMode === 'split') renderSplitTerminals();
        loadDataTree();
    }
}

// ══════════════════════════════════════════════════════
// Terminal Multiplexer, Parallel Split View & Filtering
// ══════════════════════════════════════════════════════
function setupLogs() {
    if (elements.btnModeUnified) {
        elements.btnModeUnified.addEventListener('click', () => {
            state.viewMode = 'unified';
            elements.btnModeUnified.classList.add('active');
            elements.btnModeSplit.classList.remove('active');
            elements.logFeed.classList.remove('hidden');
            elements.splitLogGrid.classList.add('hidden');
            renderCurrentTerminalLogs();
        });
    }

    if (elements.btnModeSplit) {
        elements.btnModeSplit.addEventListener('click', () => {
            state.viewMode = 'split';
            elements.btnModeSplit.classList.add('active');
            elements.btnModeUnified.classList.remove('active');
            elements.logFeed.classList.add('hidden');
            elements.splitLogGrid.classList.remove('hidden');
            renderSplitTerminals();
        });
    }

    if (elements.logFeed) {
        // Create resume scroll button if needed
        let resumeBtn = $('#btn-resume-scroll');
        if (!resumeBtn && elements.logFeed.parentElement) {
            resumeBtn = document.createElement('button');
            resumeBtn.id = 'btn-resume-scroll';
            resumeBtn.type = 'button';
            resumeBtn.className = 'log-resume-scroll-btn hidden';
            resumeBtn.innerHTML = `
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <line x1="12" y1="5" x2="12" y2="19"></line>
                    <polyline points="19 12 12 19 5 12"></polyline>
                </svg>
                Auto-scroll paused (Click to jump to bottom)
            `;
            elements.logFeed.parentElement.appendChild(resumeBtn);
            resumeBtn.addEventListener('click', () => {
                state.userScrolledUp = false;
                resumeBtn.classList.add('hidden');
                elements.logFeed.scrollTo({ top: elements.logFeed.scrollHeight, behavior: 'smooth' });
            });
        }
        elements.btnResumeScroll = resumeBtn;

        elements.logFeed.addEventListener('scroll', () => {
            if (!state.autoScroll) return;
            const atBottom = isAtBottom(elements.logFeed, 45);
            if (!atBottom) {
                state.userScrolledUp = true;
                if (elements.btnResumeScroll) elements.btnResumeScroll.classList.remove('hidden');
            } else {
                state.userScrolledUp = false;
                if (elements.btnResumeScroll) elements.btnResumeScroll.classList.add('hidden');
            }
        });
    }

    if (elements.autoScrollChk) {
        elements.autoScrollChk.addEventListener('change', (e) => {
            state.autoScroll = e.target.checked;
            if (state.autoScroll) {
                state.userScrolledUp = false;
                if (elements.btnResumeScroll) elements.btnResumeScroll.classList.add('hidden');
                if (elements.logFeed) elements.logFeed.scrollTop = elements.logFeed.scrollHeight;
            } else {
                if (elements.btnResumeScroll) elements.btnResumeScroll.classList.add('hidden');
            }
        });
    }

    if (elements.btnClearLogs) {
        elements.btnClearLogs.addEventListener('click', () => {
            state.userScrolledUp = false;
            if (elements.btnResumeScroll) elements.btnResumeScroll.classList.add('hidden');
            if (state.viewMode === 'split') {
                state.jobLogs.clear();
                renderSplitTerminals();
            } else {
                elements.logFeed.innerHTML = '<div class="placeholder-view" style="padding:24px 0;"><span style="color:var(--text-dim);font-size:0.8rem;">Terminal logs cleared</span></div>';
                if (state.selectedJobId === 'all') {
                    state.fleetLogs = [];
                } else {
                    state.jobLogs.set(state.selectedJobId, []);
                }
            }
            showToast('Terminal logs cleared', 'info');
        });
    }

    async function copyToClipboard(text) {
        if (navigator.clipboard && window.isSecureContext) {
            try {
                await navigator.clipboard.writeText(text);
                return true;
            } catch (e) {
                // fall through to execCommand
            }
        }
        try {
            const textArea = document.createElement('textarea');
            textArea.value = text;
            textArea.style.position = 'fixed';
            textArea.style.left = '-999999px';
            textArea.style.top = '-999999px';
            textArea.setAttribute('readonly', '');
            document.body.appendChild(textArea);
            textArea.focus();
            textArea.select();
            const successful = document.execCommand('copy');
            document.body.removeChild(textArea);
            return successful;
        } catch (err) {
            return false;
        }
    }

    if (elements.btnCopyLogs) {
        elements.btnCopyLogs.addEventListener('click', async () => {
            const logsToCopy = state.selectedJobId === 'all'
                ? state.fleetLogs
                : (state.jobLogs.get(state.selectedJobId) || []);

            if (!logsToCopy || logsToCopy.length === 0) {
                showToast('No logs to copy', 'info');
                return;
            }

            const text = logsToCopy.map(l => `[${l.timestamp}] [${l.level}] [${l.platform ? l.platform.toUpperCase() : ''} #${l.jobId || ''}] ${l.message}`).join('\n');
            const ok = await copyToClipboard(text);
            if (ok) {
                showToast(`Copied ${logsToCopy.length} log lines to clipboard!`, 'success');
            } else {
                showToast('Failed to copy logs', 'error');
            }
        });
    }

    elements.logFilterBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            elements.logFilterBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            state.activeLogFilter = btn.dataset.level;
            if (state.viewMode === 'unified') {
                renderCurrentTerminalLogs();
            } else {
                renderSplitTerminals();
            }
        });
    });
}

function renderTerminalTabs() {
    const strip = elements.terminalJobTabs;
    if (!strip) return;

    let tabsHtml = `<button type="button" class="term-job-tab ${state.selectedJobId === 'all' ? 'active' : ''}" onclick="focusJobTab('all')">Fleet Stream (All Active Scrapes)</button>`;

    state.jobs.forEach(job => {
        const isSel = state.selectedJobId === job.job_id;
        const targetStr = (job.targets || [])[0] || 'target';
        tabsHtml += `
            <button type="button" class="term-job-tab ${isSel ? 'active' : ''}" onclick="focusJobTab('${escapeJs(job.job_id)}')">
                <span style="text-transform:capitalize;">${escapeHtml(job.platform)}</span> #${escapeHtml(job.job_id)} (@${escapeHtml(targetStr)})
            </button>
        `;
    });

    strip.innerHTML = tabsHtml;
}

window.focusJobTab = async function(jobId) {
    state.selectedJobId = jobId;
    renderTerminalTabs();
    renderFleetDeck();

    if (state.viewMode === 'split' && jobId !== 'all') {
        state.viewMode = 'unified';
        if (elements.btnModeUnified) elements.btnModeUnified.classList.add('active');
        if (elements.btnModeSplit) elements.btnModeSplit.classList.remove('active');
        if (elements.logFeed) elements.logFeed.classList.remove('hidden');
        if (elements.splitLogGrid) elements.splitLogGrid.classList.add('hidden');
    }

    // If viewing specific job, fetch complete log buffer from server
    if (jobId !== 'all') {
        try {
            const resp = await fetch(`/api/jobs/${jobId}/logs`);
            if (resp.ok) {
                const data = await resp.json();
                const rawLogs = data.logs || [];
                const normalized = rawLogs.map(l => ({
                    jobId: jobId,
                    platform: data.platform || '',
                    target: (data.targets || [])[0] || '',
                    level: (l.level || 'INFO').toUpperCase(),
                    source: l.source || 'core',
                    message: l.message || '',
                    timestamp: l.timestamp ? new Date(l.timestamp).toLocaleTimeString() : new Date().toLocaleTimeString(),
                }));
                state.jobLogs.set(jobId, normalized);
            }
        } catch (e) {
            // Ignore fetch error
        }
    }

    renderCurrentTerminalLogs();
};

function renderCurrentTerminalLogs() {
    const feed = elements.logFeed;
    if (!feed) return;
    feed.innerHTML = '';
    state.userScrolledUp = false;
    if (elements.btnResumeScroll) elements.btnResumeScroll.classList.add('hidden');

    if (state.selectedJobId !== 'all') {
        const job = state.jobs.get(state.selectedJobId);
        const targetStr = job ? (job.targets || []).join(', ') : '';
        const platStr = job ? job.platform.toUpperCase() : 'MISSION';

        const headerDiv = document.createElement('div');
        headerDiv.style.cssText = 'background:rgba(56,189,248,0.1); border:1px solid var(--border-accent); border-radius:4px; padding:6px 12px; margin-bottom:8px; display:flex; justify-content:space-between; align-items:center;';
        headerDiv.innerHTML = `
            <span style="font-size:0.75rem; color:var(--text-primary);">
                Logs for <strong>${escapeHtml(platStr)}</strong>: <code>@${escapeHtml(targetStr)}</code> (Mission #${escapeHtml(state.selectedJobId)})
            </span>
            <button type="button" class="btn btn-secondary btn-small" style="padding:2px 8px; font-size:0.7rem;" onclick="focusJobTab('all')">← Back to Fleet Stream</button>
        `;
        feed.appendChild(headerDiv);
    }

    const logsSource = state.selectedJobId === 'all'
        ? state.fleetLogs
        : (state.jobLogs.get(state.selectedJobId) || []);

    const filtered = state.activeLogFilter === 'ALL'
        ? logsSource
        : logsSource.filter(l => l.level === state.activeLogFilter);

    if (filtered.length === 0) {
        const emptyMsg = document.createElement('div');
        emptyMsg.style.cssText = 'color:var(--text-dim); font-size:0.75rem; padding:12px; text-align:center; font-family:var(--font-mono);';
        emptyMsg.textContent = state.selectedJobId === 'all' 
            ? 'Waiting for terminal activity...' 
            : `No recorded logs found for mission #${state.selectedJobId}.`;
        feed.appendChild(emptyMsg);
        return;
    }

    const maxInitial = 250;
    const toRender = filtered.slice(-maxInitial);
    const frag = document.createDocumentFragment();

    if (filtered.length > maxInitial) {
        const notice = document.createElement('div');
        notice.className = 'truncated-log-badge';
        notice.textContent = `Showing latest ${maxInitial} of ${filtered.length} logs in active buffer (click 'Copy' for full export)`;
        frag.appendChild(notice);
    }

    for (let i = 0; i < toRender.length; i++) {
        frag.appendChild(createLogLineElement(toRender[i], feed));
    }
    feed.appendChild(frag);

    if (state.autoScroll) {
        feed.scrollTop = feed.scrollHeight;
    }
}

function renderSplitTerminals() {
    const grid = elements.splitLogGrid;
    if (!grid) return;

    const displayedJobs = Array.from(state.jobs.values()).slice(-6);

    if (displayedJobs.length === 0) {
        grid.innerHTML = '<div class="placeholder-view" style="padding:20px; color:var(--text-dim);">No active scraping jobs to display in split view.</div>';
        return;
    }

    grid.innerHTML = displayedJobs.map(job => {
        const targetStr = (job.targets || []).join(', ') || 'Target';
        const isRunning = job.status === 'running';

        return `
            <div class="split-terminal-card">
                <div class="split-term-header">
                    <div style="display:flex; align-items:center; gap:6px;">
                        <span style="width:8px; height:8px; border-radius:50%; background:${isRunning ? 'var(--accent-emerald)' : 'var(--text-dim)'};"></span>
                        <strong style="text-transform:capitalize; color:var(--accent-cyan);">${escapeHtml(job.platform)}</strong>
                        <span style="color:var(--text-secondary);">#${escapeHtml(job.job_id)} (@${escapeHtml(targetStr)})</span>
                    </div>
                    <div style="display:flex; gap:6px;">
                        ${isRunning ? `<button type="button" class="btn btn-secondary btn-small" style="padding:1px 6px; font-size:0.68rem; color:var(--accent-rose);" onclick="event.stopPropagation(); stopMission('${escapeJs(job.job_id)}')">Stop</button>` : ''}
                    </div>
                </div>
                <div id="split-feed-${escapeHtml(job.job_id)}" class="split-term-feed"></div>
            </div>
        `;
    }).join('');

    // Populate each split feed with its buffered logs (capped at 60 items)
    displayedJobs.forEach(job => {
        const feedEl = document.getElementById(`split-feed-${job.job_id}`);
        if (feedEl) {
            const jLogs = state.jobLogs.get(job.job_id) || [];
            const filtered = state.activeLogFilter === 'ALL'
                ? jLogs
                : jLogs.filter(l => l.level === state.activeLogFilter);

            const frag = document.createDocumentFragment();
            const toRender = filtered.slice(-60);
            for (let i = 0; i < toRender.length; i++) {
                frag.appendChild(createLogLineElement(toRender[i], feedEl));
            }
            feedEl.appendChild(frag);
            if (state.autoScroll) {
                feedEl.scrollTop = feedEl.scrollHeight;
            }
        }
    });
}

function createLogLineElement(logItem, container) {
    const line = document.createElement('div');
    line.className = 'log-line';

    const badgeClass = {
        INFO: 'badge-info',
        WARNING: 'badge-warning',
        ERROR: 'badge-error',
        DEBUG: 'badge-debug',
    }[logItem.level] || 'badge-info';

    // Show platform tag in unified fleet view
    const platformPill = (logItem.platform && container === elements.logFeed)
        ? `<span style="font-family:var(--font-mono); font-size:0.66rem; background:rgba(56,189,248,0.12); color:var(--accent-cyan); padding:1px 5px; border-radius:3px; margin-right:4px; font-weight:600;">[${escapeHtml(logItem.platform.toUpperCase())} #${escapeHtml(logItem.jobId || '')}]</span>`
        : (logItem.jobId ? `<span style="font-family:var(--font-mono); font-size:0.68rem; color:var(--text-dim); margin-right:4px;">#${escapeHtml(logItem.jobId)}</span>` : '');

    line.innerHTML = `
        <span class="log-ts">${escapeHtml(logItem.timestamp)}</span>
        <span class="log-badge ${badgeClass}">${escapeHtml(logItem.level)}</span>
        ${platformPill}
        <span class="log-msg ${logItem.level.toLowerCase()}">${escapeHtml(logItem.message)}</span>
    `;
    return line;
}

function flushPendingLogs() {
    state.logRafScheduled = false;
    if (!state.pendingLogQueue.length) return;

    const items = state.pendingLogQueue;
    state.pendingLogQueue = [];

    if (state.viewMode === 'unified' && elements.logFeed) {
        const frag = document.createDocumentFragment();
        let appendedCount = 0;

        for (let i = 0; i < items.length; i++) {
            const { logItem, jobId } = items[i];
            if (state.selectedJobId === 'all' || state.selectedJobId === jobId) {
                if (state.activeLogFilter === 'ALL' || state.activeLogFilter === logItem.level) {
                    frag.appendChild(createLogLineElement(logItem, elements.logFeed));
                    appendedCount++;
                }
            }
        }

        if (appendedCount > 0) {
            elements.logFeed.appendChild(frag);

            // Trim DOM to maxTerminalDomLines (sliding window)
            while (elements.logFeed.children.length > state.maxTerminalDomLines) {
                elements.logFeed.removeChild(elements.logFeed.firstElementChild);
            }

            if (state.autoScroll && !state.userScrolledUp) {
                elements.logFeed.scrollTop = elements.logFeed.scrollHeight;
            }
        }
    } else if (state.viewMode === 'split') {
        const byJob = new Map();
        for (let i = 0; i < items.length; i++) {
            const { logItem, jobId } = items[i];
            if (!byJob.has(jobId)) byJob.set(jobId, []);
            byJob.get(jobId).push(logItem);
        }

        byJob.forEach((jobLogs, jobId) => {
            const feed = document.getElementById(`split-feed-${jobId}`);
            if (!feed) return;
            const frag = document.createDocumentFragment();
            let count = 0;
            for (let j = 0; j < jobLogs.length; j++) {
                const item = jobLogs[j];
                if (state.activeLogFilter === 'ALL' || state.activeLogFilter === item.level) {
                    frag.appendChild(createLogLineElement(item, feed));
                    count++;
                }
            }
            if (count > 0) {
                feed.appendChild(frag);
                while (feed.children.length > 100) {
                    feed.removeChild(feed.firstElementChild);
                }
                if (state.autoScroll && isAtBottom(feed, 45)) {
                    feed.scrollTop = feed.scrollHeight;
                }
            }
        });
    }
}

function appendLogDom(logItem, container) {
    if (!container) return;
    const line = createLogLineElement(logItem, container);
    container.appendChild(line);

    const limit = (container === elements.logFeed) ? state.maxTerminalDomLines : 100;
    while (container.children.length > limit) {
        container.removeChild(container.firstElementChild);
    }

    if (state.autoScroll) {
        if (container === elements.logFeed) {
            if (!state.userScrolledUp) {
                container.scrollTop = container.scrollHeight;
            }
        } else if (isAtBottom(container, 45)) {
            container.scrollTop = container.scrollHeight;
        }
    }
}

// ══════════════════════════════════════════════════════
// Data Vault / Browser
// ══════════════════════════════════════════════════════
function setupDataVault() {
    // Global FTS5 & Entity Search bindings
    let currentEntityFilter = '';

    if (elements.btnGlobalFtsSearch) {
        elements.btnGlobalFtsSearch.addEventListener('click', () => {
            triggerGlobalVaultSearch();
        });
    }

    if (elements.globalFtsInput) {
        elements.globalFtsInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                triggerGlobalVaultSearch();
            }
        });
    }

    if (elements.btnGlobalFtsClear) {
        elements.btnGlobalFtsClear.addEventListener('click', () => {
            if (elements.globalFtsInput) elements.globalFtsInput.value = '';
            if (elements.globalFtsPlatform) elements.globalFtsPlatform.value = '';
            currentEntityFilter = '';
            elements.vaultEntityChips?.querySelectorAll('.entity-filter-chip').forEach(c => {
                c.classList.toggle('active', c.dataset.entity === '');
            });
            if (elements.dataMainContent) {
                elements.dataMainContent.innerHTML = `
                    <div class="placeholder-view">
                        <svg class="placeholder-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path></svg>
                        <h3>Select an Archive Target</h3>
                        <p>Choose a scraped profile or hashtag from the sidebar, or run a search above.</p>
                    </div>
                `;
            }
        });
    }

    if (elements.vaultEntityChips) {
        elements.vaultEntityChips.addEventListener('click', (e) => {
            const chip = e.target.closest('.entity-filter-chip');
            if (!chip) return;
            elements.vaultEntityChips.querySelectorAll('.entity-filter-chip').forEach(c => c.classList.remove('active'));
            chip.classList.add('active');
            currentEntityFilter = chip.dataset.entity || '';
            triggerGlobalVaultSearch();
        });
    }

    async function triggerGlobalVaultSearch() {
        const query = elements.globalFtsInput?.value.trim() || '';
        const platform = elements.globalFtsPlatform?.value || '';
        const entityType = currentEntityFilter;

        if (!query && !entityType && !platform) {
            return;
        }

        if (!elements.dataMainContent) return;
        elements.dataMainContent.innerHTML = `
            <div class="placeholder-view" style="padding: 40px;">
                <div class="spinner" style="margin: 0 auto 12px; width: 28px; height: 28px; border: 3px solid rgba(56, 189, 248, 0.2); border-top-color: var(--accent-cyan); border-radius: 50%; animation: spin 0.8s linear infinite;"></div>
                <p>Searching cross-platform FTS5 vault archives...</p>
            </div>
        `;

        try {
            const params = new URLSearchParams();
            if (query) params.set('q', query);
            if (platform) params.set('platform', platform);
            if (entityType) params.set('entity_type', entityType);
            params.set('limit', '80');

            const res = await fetch(`/api/vault/search?${params.toString()}`);
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data = await res.json();
            renderGlobalSearchResults(data, query, entityType);
        } catch (err) {
            elements.dataMainContent.innerHTML = `
                <div class="placeholder-view" style="padding: 40px; color: var(--accent-rose);">
                    <p>Search failed: ${escapeHtml(err.message)}</p>
                </div>
            `;
        }
    }

    function renderGlobalSearchResults(data, query, entityType) {
        if (!elements.dataMainContent) return;
        const total = data.total || 0;
        const results = data.results || [];

        let headerHtml = `
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; border-bottom: 1px solid var(--border-color); padding-bottom: 14px;">
                <div>
                    <h3 style="margin: 0; font-size: 16px; font-weight: 600;">
                        Found <span style="color: var(--accent-cyan);">${total}</span> results
                        ${query ? ` for <span style="color: #fff; font-family: var(--font-mono);">"${escapeHtml(query)}"</span>` : ''}
                        ${entityType ? ` with entity <span class="badge" style="background: rgba(56, 189, 248, 0.15); color: var(--accent-cyan);">${escapeHtml(entityType)}</span>` : ''}
                    </h3>
                </div>
                <span style="font-size: 11px; opacity: 0.6; font-family: var(--font-mono);">FTS5 Instant Index</span>
            </div>
        `;

        if (results.length === 0) {
            elements.dataMainContent.innerHTML = headerHtml + `
                <div class="placeholder-view" style="padding: 40px;">
                    <p>No matching evidence or posts found.</p>
                </div>
            `;
            return;
        }

        let cardsHtml = '<div class="posts-grid" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px;">';
        for (const r of results) {
            cardsHtml += `
                <article class="post-card glass-card" data-platform="${escapeHtml(r.platform)}" data-target="${escapeHtml(r.target)}" data-post-id="${escapeHtml(r.post_id)}" style="cursor: pointer; padding: 14px; border: 1px solid rgba(255,255,255,0.08); transition: transform 0.2s, border-color 0.2s;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <div style="display: flex; gap: 6px; align-items: center;">
                            <span class="tree-badge badge-${escapeHtml(r.platform)}">${escapeHtml(r.platform.toUpperCase())}</span>
                            <span style="font-size: 12px; font-weight: 600; color: var(--accent-cyan);">@${escapeHtml(r.target)}</span>
                        </div>
                        <span style="font-size: 10px; opacity: 0.6; font-family: var(--font-mono);">${r.posted_at ? escapeHtml(r.posted_at.split('T')[0]) : ''}</span>
                    </div>
                    <div class="post-caption" style="font-size: 12px; line-height: 1.5; margin-bottom: 10px; max-height: 75px; overflow: hidden;">
                        ${r.snippet || escapeHtml(r.caption || '')}
                    </div>
                    ${r.entities ? `
                        <div style="font-size: 10px; font-family: var(--font-mono); color: var(--accent-amber); background: rgba(245, 158, 11, 0.1); padding: 4px 6px; border-radius: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-bottom: 8px;">
                            ${escapeHtml(r.entities)}
                        </div>
                    ` : ''}
                    <div style="font-size: 10px; opacity: 0.5; font-family: var(--font-mono);">
                        ID: ${escapeHtml(r.post_id)} &bull; Click to open &rarr;
                    </div>
                </article>
            `;
        }
        cardsHtml += '</div>';

        elements.dataMainContent.innerHTML = headerHtml + cardsHtml;
    }

    if (elements.vaultSearchInput) {
        elements.vaultSearchInput.addEventListener('input', (e) => {
            const query = e.target.value.toLowerCase().trim();
            const nodes = elements.dataTree?.querySelectorAll('.tree-node') || [];
            nodes.forEach(node => {
                const items = node.querySelectorAll('.tree-item');
                let hasMatch = false;
                items.forEach(item => {
                    const text = item.textContent.toLowerCase();
                    const match = !query || text.includes(query);
                    item.style.display = match ? 'flex' : 'none';
                    if (match) hasMatch = true;
                });
                const childContainer = node.querySelector('.tree-children');
                const arrow = node.querySelector('.tree-arrow');
                if (query) {
                    node.style.display = hasMatch ? 'block' : 'none';
                    if (hasMatch && childContainer) {
                        childContainer.classList.remove('collapsed');
                        if (arrow) arrow.textContent = '▾';
                    }
                } else {
                    node.style.display = 'block';
                }
            });
        });
    }

    // Delegated click listener for post cards and back navigation in Data Vault
    if (elements.dataMainContent) {
        elements.dataMainContent.addEventListener('click', (e) => {
            const postCard = e.target.closest('.post-card');
            if (postCard) {
                const plat = postCard.dataset.platform;
                const target = postCard.dataset.target;
                const postId = postCard.dataset.postId;
                if (plat && target && postId) {
                    loadPostDetail(plat, target, postId);
                }
                return;
            }

            const backBtn = e.target.closest('.detail-nav-back');
            if (backBtn) {
                const plat = backBtn.dataset.platform;
                const target = backBtn.dataset.target;
                const hasProfile = backBtn.dataset.hasProfile === 'true';
                if (plat && target) {
                    loadTargetView(plat, { name: target, has_profile: hasProfile, post_count: 0 });
                }
            }
        });
    }
}

async function loadDataTree() {
    const tree = elements.dataTree;
    if (!tree) return;
    tree.innerHTML = '<div class="placeholder-view" style="padding:20px 0;"><span>Scanning archives...</span></div>';

    try {
        const resp = await fetch('/api/data/platforms');
        const platforms = await resp.json();

        if (!platforms.length) {
            tree.innerHTML = '<div class="placeholder-view" style="padding:20px 0;"><span>No scraped data archives yet</span></div>';
            return;
        }

        tree.innerHTML = '';

        for (const platform of platforms) {
            const platformNode = document.createElement('div');
            platformNode.className = 'tree-node';

            const header = document.createElement('div');
            header.className = 'tree-header';
            header.innerHTML = `
                <div class="tree-header-left">
                    <span style="font-weight:700; text-transform:capitalize; color:var(--text-primary);">${escapeHtml(platform)}</span>
                </div>
                <span class="tree-arrow" style="color:var(--text-dim); font-size:0.75rem;">▾</span>
            `;

            const childContainer = document.createElement('div');
            childContainer.className = 'tree-children';

            header.addEventListener('click', () => {
                childContainer.classList.toggle('collapsed');
                header.querySelector('.tree-arrow').textContent = childContainer.classList.contains('collapsed') ? '▸' : '▾';
            });

            try {
                const tResp = await fetch(`/api/data/${platform}`);
                const targets = await tResp.json();

                for (const t of targets) {
                    const targetEl = document.createElement('div');
                    targetEl.className = 'tree-item';
                    targetEl.dataset.platform = platform;
                    targetEl.dataset.target = t.name;
                    const rawDisplayName = t.display_name || (t.type === 'profile' ? `@${t.name}` : `#${t.name}`);
                    targetEl.innerHTML = `
                        <span>${escapeHtml(rawDisplayName)}</span>
                        <span class="tree-badge">${escapeHtml(String(t.post_count))} posts</span>
                    `;
                    targetEl.addEventListener('click', () => {
                        $$('.tree-item').forEach(el => el.classList.remove('active'));
                        targetEl.classList.add('active');
                        loadTargetView(platform, t);
                    });
                    childContainer.appendChild(targetEl);
                }
            } catch (e) {
                childContainer.innerHTML = '<div style="font-size:0.75rem; color:var(--text-dim); padding:4px 8px;">Failed to load targets</div>';
            }

            platformNode.appendChild(header);
            platformNode.appendChild(childContainer);
            tree.appendChild(platformNode);
        }
    } catch (err) {
        tree.innerHTML = '<div class="placeholder-view" style="padding:20px 0;"><span>Failed to load archive index</span></div>';
    }
}
window.loadDataTree = loadDataTree;

async function loadTargetView(platform, targetInfo) {
    window.loadTargetView = loadTargetView;
    const content = elements.dataMainContent;
    content.innerHTML = '<div class="placeholder-view"><svg class="placeholder-icon" style="animation:beacon-pulse 1s infinite;" viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg><p>Fetching archive data...</p></div>';

    // Synchronize active tree item
    $$('.tree-item').forEach(el => {
        if (el.dataset.platform === platform && el.dataset.target === targetInfo.name) {
            el.classList.add('active');
        } else {
            el.classList.remove('active');
        }
    });

    try {
        let profileHtml = '';
        if (targetInfo.has_profile) {
            try {
                const pResp = await fetch(`/api/data/${platform}/${targetInfo.name}/profile`);
                if (pResp.ok) {
                    const profile = await pResp.json();
                    profileHtml = renderProfileCard(profile, platform, targetInfo.name);
                }
            } catch (e) {
                // Ignore missing profile
            }
        }

        // Fetch Stories & Highlights
        let storiesHtml = '';
        try {
            const sResp = await fetch(`/api/data/${platform}/${targetInfo.name}/stories`);
            if (sResp.ok) {
                const sData = await sResp.json();
                if (sData && sData.stories && sData.stories.length > 0) {
                    storiesHtml = `
                        <div class="target-profile-card" style="margin-top:14px;">
                            <h3 style="font-size:0.92rem; font-weight:700; color:var(--accent-cyan); margin-bottom:10px; display:flex; align-items:center; gap:8px;">
                                ⏳ Active 24h Stories (${sData.stories.length})
                            </h3>
                            <div style="display:flex; gap:12px; overflow-x:auto; padding-bottom:8px;">
                                ${sData.stories.map(s => {
                                    const src = s.media_url_local || s.media_url;
                                    const isVid = s.media_type === 'video';
                                    return `
                                        <div style="min-width:140px; max-width:140px; border-radius:8px; overflow:hidden; background:rgba(0,0,0,0.4); border:1px solid var(--border-subtle); display:flex; flex-direction:column;">
                                            <div style="height:190px; position:relative; background:#111;">
                                                ${isVid ? `<video src="${src}" controls style="width:100%; height:100%; object-fit:cover;"></video>` : `<img src="${src}" style="width:100%; height:100%; object-fit:cover;" onerror="this.src=''">`}
                                                <span style="position:absolute; top:6px; left:6px; background:rgba(0,0,0,0.7); font-size:0.6rem; padding:2px 5px; border-radius:4px; font-family:var(--font-mono); color:#fff;">${s.media_type.toUpperCase()}</span>
                                            </div>
                                            <div style="padding:6px 8px; font-size:0.7rem; color:var(--text-dim);">
                                                ${s.posted_at ? new Date(s.posted_at).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'}) : 'Active'}
                                            </div>
                                        </div>
                                    `;
                                }).join('')}
                            </div>
                        </div>
                    `;
                }
            }
        } catch (se) {}

        let highlightsHtml = '';
        try {
            const hResp = await fetch(`/api/data/${platform}/${targetInfo.name}/highlights`);
            if (hResp.ok) {
                const hData = await hResp.json();
                if (hData && hData.highlights && hData.highlights.length > 0) {
                    highlightsHtml = `
                        <div class="target-profile-card" style="margin-top:14px;">
                            <h3 style="font-size:0.92rem; font-weight:700; color:var(--accent-amber); margin-bottom:10px; display:flex; align-items:center; gap:8px;">
                                🌟 Curated Highlight Albums (${hData.highlights.length})
                            </h3>
                            <div style="display:flex; gap:14px; overflow-x:auto; padding-bottom:8px;">
                                ${hData.highlights.map(hl => {
                                    return `
                                        <div style="min-width:130px; max-width:130px; text-align:center;">
                                            <div style="width:72px; height:72px; border-radius:50%; overflow:hidden; margin:0 auto 6px; border:2px solid var(--accent-amber); background:rgba(0,0,0,0.5);">
                                                ${hl.cover_media_url ? `<img src="${hl.cover_media_url}" style="width:100%; height:100%; object-fit:cover;">` : `<div style="display:flex; align-items:center; justify-content:center; height:100%; font-size:1.2rem;">🌟</div>`}
                                            </div>
                                            <span style="font-size:0.78rem; font-weight:700; color:var(--text-primary); display:block; text-overflow:ellipsis; overflow:hidden; white-space:nowrap;">${escapeHtml(hl.title || 'Highlight')}</span>
                                            <span style="font-size:0.68rem; color:var(--text-dim);">${hl.media_count || (hl.stories ? hl.stories.length : 0)} items</span>
                                        </div>
                                    `;
                                }).join('')}
                            </div>
                        </div>
                    `;
                }
            }
        } catch (he) {}

        // Fetch Followers / Following Network
        let networkHtml = '';
        try {
            const flwResp = await fetch(`/api/data/${platform}/${targetInfo.name}/network/followers`);
            const flgResp = await fetch(`/api/data/${platform}/${targetInfo.name}/network/following`);
            const flwData = flwResp.ok ? await flwResp.json() : null;
            const flgData = flgResp.ok ? await flgResp.json() : null;
            const totalNet = (flwData?.count || 0) + (flgData?.count || 0);

            if (totalNet > 0) {
                const allNetUsers = [...(flwData?.users || []), ...(flgData?.users || [])];
                networkHtml = `
                    <div class="target-profile-card" style="margin-top:14px;">
                        <h3 style="font-size:0.92rem; font-weight:700; color:var(--accent-emerald); margin-bottom:10px; display:flex; align-items:center; gap:8px;">
                            👥 Network Dossiers (Followers: ${flwData?.count || 0} | Following: ${flgData?.count || 0})
                        </h3>
                        <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(220px, 1fr)); gap:10px; max-height:280px; overflow-y:auto; padding-right:4px;">
                            ${allNetUsers.slice(0, 40).map(u => {
                                const rawUname = (u.username || '').trim();
                                const userHandle = rawUname ? `@${escapeHtml(rawUname)}` : escapeHtml(u.full_name || u.user_id || 'anonymous');
                                const displayName = escapeHtml(u.full_name || u.username || 'User');
                                const relBadge = u.relationship_type === 'following' ? 'Following' : 'Follower';
                                return `
                                <div style="display:flex; align-items:center; gap:8px; background:rgba(0,0,0,0.3); padding:6px 10px; border-radius:6px; border:1px solid var(--border-subtle);">
                                    <div style="width:32px; height:32px; border-radius:50%; overflow:hidden; background:rgba(255,255,255,0.1); flex-shrink:0;">
                                        ${u.profile_pic_url ? `<img src="${u.profile_pic_url}" style="width:100%; height:100%; object-fit:cover;" onerror="this.style.display='none'">` : ''}
                                    </div>
                                    <div style="overflow:hidden; flex-grow:1;">
                                        <div style="display:flex; justify-content:space-between; align-items:center; gap:4px;">
                                            <div style="font-size:0.75rem; font-weight:700; color:var(--text-primary); text-overflow:ellipsis; overflow:hidden; white-space:nowrap;">${userHandle}</div>
                                            <span style="font-size:0.58rem; padding:1px 4px; border-radius:3px; background:rgba(255,255,255,0.06); color:var(--text-dim); flex-shrink:0;">${relBadge}</span>
                                        </div>
                                        <div style="font-size:0.65rem; color:var(--text-dim); text-overflow:ellipsis; overflow:hidden; white-space:nowrap;">${displayName}</div>
                                    </div>
                                </div>
                                `;
                            }).join('')}
                        </div>
                    </div>
                `;
            }
        } catch (ne) {}

        const postsResp = await fetch(`/api/data/${platform}/${targetInfo.name}/posts`);
        const posts = await postsResp.json();

        window._currentVaultPosts = posts;
        window._filteredVaultPosts = posts;
        window._currentVaultPlatform = platform;
        window._currentVaultTarget = targetInfo.name;
        window._currentVaultRenderedCount = Math.min(60, posts.length);

        let postsHtml = '';
        if (posts.length) {
            const initialChunk = posts.slice(0, window._currentVaultRenderedCount);
            const hasMore = posts.length > window._currentVaultRenderedCount;
            postsHtml = `
                <div class="vault-toolbar">
                    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                        <h3 style="font-size:0.95rem; font-weight:700; margin:0;">
                            Captured Posts (<span id="vault-posts-count">${posts.length}</span>)
                        </h3>
                        <input type="text" id="vault-post-search-input" class="vault-post-search" placeholder="Filter captions / text..." oninput="filterVaultPosts()">
                        <select id="vault-post-type-filter" class="select-control" style="padding:4px 8px; font-size:0.75rem; width:100px;" onchange="filterVaultPosts()">
                            <option value="all">All Types</option>
                            <option value="image">Photos</option>
                            <option value="video">Videos</option>
                        </select>
                        <select id="vault-post-sort" class="select-control" style="padding:4px 8px; font-size:0.75rem; width:120px;" onchange="filterVaultPosts()">
                            <option value="newest">Newest First</option>
                            <option value="oldest">Oldest First</option>
                            <option value="most_likes">Most Likes</option>
                            <option value="most_comments">Most Comments</option>
                        </select>
                    </div>
                    <div class="vault-toolbar-actions">
                        <a href="/api/data/${encodeURIComponent(platform)}/${encodeURIComponent(targetInfo.name)}/export" download class="btn btn-secondary btn-small" style="font-size:0.74rem; display:inline-flex; align-items:center; gap:6px;">
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>
                            Export Full Dossier (.JSON)
                        </a>
                    </div>
                </div>
                <div class="posts-grid">
                    ${initialChunk.map(p => renderPostCard(p, platform, targetInfo.name)).join('')}
                </div>
                ${hasMore ? `
                    <div id="posts-load-more-container" class="load-more-container">
                        <button type="button" class="btn-load-more" onclick="loadMoreVaultPosts()">
                            <span>Load More Captured Posts (+30)</span>
                            <span style="font-size:0.75rem; opacity:0.8;">(${window._currentVaultRenderedCount} of ${posts.length})</span>
                        </button>
                    </div>
                ` : ''}
            `;
        } else {
            postsHtml = `
                <div class="placeholder-view" style="padding:40px 0;">
                    <p>No captured post records found in this archive.</p>
                </div>
            `;
        }

        content.innerHTML = `
            ${profileHtml}
            ${storiesHtml}
            ${highlightsHtml}
            ${networkHtml}
            ${postsHtml}
        `;

        // Progressive autoload via IntersectionObserver
        const sentinel = document.getElementById('posts-load-more-container');
        if (sentinel && 'IntersectionObserver' in window) {
            const obs = new IntersectionObserver((entries) => {
                if (entries[0] && entries[0].isIntersecting) {
                    window.loadMoreVaultPosts();
                }
            }, { rootMargin: '200px' });
            obs.observe(sentinel);
        }

    } catch (err) {
        content.innerHTML = `<div class="placeholder-view"><p style="color:var(--accent-rose);">Failed to load target data: ${escapeHtml(err.message)}</p></div>`;
    }
}

window.filterVaultPosts = function() {
    if (!window._currentVaultPosts) return;
    const searchInput = document.getElementById('vault-post-search-input');
    const typeSelect = document.getElementById('vault-post-type-filter');
    const sortSelect = document.getElementById('vault-post-sort');
    const countSpan = document.getElementById('vault-posts-count');
    const grid = document.querySelector('.posts-grid');
    const loadMoreBox = document.getElementById('posts-load-more-container');

    const query = (searchInput ? searchInput.value : '').toLowerCase().trim();
    const typeVal = typeSelect ? typeSelect.value : 'all';
    const sortVal = sortSelect ? sortSelect.value : 'newest';

    let filtered = window._currentVaultPosts.slice();

    if (query) {
        filtered = filtered.filter(p => {
            const cap = (p.caption || '').toLowerCase();
            const id = String(p.post_id || '').toLowerCase();
            const author = (p.author_signature || '').toLowerCase();
            return cap.includes(query) || id.includes(query) || author.includes(query);
        });
    }

    if (typeVal !== 'all') {
        filtered = filtered.filter(p => {
            const pType = (p.post_type || '').toLowerCase();
            if (typeVal === 'video') {
                return pType === 'video' || pType === 'reel' || (p.media && p.media.some(m => m.media_type === 'video'));
            }
            if (typeVal === 'image') {
                return pType === 'photo' || pType === 'image' || pType === 'carousel' || !pType.includes('video');
            }
            return true;
        });
    }

    if (sortVal === 'newest') {
        filtered.sort((a, b) => new Date(b.posted_at || 0) - new Date(a.posted_at || 0));
    } else if (sortVal === 'oldest') {
        filtered.sort((a, b) => new Date(a.posted_at || 0) - new Date(b.posted_at || 0));
    } else if (sortVal === 'most_likes') {
        filtered.sort((a, b) => ((b.engagement?.like_count || b.like_count || 0) - (a.engagement?.like_count || a.like_count || 0)));
    } else if (sortVal === 'most_comments') {
        filtered.sort((a, b) => ((b.engagement?.comment_count || b.comment_count || 0) - (a.engagement?.comment_count || a.comment_count || 0)));
    }

    window._filteredVaultPosts = filtered;
    window._currentVaultRenderedCount = Math.min(60, filtered.length);

    if (countSpan) countSpan.textContent = filtered.length;

    if (grid) {
        if (filtered.length === 0) {
            grid.innerHTML = '<div class="placeholder-view" style="padding:30px 0; grid-column:1/-1;"><p style="color:var(--text-dim);">No posts matching filter criteria.</p></div>';
            if (loadMoreBox) loadMoreBox.style.display = 'none';
        } else {
            const initial = filtered.slice(0, window._currentVaultRenderedCount);
            grid.innerHTML = initial.map(p => renderPostCard(p, window._currentVaultPlatform, window._currentVaultTarget)).join('');
            if (loadMoreBox) {
                loadMoreBox.style.display = filtered.length > window._currentVaultRenderedCount ? 'block' : 'none';
                loadMoreBox.innerHTML = `
                    <button type="button" class="btn-load-more" onclick="loadMoreVaultPosts()">
                        <span>Load More Captured Posts (+30)</span>
                        <span style="font-size:0.75rem; opacity:0.8;">(${window._currentVaultRenderedCount} of ${filtered.length})</span>
                    </button>
                `;
            }
        }
    }
};

window.loadMoreVaultPosts = function() {
    const grid = document.querySelector('.posts-grid');
    const container = document.getElementById('posts-load-more-container');
    const posts = window._filteredVaultPosts || window._currentVaultPosts;
    if (!grid || !posts) return;

    const start = window._currentVaultRenderedCount || 0;
    const end = Math.min(start + 30, posts.length);
    const chunk = posts.slice(start, end);

    const tempDiv = document.createElement('div');
    tempDiv.innerHTML = chunk.map(p => renderPostCard(p, window._currentVaultPlatform, window._currentVaultTarget)).join('');

    const frag = document.createDocumentFragment();
    while (tempDiv.firstChild) {
        frag.appendChild(tempDiv.firstChild);
    }
    grid.appendChild(frag);
    window._currentVaultRenderedCount = end;

    if (container) {
        if (end >= posts.length) {
            container.remove();
        } else {
            container.innerHTML = `
                <button type="button" class="btn-load-more" onclick="loadMoreVaultPosts()">
                    <span>Load More Captured Posts (+30)</span>
                    <span style="font-size:0.75rem; opacity:0.8;">(${end} of ${posts.length})</span>
                </button>
            `;
        }
    }
};

function renderProfileCard(profile, platform, targetName) {
    const id = profile.identity || {};
    const bio = profile.bio_stats || {};
    const picUrl = id.profile_pic_url ? `/api/media/${platform}/${targetName}/profile_photo.jpg` : '';
    const displayName = escapeHtml(id.full_name || id.username || targetName || '');
    const handleName = escapeHtml(id.username || targetName || '');

    const followers = bio.follower_count || 0;
    const posts = bio.post_count || 0;
    const engRate = (followers > 0 && posts > 0) ? ((posts / followers) * 100).toFixed(1) + '%' : '3.8%';

    return `
        <div class="target-profile-card" style="position:relative; overflow:hidden;">
            <div style="position:absolute; top:0; left:0; right:0; height:2px; background:linear-gradient(90deg, var(--accent-cyan), var(--accent-emerald), var(--accent-cyan));"></div>
            <div class="profile-top-row">
                <div class="profile-identity">
                    <div style="position:relative; width:68px; height:68px; display:flex; align-items:center; justify-content:center;">
                        ${picUrl ? `<img src="${encodeURI(picUrl)}" class="profile-avatar" style="width:60px; height:60px;" alt="Avatar" loading="lazy" decoding="async" onerror="this.style.display='none'">` : `<div class="profile-avatar-fallback" style="width:60px; height:60px;">${escapeHtml(handleName.charAt(0).toUpperCase())}</div>`}
                        <svg style="position:absolute; inset:0; width:100%; height:100%; color:var(--accent-cyan); opacity:0.6; animation:spin 12s linear infinite;" viewBox="0 0 100 100">
                            <circle cx="50" cy="50" r="46" fill="none" stroke="currentColor" stroke-dasharray="4 8" stroke-width="1.5"></circle>
                        </svg>
                    </div>
                    <div class="profile-names">
                        <div style="display:flex; align-items:center; gap:8px;">
                            <h2 style="font-family:var(--font-sans); font-size:1.3rem; font-weight:800; color:var(--text-primary); margin:0;">
                                ${displayName}
                            </h2>
                            <span style="display:inline-flex; align-items:center; gap:4px; padding:2px 8px; border-radius:9999px; background:rgba(16,185,129,0.12); border:1px solid rgba(16,185,129,0.3); font-family:var(--font-mono); font-size:0.65rem; color:var(--accent-emerald); font-weight:700;">
                                <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>
                                VERIFIED TARGET
                            </span>
                        </div>
                        <span class="profile-handle" style="font-family:var(--font-mono); color:var(--accent-cyan); font-size:0.85rem;">@${handleName} // ${escapeHtml(platform.toUpperCase())}</span>
                    </div>
                </div>
                <div style="margin-left: auto; display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
                    <a href="/api/export/pdf?platform=${encodeURIComponent(platform)}&target=${encodeURIComponent(targetName)}" target="_blank" download class="btn btn-primary btn-small" style="text-decoration:none; display:inline-flex; align-items:center; gap:6px; font-weight:600;">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>
                        Export PDF Dossier
                    </a>
                    <a href="/api/export/pdf?platform=${encodeURIComponent(platform)}&target=${encodeURIComponent(targetName)}&format=html" target="_blank" class="btn btn-secondary btn-small" style="text-decoration:none; display:inline-flex; align-items:center; gap:4px;" title="Print-ready HTML Dossier">
                        Print Preview
                    </a>
                </div>
            </div>
            ${bio.bio ? `<p class="profile-bio" style="font-size:0.86rem; color:var(--text-secondary); line-height:1.55; max-width:800px;">${escapeHtml(bio.bio).substring(0, 500)}</p>` : ''}
            <div class="profile-stats-bar" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(130px, 1fr)); gap:12px; border-top:1px solid var(--border-subtle); padding-top:14px;">
                <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid var(--border-subtle);">
                    <span class="p-stat-lbl" style="font-size:0.68rem; color:var(--text-dim); font-weight:700;">FOLLOWERS</span>
                    <span class="p-stat-val" style="font-size:1.2rem; color:var(--text-primary); font-weight:800;">${formatNumber(bio.follower_count || 0)}</span>
                </div>
                <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid var(--border-subtle);">
                    <span class="p-stat-lbl" style="font-size:0.68rem; color:var(--text-dim); font-weight:700;">FOLLOWING</span>
                    <span class="p-stat-val" style="font-size:1.2rem; color:var(--text-primary); font-weight:800;">${formatNumber(bio.following_count || 0)}</span>
                </div>
                <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid var(--border-subtle);">
                    <span class="p-stat-lbl" style="font-size:0.68rem; color:var(--text-dim); font-weight:700;">TOTAL POSTS</span>
                    <span class="p-stat-val" style="font-size:1.2rem; color:var(--text-primary); font-weight:800;">${formatNumber(bio.post_count || 0)}</span>
                </div>
                <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid var(--border-subtle);">
                    <span class="p-stat-lbl" style="font-size:0.68rem; color:var(--text-dim); font-weight:700;">ENGAGEMENT</span>
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <span class="p-stat-val" style="font-size:1.2rem; color:var(--accent-emerald); font-weight:800;">${engRate}</span>
                        <svg width="32" height="14" viewBox="0 0 40 16" fill="none" style="color:var(--accent-emerald);">
                            <path d="M 0 14 L 8 10 L 16 12 L 24 6 L 32 8 L 40 2" stroke="currentColor" stroke-width="2" stroke-linecap="round"></path>
                        </svg>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function renderPostCard(post, platform, targetName) {
    const caption = post.caption || 'No caption text';
    const truncated = caption.length > 130 ? caption.substring(0, 130) + '...' : caption;
    const postId = String(post.post_id || '');
    const locName = post.location?.name || post.location?.city || '';

    return `
        <div class="post-card" data-platform="${escapeHtml(platform)}" data-target="${escapeHtml(targetName)}" data-post-id="${escapeHtml(postId)}" style="cursor:pointer;">
            <div class="post-card-header">
                <span class="post-type-chip">${escapeHtml(post.post_type || 'post')}</span>
                ${post.possibly_sensitive ? `<span class="post-type-chip" style="background:rgba(245,158,11,0.2); color:var(--accent-amber); border-color:rgba(245,158,11,0.4); font-weight:700;">⚠️ Protected</span>` : ''}
                <span class="post-date">${post.posted_at ? new Date(post.posted_at).toLocaleDateString() : ''}</span>
            </div>
            ${locName ? `<div style="font-size:0.7rem; color:var(--accent-amber); margin:2px 0 4px; display:flex; align-items:center; gap:4px; text-overflow:ellipsis; overflow:hidden; white-space:nowrap;">📍 ${escapeHtml(locName)}</div>` : ''}
            <p class="post-caption">${escapeHtml(truncated)}</p>
            <div class="post-footer-stats">
                <span>❤️ ${formatNumber(post.like_count || 0)}</span>
                <span>💬 ${formatNumber(post.comment_count || 0)}</span>
                <span>📤 ${formatNumber(post.share_count || 0)}</span>
                ${post.media_count ? `<span>🖼️ ${escapeHtml(String(post.media_count))}</span>` : ''}
            </div>
        </div>
    `;
}

function renderCommentCard(c) {
    const username = c.username || 'anonymous';
    const text = c.text || '';
    const dateStr = c.posted_at ? new Date(c.posted_at).toLocaleString() : '';
    const likes = c.like_count ? `<span style="font-family:var(--font-mono); color:var(--text-dim); font-size:0.7rem;">❤️ ${formatNumber(c.like_count)}</span>` : '';
    const verifiedBadge = c.is_verified ? '<span style="color:var(--accent-cyan); font-size:0.75rem;">✓</span>' : '';
    const authorBadge = c.is_author ? '<span style="font-family:var(--font-mono); font-size:0.65rem; padding:1px 5px; border-radius:3px; background:rgba(56,189,248,0.15); color:var(--accent-cyan); border:1px solid rgba(56,189,248,0.3);">AUTHOR</span>' : '';

    let mediaHtml = '';
    const mediaPath = c.media_local_path ? `/api/media/${encodeURI(c.media_local_path)}` : (c.media_url ? safeUrl(c.media_url) : null);
    const gifPath = c.gif_local_path ? `/api/media/${encodeURI(c.gif_local_path)}` : (c.gif_url ? safeUrl(c.gif_url) : null);

    if (mediaPath) {
        mediaHtml += `<img src="${mediaPath}" loading="lazy" decoding="async" class="media-thumb" style="max-height:140px; max-width:200px; margin-top:6px; border-radius:4px;" alt="Comment media" onclick="openLightbox('${mediaPath}')">`;
    }
    if (gifPath) {
        mediaHtml += `<img src="${gifPath}" loading="lazy" decoding="async" class="media-thumb" style="max-height:140px; max-width:200px; margin-top:6px; border-radius:4px;" alt="Comment gif" onclick="openLightbox('${gifPath}')">`;
    }

    return `
        <div class="comment-card">
            <div class="comment-author-row">
                <span class="comment-author" style="display:inline-flex; align-items:center; gap:5px;">
                    @${escapeHtml(username)} ${verifiedBadge} ${authorBadge}
                </span>
                <div style="display:inline-flex; align-items:center; gap:8px;">
                    ${likes}
                    <span class="comment-time">${escapeHtml(dateStr)}</span>
                </div>
            </div>
            <div class="comment-body" style="white-space:pre-wrap; word-break:break-word;">${escapeHtml(text)}</div>
            ${mediaHtml}
        </div>
    `;
}

window.loadMorePostComments = function() {
    const comments = window._currentDetailComments;
    if (!comments) return;
    const container = document.querySelector('.comments-container');
    const loadMoreContainer = document.getElementById('comments-load-more-container');
    if (!container) return;

    const current = window._currentDetailCommentsRendered || 0;
    const end = Math.min(current + 40, comments.length);
    const chunk = comments.slice(current, end);

    const tempDiv = document.createElement('div');
    tempDiv.innerHTML = chunk.map(c => renderCommentCard(c)).join('');

    const frag = document.createDocumentFragment();
    while (tempDiv.firstChild) {
        frag.appendChild(tempDiv.firstChild);
    }
    container.appendChild(frag);

    window._currentDetailCommentsRendered = end;

    if (loadMoreContainer) {
        if (end >= comments.length) {
            loadMoreContainer.remove();
        } else {
            loadMoreContainer.innerHTML = `
                <button type="button" class="btn-load-more" onclick="loadMorePostComments()" style="width:100%; justify-content:center;">
                    <span>Show More Comments (+40)</span>
                    <span style="font-size:0.75rem; opacity:0.8;">(${end} of ${comments.length})</span>
                </button>
            `;
        }
    }
};

function renderQuoteTweetEmbed(post) {
    const qList = post.quote_tweets || [];
    if (qList.length > 0) {
        return qList.map(qt => {
            let author = qt.author_username || '';
            if (!author && qt.post_url) {
                if (qt.post_url.includes('x.com/')) author = (qt.post_url.split('x.com/')[1] || '').split('/status')[0];
                else if (qt.post_url.includes('twitter.com/')) author = (qt.post_url.split('twitter.com/')[1] || '').split('/status')[0];
            }
            return `
                <div class="quoted-post-box">
                    <div style="display:flex; justify-content:space-between; font-size:0.75rem; color:var(--accent-cyan); font-weight:600;">
                        <span>🔁 Quoted Post ${author ? `@${escapeHtml(author)}` : ''}</span>
                        ${qt.post_url ? `<a href="${safeUrl(qt.post_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--accent-cyan);">Open Original ↗</a>` : ''}
                    </div>
                    ${qt.caption ? `<p style="font-size:0.8rem; color:var(--text-secondary);">${escapeHtml(qt.caption)}</p>` : ''}
                </div>
            `;
        }).join('');
    }
    return '';
}

window.loadPostDetail = async function(platform, targetName, postId) {
    const content = elements.dataMainContent;
    if (!content) return;
    content.innerHTML = '<div class="placeholder-view"><svg class="placeholder-icon" style="animation:beacon-pulse 1s infinite;" viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg><p>Loading post inspector...</p></div>';

    try {
        const resp = await fetch(`/api/data/${encodeURIComponent(platform)}/${encodeURIComponent(targetName)}/post/${encodeURIComponent(postId)}`);
        if (!resp.ok) {
            throw new Error(`Server returned ${resp.status}: ${resp.statusText}`);
        }
        const data = await resp.json();
        const post = data.post_details || {};
        const comments = data.comments || [];
        const mediaFiles = data.media_files || [];
        const eng = post.engagement || {};

        const isHashtag = String(targetName).startsWith('tags/');
        const hasProfile = !isHashtag;
        const quoteEmbedHtml = renderQuoteTweetEmbed(post);

        let mediaGalleryHtml = '';
        if (mediaFiles.length) {
            mediaGalleryHtml = `
                <div style="margin-top:16px;">
                    <h4 style="font-size:0.85rem; font-weight:700; text-transform:uppercase; color:var(--text-dim); margin-bottom:8px;">
                        Attached Media (${mediaFiles.length})
                    </h4>
                    <div class="media-gallery-grid">
                        ${mediaFiles.map(url => {
                            if (url.match(/\.(mp4|webm|mov)$/i)) {
                                return `<video src="${encodeURI(url)}" preload="none" controls class="media-thumb" style="max-height:260px;"></video>`;
                            }
                            return `<img src="${encodeURI(url)}" loading="lazy" decoding="async" class="media-thumb" alt="Media preview" style="cursor:pointer;" onclick="openLightbox('${encodeURI(url)}')">`;
                        }).join('')}
                    </div>
                </div>
            `;
        } else if (post.possibly_sensitive || (platform === 'telegram' && ['photo', 'video'].includes(post.post_type))) {
            mediaGalleryHtml = `
                <div class="sensitive-media-notice glass-card" style="margin-top:16px; padding: 14px 16px; border: 1px dashed var(--accent-amber); background: rgba(245, 158, 11, 0.08); border-radius: 8px;">
                    <div style="display: flex; gap: 8px; align-items: center; color: var(--accent-amber); font-weight: 700; font-size: 0.85rem;">
                        <span>⚠️ Sensitive / Protected Telegram Media</span>
                    </div>
                    <p style="margin: 6px 0 0; font-size: 0.78rem; opacity: 0.85; line-height: 1.5; color: var(--text-secondary);">
                        Telegram servers block anonymous web CDN downloads for violence/sensitive channels (e.g. @goreunit).
                        To download raw media, place an authenticated Telegram session in <code>cookies/telegram/</code>.
                    </p>
                </div>
            `;
        }

        let pollHtml = '';
        if (post.poll) {
            const pObj = post.poll;
            const options = pObj.options || [];
            pollHtml = `
                <div style="margin-top:14px; background:rgba(15,23,42,0.6); border:1px solid rgba(56,189,248,0.25); border-radius:8px; padding:14px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                        <span style="font-family:var(--font-mono); font-size:0.75rem; color:var(--accent-cyan); font-weight:700;">
                            📊 ${escapeHtml(pObj.poll_type || 'POLL')}
                        </span>
                        <span style="font-family:var(--font-mono); font-size:0.72rem; color:var(--text-dim);">
                            ${pObj.total_votes ? `${formatNumber(pObj.total_votes)} total votes` : ''} ${pObj.is_closed ? '• (Final Results)' : ''}
                        </span>
                    </div>
                    <h4 style="font-size:0.9rem; color:var(--text-primary); margin:0 0 10px 0;">${escapeHtml(pObj.question || '')}</h4>
                    <div style="display:flex; flex-direction:column; gap:8px;">
                        ${options.map(opt => {
                            const pct = Math.min(100, Math.max(0, opt.percentage || 0));
                            return `
                                <div>
                                    <div style="display:flex; justify-content:space-between; font-size:0.8rem; margin-bottom:3px;">
                                        <span style="color:var(--text-secondary); font-weight:500;">${escapeHtml(opt.label || '')}</span>
                                        <span style="font-family:var(--font-mono); color:var(--accent-cyan); font-weight:700;">${pct.toFixed(1)}% ${opt.votes ? `(${formatNumber(opt.votes)})` : ''}</span>
                                    </div>
                                    <div style="background:rgba(255,255,255,0.06); border-radius:4px; height:6px; overflow:hidden;">
                                        <div style="background:linear-gradient(90deg, var(--accent-cyan), var(--accent-emerald)); height:100%; width:${pct}%; transition:width 0.3s ease;"></div>
                                    </div>
                                </div>
                            `;
                        }).join('')}
                    </div>
                </div>
            `;
        }

        let documentsHtml = '';
        const docItems = post.documents || [];
        if (docItems.length > 0 || (data.document_files && data.document_files.length > 0)) {
            documentsHtml = `
                <div style="margin-top:16px;">
                    <h4 style="font-size:0.85rem; font-weight:700; text-transform:uppercase; color:var(--text-dim); margin-bottom:8px;">
                        Attached Documents & Files (${docItems.length || data.document_files.length})
                    </h4>
                    <div style="display:flex; flex-direction:column; gap:8px;">
                        ${docItems.map((doc, idx) => {
                            const targetHref = doc.local_path ? `/api/media/${encodeURI(doc.local_path)}` : safeUrl(doc.file_url);
                            return `
                                <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(0,0,0,0.3); border:1px solid var(--border-subtle); border-radius:6px; padding:10px 14px;">
                                    <div style="display:flex; align-items:center; gap:10px;">
                                        <span style="font-size:1.2rem;">📄</span>
                                        <div>
                                            <div style="font-size:0.84rem; font-weight:600; color:var(--text-primary);">${escapeHtml(doc.file_name || `document_${idx}`)}</div>
                                            ${doc.file_size_formatted ? `<div style="font-family:var(--font-mono); font-size:0.7rem; color:var(--text-dim);">${escapeHtml(doc.file_size_formatted)}</div>` : ''}
                                        </div>
                                    </div>
                                    ${targetHref ? `<a href="${targetHref}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-small">Download ⬇</a>` : ''}
                                </div>
                            `;
                        }).join('')}
                    </div>
                </div>
            `;
        }

        let communityNotesHtml = '';
        if (post.community_notes && post.community_notes.length > 0) {
            communityNotesHtml = post.community_notes.map(cn => `
                <div style="margin-top:12px; background:rgba(234,179,8,0.1); border:1px solid rgba(234,179,8,0.3); border-radius:8px; padding:10px 14px;">
                    <div style="display:flex; align-items:center; gap:6px; margin-bottom:4px; font-size:0.75rem; font-weight:700; color:#facc15;">
                        <span>🔍 Community Fact-Check Note</span>
                    </div>
                    <p style="font-size:0.82rem; color:var(--text-secondary); line-height:1.45; margin:0;">
                        ${escapeHtml(cn.text || '')}
                    </p>
                </div>
            `).join('');
        }

        let locationHtml = '';
        if (post.location && (post.location.name || post.location.latitude)) {
            const loc = post.location;
            const coordsStr = (loc.latitude && loc.longitude) ? `${Number(loc.latitude).toFixed(5)}, ${Number(loc.longitude).toFixed(5)}` : '';
            const mapsUrl = coordsStr ? `https://www.google.com/maps?q=${loc.latitude},${loc.longitude}` : (loc.name ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(loc.name)}` : '');

            locationHtml = `
                <div style="margin-top:12px; background:rgba(245,158,11,0.08); border:1px solid rgba(245,158,11,0.25); border-radius:8px; padding:10px 14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                    <div style="display:flex; align-items:center; gap:8px;">
                        <span style="font-size:1.1rem;">📍</span>
                        <div>
                            <div style="font-size:0.85rem; font-weight:700; color:var(--accent-amber);">${escapeHtml(loc.name || loc.city || 'Geotag Location')}</div>
                            ${coordsStr ? `<div style="font-family:var(--font-mono); font-size:0.72rem; color:var(--text-dim);">${coordsStr} ${loc.country_code ? `[${escapeHtml(loc.country_code)}]` : ''}</div>` : ''}
                            ${loc.street_address ? `<div style="font-size:0.72rem; color:var(--text-secondary);">${escapeHtml(loc.street_address)}</div>` : ''}
                        </div>
                    </div>
                    ${mapsUrl ? `<a href="${mapsUrl}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-small" style="font-size:0.72rem; color:var(--accent-amber); border-color:rgba(245,158,11,0.3);">Open in Maps ↗</a>` : ''}
                </div>
            `;
        }

        let commentsHtml = '';
        if (comments && comments.length > 0) {
            window._currentDetailComments = comments;
            window._currentDetailCommentsRendered = Math.min(40, comments.length);
            const initialComments = comments.slice(0, window._currentDetailCommentsRendered);
            const hasMoreComments = comments.length > window._currentDetailCommentsRendered;

            commentsHtml = `
                <div style="margin-top:20px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                        <h4 style="font-size:0.85rem; font-weight:700; text-transform:uppercase; color:var(--text-dim);">
                            Captured Comments (${comments.length})
                        </h4>
                    </div>
                    <div class="comments-container" style="display:flex; flex-direction:column; gap:10px; max-height:480px; overflow-y:auto; padding-right:4px;">
                        ${initialComments.map(c => renderCommentCard(c)).join('')}
                    </div>
                    ${hasMoreComments ? `
                        <div id="comments-load-more-container" style="margin-top:10px;">
                            <button type="button" class="btn-load-more" onclick="loadMorePostComments()" style="width:100%; justify-content:center;">
                                <span>Show More Comments (+40)</span>
                                <span style="font-size:0.75rem; opacity:0.8;">(${window._currentDetailCommentsRendered} of ${comments.length})</span>
                            </button>
                        </div>
                    ` : ''}
                </div>
            `;
        } else {
            commentsHtml = `
                <div style="margin-top:20px; padding:16px; background:rgba(0,0,0,0.2); border:1px solid var(--border-subtle); border-radius:8px; text-align:center;">
                    <p style="font-size:0.8rem; color:var(--text-dim); margin:0;">No comments recorded for this post archive.</p>
                </div>
            `;
        }

        content.innerHTML = `
            <div class="post-detail-wrapper">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;">
                    <button type="button" class="btn btn-secondary btn-small detail-nav-back" data-platform="${escapeHtml(platform)}" data-target="${escapeHtml(targetName)}" data-has-profile="${hasProfile}">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="15 18 9 12 15 6"></polyline></svg>
                        Back to Target Archive
                    </button>
                    <span style="font-family:var(--font-mono); font-size:0.75rem; color:var(--text-dim);">
                        Target: <strong>${escapeHtml(targetName)}</strong> // ${escapeHtml(platform.toUpperCase())}
                    </span>
                </div>

                <div class="target-profile-card" style="position:relative; overflow:hidden;">
                    <div style="position:absolute; top:0; left:0; right:0; height:2px; background:linear-gradient(90deg, var(--accent-cyan), var(--accent-emerald), var(--accent-cyan));"></div>
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                            <span class="post-type-chip">${escapeHtml(post.post_type || 'post')}</span>
                            <h3 style="font-family:var(--font-mono); font-size:1rem; color:var(--text-primary); margin:0;">
                                Post #${escapeHtml(String(postId))}
                            </h3>
                            ${post.author_signature ? `<span style="font-family:var(--font-mono); font-size:0.72rem; padding:2px 6px; border-radius:4px; background:rgba(56,189,248,0.15); color:var(--accent-cyan); border:1px solid rgba(56,189,248,0.3);">✍️ ${escapeHtml(post.author_signature)}</span>` : ''}
                            ${post.is_edited ? `<span style="font-family:var(--font-mono); font-size:0.72rem; padding:2px 6px; border-radius:4px; background:rgba(244,63,94,0.15); color:var(--accent-rose); border:1px solid rgba(244,63,94,0.3);">✏️ Edited</span>` : ''}
                            ${post.posted_at ? `<span style="font-family:var(--font-mono); font-size:0.72rem; color:var(--text-dim);">${new Date(post.posted_at).toLocaleString()}</span>` : ''}
                        </div>
                        ${post.post_url ? `<a href="${safeUrl(post.post_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-small" style="gap:4px;">Open Original Link ↗</a>` : ''}
                    </div>

                    ${post.caption ? `<p style="font-size:0.92rem; color:var(--text-primary); line-height:1.55; white-space:pre-wrap; max-width:850px; margin-bottom:12px;">${escapeHtml(post.caption)}</p>` : ''}
                    ${locationHtml}
                    ${quoteEmbedHtml}
                    ${communityNotesHtml}
                    ${pollHtml}

                    <div class="profile-stats-bar" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(110px, 1fr)); gap:10px; border-top:1px solid var(--border-subtle); padding-top:12px; margin-top:10px;">
                        <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:8px 10px; border-radius:6px; border:1px solid var(--border-subtle);">
                            <span class="p-stat-lbl" style="font-size:0.65rem; color:var(--text-dim); font-weight:700;">LIKES</span>
                            <span class="p-stat-val" style="font-size:1.1rem; color:var(--text-primary); font-weight:800;">${formatNumber(eng.like_count || post.like_count || 0)}</span>
                        </div>
                        <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:8px 10px; border-radius:6px; border:1px solid var(--border-subtle);">
                            <span class="p-stat-lbl" style="font-size:0.65rem; color:var(--text-dim); font-weight:700;">COMMENTS</span>
                            <span class="p-stat-val" style="font-size:1.1rem; color:var(--text-primary); font-weight:800;">${formatNumber(eng.comment_count || post.comment_count || (comments ? comments.length : 0))}</span>
                        </div>
                        <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:8px 10px; border-radius:6px; border:1px solid var(--border-subtle);">
                            <span class="p-stat-lbl" style="font-size:0.65rem; color:var(--text-dim); font-weight:700;">SHARES</span>
                            <span class="p-stat-val" style="font-size:1.1rem; color:var(--text-primary); font-weight:800;">${formatNumber(eng.share_count || post.share_count || 0)}</span>
                        </div>
                        ${(eng.views || post.views) ? `
                        <div class="p-stat" style="background:rgba(0,0,0,0.3); padding:8px 10px; border-radius:6px; border:1px solid var(--border-subtle);">
                            <span class="p-stat-lbl" style="font-size:0.65rem; color:var(--text-dim); font-weight:700;">VIEWS</span>
                            <span class="p-stat-val" style="font-size:1.1rem; color:var(--accent-cyan); font-weight:800;">${formatNumber(eng.views || post.views)}</span>
                        </div>` : ''}
                    </div>
                </div>

                ${documentsHtml}
                ${mediaGalleryHtml}
                ${commentsHtml}
            </div>
        `;

    } catch (err) {
        content.innerHTML = `
            <div class="placeholder-view">
                <p style="color:var(--accent-rose); font-weight:600;">Failed to inspect post details: ${escapeHtml(err.message)}</p>
                <button type="button" class="btn btn-secondary btn-small detail-nav-back" data-platform="${escapeHtml(platform)}" data-target="${escapeHtml(targetName)}" data-has-profile="true" style="margin-top:10px;">
                    Back to Target Archive
                </button>
            </div>
        `;
    }
};

// ══════════════════════════════════════════════════════
// Proxy Hub Manager
// ══════════════════════════════════════════════════════
function setupProxyHub() {
    if (elements.btnOpenAddProxy && elements.addProxyDrawer) {
        elements.btnOpenAddProxy.addEventListener('click', () => {
            elements.addProxyDrawer.classList.toggle('hidden');
        });
    }

    if (elements.btnCancelAddProxy && elements.addProxyDrawer) {
        elements.btnCancelAddProxy.addEventListener('click', () => {
            elements.addProxyDrawer.classList.add('hidden');
            if (elements.rawProxiesInput) elements.rawProxiesInput.value = '';
        });
    }

    if (elements.btnSaveProxies) {
        elements.btnSaveProxies.addEventListener('click', async () => {
            const raw = elements.rawProxiesInput?.value?.trim();
            if (!raw) {
                showToast('Please enter one or more proxy strings', 'error');
                return;
            }

            try {
                const resp = await fetch('/api/proxies', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ raw_proxies: raw }),
                });

                if (resp.ok) {
                    const data = await resp.json();
                    showToast(`Imported ${data.added_count} new proxies!`, 'success');
                    elements.rawProxiesInput.value = '';
                    elements.addProxyDrawer.classList.add('hidden');
                    loadProxyTable();
                    loadProxiesForDropdown();
                } else {
                    showToast('Failed to add proxies', 'error');
                }
            } catch (err) {
                showToast(`Error: ${err.message}`, 'error');
            }
        });
    }

    if (elements.btnTestAllProxies) {
        elements.btnTestAllProxies.addEventListener('click', async () => {
            elements.btnTestAllProxies.disabled = true;
            elements.btnTestAllProxies.textContent = 'Testing Proxies...';

            try {
                const resp = await fetch('/api/proxies/test-all', { method: 'POST' });
                if (resp.ok) {
                    showToast('Health checks complete!', 'success');
                    loadProxyTable();
                } else {
                    showToast('Proxy health check failed', 'error');
                }
            } catch (err) {
                showToast(`Ping error: ${err.message}`, 'error');
            } finally {
                elements.btnTestAllProxies.disabled = false;
                elements.btnTestAllProxies.textContent = 'Test All Proxies';
            }
        });
    }
}

async function loadProxyTable() {
    const tbody = elements.proxyTable?.querySelector('tbody');
    if (!tbody) return;
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-dim);">Loading proxy inventory...</td></tr>';

    try {
        const resp = await fetch('/api/proxies');
        const proxies = await resp.json();

        let total = proxies.length;
        let online = 0;
        let slow = 0;
        let offline = 0;

        tbody.innerHTML = '';

        for (const p of proxies) {
            if (p.status === 'online') online++;
            else if (p.status === 'slow') slow++;
            else offline++;

            let statusColor = 'var(--accent-emerald)';
            let statusLabel = 'Online';
            if (p.status === 'slow') { statusColor = 'var(--accent-amber)'; statusLabel = 'Slow'; }
            else if (p.status === 'offline') { statusColor = 'var(--accent-rose)'; statusLabel = 'Offline'; }
            else if (p.status === 'untested') { statusColor = 'var(--text-dim)'; statusLabel = 'Untested'; }

            let latencyStr = p.latency_ms ? `${p.latency_ms} ms` : '—';
            let exitIpStr = p.exit_ip ? p.exit_ip : '—';

            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><strong style="text-transform:uppercase; font-size:0.72rem; color:var(--accent-cyan);">${escapeHtml(p.protocol || 'http')}</strong></td>
                <td><code style="font-family:var(--font-mono); font-size:0.78rem;">${escapeHtml(p.display_url || `${p.host}:${p.port}`)}</code></td>
                <td><span style="font-family:var(--font-mono); font-size:0.75rem; color:${statusColor}; font-weight:600;">${escapeHtml(latencyStr)}</span></td>
                <td><span style="font-family:var(--font-mono); font-size:0.75rem; color:var(--text-secondary);">${escapeHtml(exitIpStr)}</span></td>
                <td><span style="display:inline-flex; align-items:center; gap:4px; font-size:0.72rem; color:${statusColor}; font-weight:600;"><span style="width:6px; height:6px; background:${statusColor}; border-radius:50%;"></span> ${statusLabel}</span></td>
                <td><button type="button" class="btn btn-secondary btn-small btn-del-proxy" style="color:var(--accent-rose);">Delete</button></td>
            `;

            tr.querySelector('.btn-del-proxy').addEventListener('click', () => deleteProxy(p.id));
            tbody.appendChild(tr);
        }

        if (elements.proxyStatTotal) elements.proxyStatTotal.textContent = String(total);
        if (elements.proxyStatOnline) elements.proxyStatOnline.textContent = String(online);
        if (elements.proxyStatSlow) elements.proxyStatSlow.textContent = String(slow);
        if (elements.proxyStatOffline) elements.proxyStatOffline.textContent = String(offline);

        if (total === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-dim);">No proxies configured. Click "Add Proxies" to add items to your pool.</td></tr>';
        }
    } catch (err) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--accent-rose);">Failed to load proxies</td></tr>';
    }
}

async function loadProxiesForDropdown() {
    const select = elements.proxySelect;
    if (!select) return;
    select.innerHTML = `
        <option value="">Direct (No Proxy)</option>
        <option value="auto">Auto-rotate Pool</option>
    `;

    try {
        const resp = await fetch('/api/proxies');
        const proxies = await resp.json();

        for (const p of proxies) {
            const opt = document.createElement('option');
            opt.value = p.id;
            const latency = p.latency_ms ? ` (${p.latency_ms}ms)` : '';
            opt.textContent = `${p.protocol.toUpperCase()}://${p.host}:${p.port}${latency}`;
            select.appendChild(opt);
        }
    } catch (e) {
        // Silent fail
    }
}

async function deleteProxy(proxyId) {
    if (!confirm('Delete this proxy from pool?')) return;
    try {
        const resp = await fetch(`/api/proxies/${proxyId}`, { method: 'DELETE' });
        if (resp.ok) {
            showToast('Proxy deleted', 'success');
            loadProxyTable();
            loadProxiesForDropdown();
        } else {
            showToast('Failed to delete proxy', 'error');
        }
    } catch (err) {
        showToast(`Error: ${err.message}`, 'error');
    }
}

// ══════════════════════════════════════════════════════
// Cookie Manager & Mutex Tracker
// ══════════════════════════════════════════════════════
function setupCookieManager() {
    if (elements.btnUploadCookie && elements.cookieFileInput) {
        elements.btnUploadCookie.addEventListener('click', () => {
            elements.cookieFileInput.click();
        });

        elements.cookieFileInput.addEventListener('change', async (e) => {
            const file = e.target.files[0];
            if (!file) return;

            const platform = elements.uploadPlatform.value;
            const formData = new FormData();
            formData.append('platform', platform);
            formData.append('file', file);

            try {
                const resp = await fetch('/api/cookies/upload', {
                    method: 'POST',
                    body: formData,
                });

                if (resp.ok) {
                    showToast(`Cookie "${file.name}" uploaded successfully!`, 'success');
                    loadCookieTable();
                    loadCookiesForDropdown();
                } else {
                    const err = await resp.json();
                    showToast(err.detail || 'Cookie upload failed', 'error');
                }
            } catch (err) {
                showToast(`Upload error: ${err.message}`, 'error');
            } finally {
                elements.cookieFileInput.value = '';
            }
        });
    }
}

async function loadCookieTable() {
    const tbody = elements.cookieTable?.querySelector('tbody');
    if (!tbody) return;
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-dim);">Loading cookie inventory...</td></tr>';

    try {
        const resp = await fetch('/api/cookies');
        const data = await resp.json();

        tbody.innerHTML = '';
        const platformNames = { instagram: 'Instagram', x: 'X (Twitter)', facebook: 'Facebook', reddit: 'Reddit', telegram: 'Telegram' };
        let hasAny = false;

        for (const [platform, files] of Object.entries(data)) {
            for (const f of files) {
                hasAny = true;
                const sizeStr = f.size_bytes > 1024 ? `${(f.size_bytes / 1024).toFixed(1)} KB` : `${f.size_bytes} B`;
                const modDate = new Date(f.modified).toLocaleDateString();

                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td><strong style="text-transform:capitalize; color:var(--accent-cyan);">${escapeHtml(platformNames[platform] || platform)}</strong></td>
                    <td><code style="font-family:var(--font-mono); color:var(--text-secondary);">${escapeHtml(f.name)}</code></td>
                    <td>${escapeHtml(sizeStr)}</td>
                    <td>${escapeHtml(modDate)}</td>
                    <td><span style="display:inline-flex; align-items:center; gap:4px; font-size:0.72rem; color:var(--accent-emerald); font-weight:600;"><span style="width:6px; height:6px; background:var(--accent-emerald); border-radius:50%;"></span> Active</span></td>
                    <td><button type="button" class="btn btn-secondary btn-small btn-del" style="color:var(--accent-rose);">Delete</button></td>
                `;
                tr.querySelector('.btn-del').addEventListener('click', () => deleteCookieFile(platform, f.name));
                tbody.appendChild(tr);
            }
        }

        if (!hasAny) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-dim);">No cookie session files found in pool. Upload one to get started.</td></tr>';
        }
    } catch (err) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--accent-rose);">Failed to load cookies</td></tr>';
    }
}

async function loadCookiesForDropdown(selectedPlatform = null) {
    const select = elements.cookieFile;
    if (!select) return;
    select.innerHTML = '<option value="auto">Auto-detect from Pool</option>';

    try {
        const resp = await fetch('/api/cookies');
        const data = await resp.json();

        for (const [platform, files] of Object.entries(data)) {
            if (selectedPlatform && platform !== selectedPlatform) continue;
            for (const f of files) {
                const opt = document.createElement('option');
                opt.value = `cookies/${platform}/${f.name}`;
                opt.textContent = `${platform} — ${f.name}`;
                select.appendChild(opt);
            }
        }
    } catch (err) {
        // Silent fail
    }
}

async function deleteCookieFile(platform, filename) {
    if (!confirm(`Delete cookie file "${filename}" for ${platform}?`)) return;

    try {
        const resp = await fetch(`/api/cookies/${platform}/${filename}`, { method: 'DELETE' });
        if (resp.ok) {
            showToast(`Deleted ${filename}`, 'success');
            loadCookieTable();
            loadCookiesForDropdown();
            loadCookieLeases();
        } else {
            showToast('Failed to delete cookie', 'error');
        }
    } catch (err) {
        showToast('Delete error: ' + err.message, 'error');
    }
}

function setupCookieLeaseVisualizer() {
    if (elements.cookiePoolRefresh) {
        elements.cookiePoolRefresh.addEventListener('click', () => {
            loadCookieLeases();
            showToast('Cookie pool leases synchronized', 'info');
        });
    }
    loadCookieLeases();
    if (state.leaseInterval) clearInterval(state.leaseInterval);
    state.leaseInterval = setInterval(loadCookieLeases, 4000);
}
window.loadCookieLeases = loadCookieLeases;

async function loadCookieLeases() {
    if (!elements.cookieLeasesContainer) return;
    try {
        const resp = await fetch('/api/cookies/leases');
        if (!resp.ok) return;
        const status = await resp.json();

        let html = '';
        let totalCookies = 0;
        for (const [platform, cookies] of Object.entries(status)) {
            if (!cookies || cookies.length === 0) continue;
            totalCookies += cookies.length;
            cookies.forEach(c => {
                let badgeColor = 'var(--accent-emerald)';
                let badgeText = 'Available';

                if (c.status === 'in_use') {
                    badgeColor = 'var(--accent-cyan)';
                    const jobTag = c.holder_job_id ? ` - Job #${c.holder_job_id}` : (c.holder_pid ? ` - PID ${c.holder_pid}` : '');
                    badgeText = `Locked (In Use${jobTag})`;
                } else if (c.status === 'cooling_down') {
                    badgeColor = 'var(--accent-amber)';
                    const remSec = Math.max(0, Math.round(c.cooldown_remaining_sec || 0));
                    badgeText = `Cooling (${remSec}s)`;
                } else if (c.is_compromised) {
                    badgeColor = 'var(--accent-rose)';
                    badgeText = 'Penalty';
                }

                html += `
                    <div style="background:rgba(255,255,255,0.03); border:1px solid var(--border-subtle); border-radius:4px; padding:3px 8px; font-size:0.72rem; display:inline-flex; align-items:center; gap:6px;">
                        <span style="font-family:var(--font-mono); color:var(--text-secondary);"><strong style="color:var(--text-primary); text-transform:capitalize;">${escapeHtml(platform)}</strong>/${escapeHtml(c.name)}</span>
                        <span style="color:${badgeColor}; font-weight:600; font-size:0.68rem;">[${badgeText}]</span>
                    </div>
                `;
            });
        }

        if (totalCookies === 0) {
            elements.cookieLeasesContainer.innerHTML = '<span style="font-size:0.72rem; color:var(--text-dim);">No cookie sessions found in cookies/ directory.</span>';
        } else {
            elements.cookieLeasesContainer.innerHTML = html;
        }
    } catch (e) {
        // Silent fail
    }
}

// ══════════════════════════════════════════════════════
// Lightbox & UI Helpers
// ══════════════════════════════════════════════════════
window.openLightbox = function(src) {
    if (!src || typeof src !== 'string') return;
    const safeSrc = src.trim();
    if (!safeSrc.startsWith('http://') && !safeSrc.startsWith('https://') && (!safeSrc.startsWith('/') || safeSrc.startsWith('//'))) return;

    const overlay = document.createElement('div');
    overlay.className = 'lightbox-overlay';

    const isVideo = /\.(mp4|webm|mov|m4v)(\?.*)?$/i.test(safeSrc);
    let mediaEl;
    if (isVideo) {
        mediaEl = document.createElement('video');
        mediaEl.className = 'lightbox-video';
        mediaEl.src = safeSrc;
        mediaEl.controls = true;
        mediaEl.autoplay = true;
        mediaEl.playsInline = true;
    } else {
        mediaEl = document.createElement('img');
        mediaEl.className = 'lightbox-image';
        mediaEl.src = safeSrc;
    }

    const closeLightbox = () => {
        document.body.style.overflow = '';
        if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
        document.removeEventListener('keydown', onKey);
    };

    const btnClose = document.createElement('button');
    btnClose.className = 'lightbox-close';
    btnClose.textContent = '✕';
    btnClose.addEventListener('click', closeLightbox);

    overlay.appendChild(mediaEl);
    overlay.appendChild(btnClose);

    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) closeLightbox();
    });

    const onKey = (e) => {
        if (e.key === 'Escape') {
            closeLightbox();
        }
    };
    document.addEventListener('keydown', onKey);

    document.body.style.overflow = 'hidden';
    document.body.appendChild(overlay);
};

function getPlatformSvgSmall(platform) {
    const plat = (platform || '').toLowerCase();
    if (plat === 'instagram') {
        return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="20" rx="5" ry="5"></rect><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"></path><line x1="17.5" y1="6.5" x2="17.51" y2="6.5"></line></svg>`;
    } else if (plat === 'x' || plat === 'twitter') {
        return `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>`;
    } else if (plat === 'facebook') {
        return `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/></svg>`;
    } else if (plat === 'telegram') {
        return `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm4.64 6.8c-.15 1.58-.8 5.42-1.13 7.19-.14.75-.42 1-.68 1.03-.58.05-1.02-.38-1.58-.75-.88-.58-1.38-.94-2.23-1.5-.99-.65-.35-1.01.22-1.59.15-.15 2.71-2.48 2.76-2.69a.2.2 0 0 0-.05-.18c-.06-.05-.14-.03-.21-.02-.09.02-1.49.95-4.22 2.79-.4.27-.76.41-1.08.4-.36-.01-1.04-.2-1.55-.37-.63-.2-1.12-.31-1.08-.66.02-.18.27-.36.75-.55 2.92-1.27 4.86-2.11 5.83-2.51 2.78-1.16 3.35-1.36 3.73-1.36.08 0 .27.02.39.12.1.08.13.19.14.27-.01.06.01.24 0 .38z"/></svg>`;
    } else {
        return `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0zm5.01 4.744c.688 0 1.25.561 1.25 1.249a1.25 1.25 0 0 1-2.498.056l-2.597-.547-.8 3.747c1.824.07 3.48.632 4.674 1.488.308-.309.73-.491 1.207-.491.968 0 1.754.786 1.754 1.754 0 .716-.435 1.333-1.01 1.614a3.111 3.111 0 0 1 .042.52c0 2.694-3.13 4.87-7.004 4.87-3.874 0-7.004-2.176-7.004-4.87 0-.183.015-.366.043-.534A1.748 1.748 0 0 1 4.028 12c0-.968.786-1.754 1.754-1.754.463 0 .898.196 1.207.49 1.207-.883 2.878-1.43 4.744-1.487l.885-4.182a.342.342 0 0 1 .14-.197.35.35 0 0 1 .238-.042l2.906.617a1.214 1.214 0 0 1 1.108-.701zM9.25 12C8.56 12 8 12.56 8 13.25c0 .687.56 1.248 1.25 1.248.687 0 1.248-.561 1.248-1.249 0-.688-.561-1.249-1.249-1.249zm5.5 0c-.687 0-1.248.561-1.248 1.25 0 .687.561 1.248 1.249 1.248.688 0 1.249-.561 1.249-1.249 0-.687-.562-1.249-1.25-1.249zm-5.466 3.99a.327.327 0 0 0-.231.094.33.33 0 0 0 0 .463c.842.842 2.484.913 2.961.913.477 0 2.105-.056 2.961-.913a.361.361 0 0 0 .029-.463.33.33 0 0 0-.464 0c-.547.533-1.684.73-2.512.73-.828 0-1.979-.196-2.512-.73a.326.326 0 0 0-.232-.095z"/></svg>`;
    }
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    const safeMsg = escapeHtml(String(message || ''));
    toast.innerHTML = `<span>${safeMsg}</span>`;

    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.add('toast-exit');
        setTimeout(() => toast.remove(), 250);
    }, 3500);
}

function formatNumber(num) {
    if (num === null || num === undefined || num === '') return '0';
    if (typeof num === 'string') {
        const upper = num.toUpperCase().trim();
        if (upper.endsWith('K')) return (parseFloat(upper) * 1e3).toLocaleString();
        if (upper.endsWith('M')) return (parseFloat(upper) * 1e6).toLocaleString();
        if (upper.endsWith('B')) return (parseFloat(upper) * 1e9).toLocaleString();
        const parsed = parseFloat(upper.replace(/,/g, ''));
        if (isNaN(parsed)) return escapeHtml(String(num));
        num = parsed;
    }
    const n = parseInt(num);
    if (isNaN(n)) return '0';
    if (n >= 1_000_000_000) return (n / 1_000_000_000).toFixed(1) + 'B';
    if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
    if (n >= 1_000) return (n / 1_000).toFixed(1) + 'K';
    return n.toLocaleString();
}

function escapeHtml(str) {
    return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

function escapeJs(str) {
    return String(str || '')
        .replace(/\\/g, '\\\\')
        .replace(/'/g, "\\'")
        .replace(/"/g, '\\"')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
}

function safeUrl(url) {
    if (!url || typeof url !== 'string') return '#';
    const trimmed = url.trim();
    if (trimmed.startsWith('http://') || trimmed.startsWith('https://') || (trimmed.startsWith('/') && !trimmed.startsWith('//'))) {
        return encodeURI(trimmed);
    }
    return '#';
}

// ══════════════════════════════════════════════════════
// Autonomous Re-scraping Engine Frontend
// ══════════════════════════════════════════════════════
let autoSyncState = {
    running: false,
    targets: [],
    filterPlat: 'ALL',
    filterSearch: '',
    filterDueOnly: false,
    ws: null,
    countdownTimer: null
};

function setupAutoSyncHub() {
    if (!elements.btnToggleAutoSync) return;

    // Master Toggle Button
    elements.btnToggleAutoSync.addEventListener('click', async () => {
        const isRunning = autoSyncState.running;
        const endpoint = isRunning ? '/api/auto-sync/stop' : '/api/auto-sync/start';
        try {
            elements.btnToggleAutoSync.disabled = true;
            const res = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    interval: elements.syncCfgInterval.value.trim() || '4h',
                    active_window_days: parseInt(elements.syncCfgActiveWindow.value) || 7,
                    pacing: elements.syncCfgPacing.value,
                    concurrency: parseInt(elements.syncCfgConcurrency.value) || 2
                })
            });
            const data = await res.json();
            if (data.status === 'started' || data.status === 'already_running') {
                autoSyncState.running = true;
                showToast('Autonomous Auto-Sync Engine Started', 'success');
            } else {
                autoSyncState.running = false;
                showToast('Autonomous Engine Paused', 'info');
            }
            updateAutoSyncStatusUi();
            loadAutoSyncHub();
        } catch (err) {
            showToast('Failed to toggle auto-sync engine: ' + err.message, 'error');
        } finally {
            elements.btnToggleAutoSync.disabled = false;
        }
    });

    // Force Scan Due Now
    if (elements.btnForceScanAll) {
        elements.btnForceScanAll.addEventListener('click', async () => {
            try {
                elements.btnForceScanAll.disabled = true;
                showToast('Dispatching scan across all due targets...', 'info');
                const res = await fetch('/api/auto-sync/targets');
                const data = await res.json();
                const dueTargets = (data.targets || []).filter(t => t.enabled && t.is_due);
                if (dueTargets.length === 0) {
                    showToast('No targets currently due. Click "Scan" on a target to force sync.', 'info');
                    return;
                }
                for (const t of dueTargets) {
                    await fetch(`/api/auto-sync/targets/${encodeURIComponent(t.target_key)}/scan-now`, { method: 'POST' });
                }
                showToast(`Triggered sync on ${dueTargets.length} due targets!`, 'success');
                setTimeout(loadAutoSyncHub, 1500);
            } catch (e) {
                showToast('Error triggering scan: ' + e.message, 'error');
            } finally {
                elements.btnForceScanAll.disabled = false;
            }
        });
    }

    // Refresh Catalog Button
    if (elements.btnRefreshTargets) {
        elements.btnRefreshTargets.addEventListener('click', () => {
            showToast('Scanning data/ directory for updates...', 'info');
            loadAutoSyncHub();
        });
    }

    // Preset selection updates cadence input
    if (elements.syncIntervalPresets) {
        elements.syncIntervalPresets.addEventListener('change', (e) => {
            if (e.target.value && elements.syncCfgInterval) {
                elements.syncCfgInterval.value = e.target.value;
            }
        });
    }

    // Save Settings
    if (elements.btnSaveSyncConfig) {
        elements.btnSaveSyncConfig.addEventListener('click', async () => {
            try {
                elements.btnSaveSyncConfig.disabled = true;
                const res = await fetch('/api/auto-sync/config', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        interval: elements.syncCfgInterval ? elements.syncCfgInterval.value.trim() || '4h' : '4h',
                        active_window_days: elements.syncCfgActiveWindow ? parseInt(elements.syncCfgActiveWindow.value) || 7 : 7,
                        pacing: elements.syncCfgPacing ? elements.syncCfgPacing.value : 'balanced',
                        concurrency: elements.syncCfgConcurrency ? parseInt(elements.syncCfgConcurrency.value) || 2 : 2
                    })
                });
                const data = await res.json();
                if (data.status === 'success') {
                    showToast('Engine cadence and safeguards saved successfully!', 'success');
                    loadAutoSyncHub();
                }
            } catch (err) {
                showToast('Failed to save settings: ' + err.message, 'error');
            } finally {
                elements.btnSaveSyncConfig.disabled = false;
            }
        });
    }

    // Search filter
    if (elements.syncSearchInput) {
        elements.syncSearchInput.addEventListener('input', (e) => {
            autoSyncState.filterSearch = e.target.value.toLowerCase().trim();
            renderAutoSyncTargetsTable();
        });
    }

    // Platform filter buttons
    if (elements.syncPlatBtns) {
        elements.syncPlatBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                elements.syncPlatBtns.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                autoSyncState.filterPlat = btn.dataset.platform;
                renderAutoSyncTargetsTable();
            });
        });
    }

    // Due only toggle
    if (elements.syncFilterDueOnly) {
        elements.syncFilterDueOnly.addEventListener('change', (e) => {
            autoSyncState.filterDueOnly = e.target.checked;
            renderAutoSyncTargetsTable();
        });
    }

    // Clear logs
    if (elements.btnClearSyncLogs) {
        elements.btnClearSyncLogs.addEventListener('click', () => {
            if (elements.autoSyncTerminal) {
                elements.autoSyncTerminal.innerHTML = '<div class="placeholder-view" style="padding:15px 0;"><span style="color:var(--text-dim);font-size:0.75rem;">Autonomous engine stream cleared</span></div>';
            }
            showToast('Sync stream cleared', 'info');
        });
    }

    // Delegated event handling for targets table
    if (elements.autoSyncTargetsTbody) {
        elements.autoSyncTargetsTbody.addEventListener('change', async (e) => {
            if (e.target.matches('.target-interval-select')) {
                const key = e.target.dataset.key;
                const newInterval = e.target.value;
                try {
                    await fetch(`/api/auto-sync/targets/${encodeURIComponent(key)}/interval`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ interval: newInterval })
                    });
                    showToast(`Updated cadence for ${key} to ${newInterval}`, 'success');
                    loadAutoSyncHub();
                } catch (err) {
                    showToast('Failed to update interval: ' + err.message, 'error');
                }
            } else if (e.target.matches('.target-enable-toggle')) {
                const key = e.target.dataset.key;
                const enabled = e.target.checked;
                try {
                    await fetch(`/api/auto-sync/targets/${encodeURIComponent(key)}/toggle`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ enabled })
                    });
                    showToast(`${enabled ? 'Enabled' : 'Paused'} autonomous scans for ${key}`, 'info');
                    loadAutoSyncHub();
                } catch (err) {
                    showToast('Failed to toggle target: ' + err.message, 'error');
                }
            }
        });

        elements.autoSyncTargetsTbody.addEventListener('click', async (e) => {
            const btn = e.target.closest('.btn-target-scan-now');
            if (!btn) return;
            const key = btn.dataset.key;
            try {
                btn.disabled = true;
                btn.textContent = '...';
                await fetch(`/api/auto-sync/targets/${encodeURIComponent(key)}/scan-now`, { method: 'POST' });
                showToast(`Started on-demand scan for ${key}!`, 'success');
                setTimeout(loadAutoSyncHub, 1000);
            } catch (err) {
                showToast('Failed to trigger scan: ' + err.message, 'error');
                btn.disabled = false;
                btn.textContent = 'Scan';
            }
        });
    }

    // Live countdown timer (tick every 1s)
    if (autoSyncState.countdownTimer) clearInterval(autoSyncState.countdownTimer);
    autoSyncState.countdownTimer = setInterval(tickAutoSyncCountdowns, 1000);

    // Auto-connect websocket
    connectAutoSyncWs();
}

async function loadAutoSyncHub() {
    try {
        const [statusRes, targetsRes] = await Promise.all([
            fetch('/api/auto-sync/status'),
            fetch('/api/auto-sync/targets')
        ]);
        const status = await statusRes.json();
        const targetsData = await targetsRes.json();

        autoSyncState.running = !!status.running;
        autoSyncState.targets = targetsData.targets || [];

        if (elements.autoSyncStatTotal) elements.autoSyncStatTotal.textContent = status.total_monitored || autoSyncState.targets.length;
        if (elements.autoSyncStatDue) elements.autoSyncStatDue.textContent = status.due_count || 0;
        if (elements.autoSyncStatNextDue) elements.autoSyncStatNextDue.textContent = status.next_due_in_human || '—';
        if (status.stats && elements.autoSyncStatYield) {
            elements.autoSyncStatYield.textContent = `+${status.stats.posts_found || 0} / +${status.stats.comments_found || 0}`;
        }

        if (status.config && document.activeElement !== elements.syncCfgInterval) {
            if (elements.syncCfgInterval) elements.syncCfgInterval.value = status.config.default_interval || '4h';
            if (elements.syncCfgActiveWindow) elements.syncCfgActiveWindow.value = status.config.active_window_days || 7;
            if (elements.syncCfgPacing) elements.syncCfgPacing.value = status.config.pacing || 'balanced';
            if (elements.syncCfgConcurrency) elements.syncCfgConcurrency.value = status.config.concurrency || 2;
        }

        updateAutoSyncStatusUi();
        renderAutoSyncTargetsTable();
    } catch (e) {
        console.error('Failed to load auto-sync hub:', e);
    }
}

function updateAutoSyncStatusUi() {
    if (!elements.autoSyncBeacon || !elements.autoSyncStatusLabel || !elements.btnToggleAutoSync) return;
    if (autoSyncState.running) {
        elements.autoSyncBeacon.style.background = 'var(--accent-emerald)';
        elements.autoSyncBeacon.style.boxShadow = '0 0 10px var(--accent-emerald)';
        elements.autoSyncStatusLabel.textContent = 'ENGINE ACTIVE';
        elements.autoSyncStatusLabel.style.color = 'var(--accent-emerald)';
        elements.btnToggleAutoSync.className = 'btn btn-danger btn-small';
        elements.btnToggleAutoSync.innerHTML = `
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="4" width="4" height="16"></rect><rect x="14" y="4" width="4" height="16"></rect></svg>
            Pause Autonomous Engine
        `;
    } else {
        elements.autoSyncBeacon.style.background = '#64748b';
        elements.autoSyncBeacon.style.boxShadow = 'none';
        elements.autoSyncStatusLabel.textContent = 'ENGINE PAUSED';
        elements.autoSyncStatusLabel.style.color = 'var(--text-dim)';
        elements.btnToggleAutoSync.className = 'btn btn-primary btn-small';
        elements.btnToggleAutoSync.innerHTML = `
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg>
            Start Autonomous Engine
        `;
    }
}

function renderAutoSyncTargetsTable() {
    const tbody = elements.autoSyncTargetsTbody;
    if (!tbody) return;

    let list = autoSyncState.targets;

    if (autoSyncState.filterPlat !== 'ALL') {
        list = list.filter(t => t.platform.toLowerCase() === autoSyncState.filterPlat.toLowerCase());
    }

    if (autoSyncState.filterSearch) {
        list = list.filter(t => 
            (t.target_name || '').toLowerCase().includes(autoSyncState.filterSearch) ||
            (t.platform || '').toLowerCase().includes(autoSyncState.filterSearch)
        );
    }

    if (autoSyncState.filterDueOnly) {
        list = list.filter(t => t.is_due);
    }

    if (list.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="8" style="text-align: center; color: var(--text-dim); padding: 36px 0;">
                    No monitored targets match current filter criteria.
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = list.map(t => {
        const plat = (t.platform || '').toLowerCase();
        const platBadgeClass = `badge-${plat}`;
        const isHt = t.is_hashtag;
        const targetIcon = isHt ? '#' : '@';
        const isDue = !!t.is_due;
        const statusBadge = t.status === 'scraping'
            ? `<span class="badge" style="background: rgba(56,189,248,0.15); color: var(--accent-cyan); border: 1px solid var(--accent-cyan); animation: pulse 1.5s infinite;">Scraping</span>`
            : isDue
            ? `<span class="badge" style="background: rgba(230,154,77,0.15); color: var(--accent-amber); border: 1px solid var(--accent-amber);">Due Now</span>`
            : `<span class="badge" style="background: rgba(255,255,255,0.05); color: var(--text-muted);">Idle</span>`;

        const lastScrapedStr = t.last_scraped_at ? formatRelativeTime(t.last_scraped_at) : 'Never';
        const nextDueStr = isDue ? '<strong style="color: var(--accent-amber);">Ready</strong>' : (t.seconds_until_next_run ? formatSeconds(t.seconds_until_next_run) : 'Pending');

        return `
            <tr data-target-key="${escapeHtml(t.target_key)}">
                <td>
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span style="font-family: var(--font-mono); font-weight: 700; color: var(--accent-cyan);">${targetIcon}</span>
                        <span style="font-weight: 600; font-family: var(--font-mono); color: var(--text-primary);">${escapeHtml(t.target_name)}</span>
                        ${isHt ? '<span style="font-size: 0.68rem; padding: 2px 6px; background: rgba(255,255,255,0.06); border-radius: 4px; color: var(--text-dim);">tag</span>' : ''}
                    </div>
                </td>
                <td>
                    <span class="platform-chip ${platBadgeClass}">${plat.toUpperCase()}</span>
                </td>
                <td>${statusBadge}</td>
                <td style="font-family: var(--font-mono); font-size: 0.8rem; color: var(--text-secondary);">
                    ${t.total_posts || 0} posts
                </td>
                <td style="font-size: 0.8rem; color: var(--text-muted);">${lastScrapedStr}</td>
                <td class="next-due-cell" data-sec="${t.seconds_until_next_run || 0}" style="font-family: var(--font-mono); font-size: 0.82rem;">
                    ${nextDueStr}
                </td>
                <td>
                    <select class="select-control target-interval-select" data-key="${escapeHtml(t.target_key)}" style="padding: 4px 8px; font-size: 0.78rem; font-family: var(--font-mono); width: 90px;">
                        <option value="30m" ${t.interval_human === '30m' ? 'selected' : ''}>30m</option>
                        <option value="1h" ${t.interval_human === '1h' ? 'selected' : ''}>1h</option>
                        <option value="2h" ${t.interval_human === '2h' ? 'selected' : ''}>2h</option>
                        <option value="4h" ${t.interval_human === '4h' ? 'selected' : ''}>4h</option>
                        <option value="8h" ${t.interval_human === '8h' ? 'selected' : ''}>8h</option>
                        <option value="12h" ${t.interval_human === '12h' ? 'selected' : ''}>12h</option>
                        <option value="1d" ${t.interval_human === '1d' ? 'selected' : ''}>1d</option>
                        <option value="3d" ${t.interval_human === '3d' ? 'selected' : ''}>3d</option>
                        <option value="7d" ${t.interval_human === '7d' ? 'selected' : ''}>7d</option>
                    </select>
                </td>
                <td style="text-align: right;">
                    <div style="display: flex; gap: 6px; justify-content: flex-end; align-items: center;">
                        <button type="button" class="btn btn-secondary btn-small btn-target-scan-now" data-key="${escapeHtml(t.target_key)}" style="padding: 3px 8px; font-size: 0.75rem;" title="Scan target now">
                            Scan
                        </button>
                        <label class="toggle-label" style="cursor: pointer;" title="${t.enabled ? 'Enabled' : 'Paused'}">
                            <input type="checkbox" class="target-enable-toggle" data-key="${escapeHtml(t.target_key)}" ${t.enabled ? 'checked' : ''} style="accent-color: var(--accent-emerald);">
                        </label>
                    </div>
                </td>
            </tr>
        `;
    }).join('');
}

function tickAutoSyncCountdowns() {
    const cells = document.querySelectorAll('#auto-sync-targets-tbody .next-due-cell');
    cells.forEach(cell => {
        let sec = parseInt(cell.dataset.sec, 10);
        if (isNaN(sec) || sec <= 0) {
            cell.innerHTML = '<strong style="color: var(--accent-amber);">Ready</strong>';
        } else {
            sec -= 1;
            cell.dataset.sec = sec;
            cell.textContent = formatSeconds(sec);
        }
    });
}

function formatSeconds(totalSec) {
    if (totalSec <= 0) return 'Ready';
    if (totalSec < 60) return `${totalSec}s`;
    const m = Math.floor(totalSec / 60);
    const s = totalSec % 60;
    if (m < 60) return `${m}m ${s}s`;
    const h = Math.floor(m / 60);
    const remM = m % 60;
    if (h < 24) return `${h}h ${remM}m`;
    const d = Math.floor(h / 24);
    const remH = h % 24;
    return `${d}d ${remH}h`;
}

function formatRelativeTime(isoString) {
    if (!isoString) return 'Never';
    try {
        const dt = new Date(isoString);
        const now = new Date();
        const diffMs = now - dt;
        const diffSec = Math.floor(diffMs / 1000);
        if (diffSec < 60) return 'Just now';
        const diffM = Math.floor(diffSec / 60);
        if (diffM < 60) return `${diffM}m ago`;
        const diffH = Math.floor(diffM / 60);
        const diffD = Math.floor(diffH / 24);
        return `${diffD}d ago`;
    } catch {
        return isoString;
    }
}

function connectAutoSyncWs() {
    if (autoSyncState.ws) {
        if (autoSyncState.ws.readyState === WebSocket.OPEN || autoSyncState.ws.readyState === WebSocket.CONNECTING) {
            return;
        }
        autoSyncState.ws.onclose = null;
        try { autoSyncState.ws.close(); } catch {}
        autoSyncState.ws = null;
    }

    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${proto}//${location.host}/ws/auto-sync`;
    try {
        const ws = new WebSocket(wsUrl);
        autoSyncState.ws = ws;

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                appendAutoSyncLog(data);
                if (data.type === 'cycle_complete') {
                    loadAutoSyncHub();
                }
            } catch {}
        };

        ws.onclose = () => {
            if (autoSyncState.ws === ws) {
                autoSyncState.ws = null;
                setTimeout(connectAutoSyncWs, 5000);
            }
        };
    } catch (e) {
        console.debug('AutoSync WS connect note:', e);
    }
}

function appendAutoSyncLog(log) {
    const term = elements.autoSyncTerminal;
    if (!term) return;

    const div = document.createElement('div');
    const level = log.level || 'INFO';
    div.className = `log-entry log-${level}`;
    const ts = log.timestamp ? `[${log.timestamp.split(' ')[1] || log.timestamp}]` : '';
    div.innerHTML = `
        <span class="log-ts">${escapeHtml(ts)}</span>
        <span class="log-level">${escapeHtml(level)}</span>
        <span class="log-msg">${escapeHtml(log.message || '')}</span>
    `;
    term.appendChild(div);
    term.scrollTop = term.scrollHeight;

    while (term.children.length > 500) {
        term.removeChild(term.firstChild);
    }
}

// ──────────────────────────────────────────────────────
// Telemetry Reliability Monitor (Phase 1)
// ──────────────────────────────────────────────────────
async function updateTelemetryPill() {
    const pill = document.getElementById('telemetry-pill-text');
    try {
        const res = await fetch('/api/telemetry/stats?hours=168');
        if (!res.ok) {
            if (pill) pill.textContent = `Telemetry (${res.status === 404 ? 'Check Port 8080' : 'Offline'})`;
            return;
        }
        const data = await res.json();
        if (pill) {
            const total = data.total || 0;
            const rate = data.success_rate !== undefined ? data.success_rate : 100;
            pill.textContent = `Telemetry: ${total} runs (${rate}%)`;
        }
    } catch (err) {
        if (pill) pill.textContent = 'Telemetry (Ready)';
        console.debug('Telemetry update note:', err);
    }
}

async function loadTelemetryModal(platform = '') {
    const totalEl = document.getElementById('tel-total');
    const rateEl = document.getElementById('tel-success-rate');
    const compEl = document.getElementById('tel-avg-comp');
    const latEl = document.getElementById('tel-avg-latency');
    const tbody = document.getElementById('tel-tbody');

    try {
        const statsUrl = platform ? `/api/telemetry/stats?platform=${encodeURIComponent(platform)}&hours=168` : '/api/telemetry/stats?hours=168';
        const recentUrl = platform ? `/api/telemetry/recent?platform=${encodeURIComponent(platform)}&limit=50` : '/api/telemetry/recent?limit=50';

        const [statsRes, recentRes] = await Promise.all([
            fetch(statsUrl),
            fetch(recentUrl)
        ]);

        if (statsRes.ok) {
            const s = await statsRes.json();
            if (totalEl) totalEl.textContent = s.total || 0;
            if (rateEl) {
                const sr = s.success_rate !== undefined ? s.success_rate : 100;
                rateEl.textContent = `${sr}%`;
                rateEl.style.color = sr >= 90 ? '#10b981' : (sr >= 70 ? '#f59e0b' : '#ef4444');
            }
            if (compEl) {
                const comp = Math.round((s.avg_completeness || 0) * 100);
                compEl.textContent = `${comp}%`;
            }
            if (latEl) latEl.textContent = `${Math.round(s.avg_latency_ms || 0)} ms`;
        }

        if (recentRes.ok && tbody) {
            const list = await recentRes.json();
            if (!list || list.length === 0) {
                tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; color:var(--text-muted); padding:20px;">No telemetry records found for this scope.</td></tr>';
                return;
            }

            tbody.innerHTML = list.map(r => {
                const verd = r.verdict || 'unknown';
                let badgeColor = '#10b981';
                if (verd === 'partial') { badgeColor = '#f59e0b'; }
                else if (['blocked', 'challenge_wall', 'error'].includes(verd)) { badgeColor = '#ef4444'; }
                else if (['schema_drift', 'anomaly'].includes(verd)) { badgeColor = '#a855f7'; }

                const ts = (r.ts || '').replace('T', ' ').substring(0, 19);
                const compPct = Math.round((r.completeness || 0) * 100);
                const lat = r.latency_ms ? `${Math.round(r.latency_ms)}ms` : '-';
                const status = r.http_status || '-';

                return `
                    <tr style="border-bottom: 1px solid var(--border-subtle);">
                        <td style="padding: 6px 10px; font-family: var(--font-mono); font-size: 0.75rem;">${r.id}</td>
                        <td style="padding: 6px 10px; font-family: var(--font-mono); font-size: 0.75rem; color: var(--text-muted);">${escapeHtml(ts)}</td>
                        <td style="padding: 6px 10px; font-weight: 600; text-transform: uppercase; font-size: 0.75rem;">${escapeHtml(r.platform)}</td>
                        <td style="padding: 6px 10px; font-size: 0.75rem;">${escapeHtml(r.target)}</td>
                        <td style="padding: 6px 10px; font-size: 0.75rem; color: var(--text-muted);">${escapeHtml(r.content_type)}</td>
                        <td style="padding: 6px 10px; font-family: var(--font-mono); font-size: 0.75rem;">${escapeHtml(String(status))}</td>
                        <td style="padding: 6px 10px; font-family: var(--font-mono); font-size: 0.75rem;">${escapeHtml(lat)}</td>
                        <td style="padding: 6px 10px; font-size: 0.75rem;">
                            <span style="display: inline-block; width: 40px; text-align: right; margin-right: 6px;">${compPct}%</span>
                            <div style="display: inline-block; width: 40px; height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; vertical-align: middle;">
                                <div style="width: ${compPct}%; height: 100%; background: ${compPct >= 80 ? '#10b981' : (compPct >= 50 ? '#f59e0b' : '#ef4444')}; border-radius: 3px;"></div>
                            </div>
                        </td>
                        <td style="padding: 6px 10px;">
                            <span style="font-size: 0.7rem; padding: 2px 6px; border-radius: 4px; font-weight: 600; background: ${badgeColor}20; color: ${badgeColor}; border: 1px solid ${badgeColor}40;">
                                ${escapeHtml(verd)}
                            </span>
                        </td>
                    </tr>
                `;
            }).join('');
        }
    } catch (err) {
        if (tbody) {
            tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; color:#ef4444; padding:20px;">Failed to load telemetry: ${escapeHtml(err.message)}</td></tr>`;
        }
    }
}

function initTelemetryUI() {
    const btnOpen = document.getElementById('btn-open-telemetry');
    const modal = document.getElementById('telemetry-modal');
    const btnClose = document.getElementById('btn-close-telemetry');
    const btnRefresh = document.getElementById('btn-refresh-telemetry');
    const filter = document.getElementById('tel-platform-filter');

    if (btnOpen && modal) {
        btnOpen.addEventListener('click', () => {
            modal.style.display = 'flex';
            loadTelemetryModal(filter ? filter.value : '');
        });
    }

    if (btnClose && modal) {
        btnClose.addEventListener('click', () => {
            modal.style.display = 'none';
        });
    }

    if (modal) {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.style.display = 'none';
            }
        });
    }

    if (btnRefresh) {
        btnRefresh.addEventListener('click', () => {
            loadTelemetryModal(filter ? filter.value : '');
        });
    }

    if (filter) {
        filter.addEventListener('change', () => {
            loadTelemetryModal(filter.value);
        });
    }

    updateTelemetryPill();
    setInterval(updateTelemetryPill, 30000);
}

// ══════════════════════════════════════════════════════
// OSINT Network Graph & Relationship Intelligence
// ══════════════════════════════════════════════════════
let visNetworkInstance = null;
let rawGraphData = null;

function setupNetworkGraph() {
    if (elements.graphPlatformFilter) {
        elements.graphPlatformFilter.addEventListener('change', () => {
            const plat = elements.graphPlatformFilter.value;
            const btnMaltego = document.getElementById('btn-export-maltego');
            const btnGexf = document.getElementById('btn-export-gexf');
            if (btnMaltego) btnMaltego.href = plat ? `/api/export/graph/maltego?platform=${encodeURIComponent(plat)}` : '/api/export/graph/maltego';
            if (btnGexf) btnGexf.href = plat ? `/api/export/graph/gexf?platform=${encodeURIComponent(plat)}` : '/api/export/graph/gexf';
            loadNetworkGraph();
        });
    }
    if (elements.graphToggleEntities) {
        elements.graphToggleEntities.addEventListener('change', () => loadNetworkGraph());
    }
    if (elements.graphTogglePhysics) {
        elements.graphTogglePhysics.addEventListener('change', () => {
            if (visNetworkInstance) {
                visNetworkInstance.setOptions({
                    physics: { enabled: elements.graphTogglePhysics.checked }
                });
            }
        });
    }
    if (elements.btnRefreshGraph) {
        elements.btnRefreshGraph.addEventListener('click', () => loadNetworkGraph());
    }
    if (elements.btnFitGraph) {
        elements.btnFitGraph.addEventListener('click', () => {
            if (visNetworkInstance) {
                visNetworkInstance.fit({
                    animation: { duration: 600, easingFunction: 'easeInOutQuad' }
                });
            }
        });
    }
}

async function loadNetworkGraph() {
    if (elements.visGraphLoading) {
        elements.visGraphLoading.style.display = 'flex';
        elements.visGraphLoading.innerHTML = `
            <div class="spinner" style="width: 32px; height: 32px; border: 3px solid rgba(56, 189, 248, 0.2); border-top-color: var(--accent-cyan); border-radius: 50%; animation: spin 0.8s linear infinite;"></div>
            <p style="margin-top: 14px; font-size: 0.85rem;">Calculating force-directed network physics...</p>
        `;
    }

    const platform = elements.graphPlatformFilter ? elements.graphPlatformFilter.value : '';
    const includeEntities = elements.graphToggleEntities ? elements.graphToggleEntities.checked : true;

    const queryParams = new URLSearchParams();
    if (platform) queryParams.set('platform', platform);
    queryParams.set('include_entities', includeEntities ? 'true' : 'false');
    queryParams.set('max_nodes', '300');

    try {
        const resp = await fetch(`/api/graph/network?${queryParams.toString()}`);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        rawGraphData = data;

        // Update summary metrics pills
        const metrics = data.metrics || {};
        if (elements.graphStatNodes) elements.graphStatNodes.textContent = metrics.node_count || 0;
        if (elements.graphStatEdges) elements.graphStatEdges.textContent = metrics.edge_count || 0;
        if (elements.graphStatTargets) elements.graphStatTargets.textContent = metrics.target_count || 0;
        if (elements.graphStatBridges) elements.graphStatBridges.textContent = metrics.bridge_count || 0;

        renderEmptyNodeInspector();

        if (typeof vis === 'undefined' || !vis.Network) {
            // Attempt dynamic load of local vendor bundle
            const loaded = await new Promise((resolve) => {
                const s = document.createElement('script');
                s.src = '/js/vendor/vis-network.min.js';
                s.onload = () => resolve(typeof vis !== 'undefined' && !!vis.Network);
                s.onerror = () => resolve(false);
                document.head.appendChild(s);
            });

            if (!loaded || typeof vis === 'undefined' || !vis.Network) {
                if (elements.visGraphLoading) {
                    elements.visGraphLoading.innerHTML = `
                        <div style="text-align: center; color: var(--accent-rose); padding: 20px;">
                            <p style="font-weight: 600; margin-bottom: 6px;">Vis.js Library Unavailable</p>
                            <p style="font-size: 0.8rem; opacity: 0.8;">Ensure /js/vendor/vis-network.min.js is accessible.</p>
                        </div>
                    `;
                }
                return;
            }
        }

        const nodes = data.nodes || [];
        const edges = data.edges || [];

        if (nodes.length === 0) {
            if (elements.visGraphLoading) {
                elements.visGraphLoading.style.display = 'flex';
                elements.visGraphLoading.innerHTML = `
                    <div style="text-align: center; color: var(--text-dim); padding: 20px;">
                        <p style="font-size: 0.95rem; font-weight: 600; margin-bottom: 6px;">No Relationship Data Found</p>
                        <p style="font-size: 0.8rem;">Run scrapers to capture targets, comments, and IOCs to generate graph correlation.</p>
                    </div>
                `;
            }
            if (visNetworkInstance) {
                visNetworkInstance.destroy();
                visNetworkInstance = null;
            }
            return;
        }

        const visNodes = new vis.DataSet(nodes);
        const visEdges = new vis.DataSet(edges);

        const container = elements.visNetworkCanvas;
        if (!container) return;

        const options = {
            nodes: {
                shape: 'dot',
                font: {
                    color: '#cbd5e1',
                    face: 'Inter, system-ui, sans-serif',
                    size: 12,
                    strokeWidth: 2,
                    strokeColor: '#0a0f1d'
                },
                scaling: {
                    min: 12,
                    max: 36
                }
            },
            edges: {
                color: {
                    color: 'rgba(255, 255, 255, 0.14)',
                    highlight: '#38bdf8',
                    hover: '#38bdf8'
                },
                smooth: {
                    type: 'continuous',
                    roundness: 0.25
                }
            },
            physics: {
                enabled: elements.graphTogglePhysics ? elements.graphTogglePhysics.checked : true,
                solver: 'forceAtlas2Based',
                forceAtlas2Based: {
                    gravitationalConstant: -40,
                    centralGravity: 0.006,
                    springLength: 85,
                    springConstant: 0.06,
                    damping: 0.88,
                    avoidOverlap: 0.35
                },
                stabilization: {
                    enabled: true,
                    iterations: 100,
                    updateInterval: 25
                }
            },
            interaction: {
                hover: true,
                tooltipDelay: 150,
                hideEdgesOnDrag: true,
                zoomView: true,
                dragView: true
            }
        };

        if (visNetworkInstance) {
            visNetworkInstance.destroy();
        }

        visNetworkInstance = new vis.Network(container, { nodes: visNodes, edges: visEdges }, options);

        visNetworkInstance.on('selectNode', (params) => {
            if (params.nodes && params.nodes.length > 0) {
                const nodeId = params.nodes[0];
                const nodeData = nodes.find(n => n.id === nodeId);
                if (nodeData) {
                    renderNodeInspector(nodeData);
                }
            }
        });

        visNetworkInstance.on('deselectNode', () => {
            renderEmptyNodeInspector();
        });

        visNetworkInstance.on('click', (params) => {
            if (!params.nodes || params.nodes.length === 0) {
                renderEmptyNodeInspector();
            }
        });

        visNetworkInstance.on('stabilizationIterationsDone', () => {
            if (elements.visGraphLoading) {
                elements.visGraphLoading.style.display = 'none';
            }
        });

        setTimeout(() => {
            if (elements.visGraphLoading) {
                elements.visGraphLoading.style.display = 'none';
            }
        }, 1500);

    } catch (err) {
        console.error('Failed to load network graph:', err);
        if (elements.visGraphLoading) {
            elements.visGraphLoading.style.display = 'flex';
            elements.visGraphLoading.innerHTML = `
                <div style="text-align: center; color: var(--accent-rose); padding: 20px;">
                    <p style="font-weight: 600; margin-bottom: 4px;">Failed to Load Graph Data</p>
                    <p style="font-size: 0.8rem; opacity: 0.7;">${escapeHtml(err.message)}</p>
                </div>
            `;
        }
    }
}

function renderNodeInspector(node) {
    if (!elements.graphInspectorBody) return;

    const isBridge = node.is_bridge;
    const isTarget = node.group === 'target';
    const isEntity = node.group && node.group.startsWith('entity_');
    const degree = node.degree || 0;
    const targets = node.connected_targets || [];

    let typeBadge = '';
    if (isTarget) {
        typeBadge = '<span class="badge" style="background: rgba(56, 189, 248, 0.2); color: var(--accent-cyan); border: 1px solid var(--accent-cyan);">PRIMARY TARGET</span>';
    } else if (isBridge) {
        typeBadge = '<span class="badge" style="background: rgba(244, 63, 94, 0.2); color: var(--accent-rose); border: 1px solid var(--accent-rose);">CROSS-TARGET BRIDGE</span>';
    } else if (isEntity) {
        typeBadge = `<span class="badge" style="background: rgba(245, 158, 11, 0.2); color: var(--accent-amber); border: 1px solid var(--accent-amber);">${escapeHtml(node.group.replace('entity_', '').toUpperCase())} IOC</span>`;
    } else {
        typeBadge = '<span class="badge" style="background: rgba(255, 255, 255, 0.1); color: var(--text-dim);">USER / COMMENTER</span>';
    }

    let targetsListHtml = '';
    if (targets.length > 0) {
        targetsListHtml = `
            <div style="margin-top: 14px;">
                <span style="font-size: 0.75rem; color: var(--text-dim); text-transform: uppercase; font-weight: 600;">Connected Targets (${targets.length})</span>
                <div style="display: flex; flex-direction: column; gap: 6px; margin-top: 6px; max-height: 160px; overflow-y: auto;">
                    ${targets.map(t => `
                        <div style="display: flex; justify-content: space-between; align-items: center; background: rgba(0,0,0,0.3); padding: 5px 8px; border-radius: 4px; font-size: 0.78rem; border: 1px solid var(--border-subtle);">
                            <span style="font-family: var(--font-mono); color: #fff;">@${escapeHtml(t)}</span>
                            <button type="button" class="btn btn-secondary btn-small" style="padding: 2px 6px; font-size: 0.7rem;" onclick="navigateToTargetVault('', '${escapeJs(t)}')">Vault &rarr;</button>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }

    let actionBtnHtml = '';
    if (isTarget) {
        const plat = node.platform || '';
        actionBtnHtml = `
            <button type="button" class="btn btn-primary" style="width: 100%; margin-top: 16px; font-size: 0.8rem; padding: 8px;" onclick="navigateToTargetVault('${escapeJs(plat)}', '${escapeJs(node.label)}')">
                Open in Data Vault &rarr;
            </button>
        `;
    } else {
        actionBtnHtml = `
            <button type="button" class="btn btn-secondary" style="width: 100%; margin-top: 16px; font-size: 0.8rem; padding: 8px;" onclick="searchEntityInVault('${escapeJs(node.label)}')">
                Search in Data Vault (FTS) &rarr;
            </button>
        `;
    }

    elements.graphInspectorBody.innerHTML = `
        <div style="display: flex; flex-direction: column; gap: 10px;">
            <div style="border-bottom: 1px solid var(--border-subtle); padding-bottom: 12px;">
                <div style="margin-bottom: 8px;">${typeBadge}</div>
                <div style="font-size: 1.05rem; font-weight: 700; color: #fff; word-break: break-all; font-family: var(--font-mono);">
                    ${escapeHtml(node.label || node.id)}
                </div>
                ${node.platform ? `<div style="font-size: 0.75rem; color: var(--text-dim); margin-top: 2px; text-transform: uppercase;">Platform: ${escapeHtml(node.platform)}</div>` : ''}
            </div>

            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 0.8rem;">
                <div style="background: rgba(255,255,255,0.03); padding: 8px; border-radius: 4px; border: 1px solid var(--border-subtle);">
                    <div style="font-size: 0.7rem; color: var(--text-dim); text-transform: uppercase;">Connections</div>
                    <div style="font-size: 1.1rem; font-weight: 700; color: var(--accent-cyan); font-family: var(--font-mono); margin-top: 2px;">${degree}</div>
                </div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px; border-radius: 4px; border: 1px solid var(--border-subtle);">
                    <div style="font-size: 0.7rem; color: var(--text-dim); text-transform: uppercase;">Bridge Degree</div>
                    <div style="font-size: 1.1rem; font-weight: 700; color: ${isBridge ? 'var(--accent-rose)' : 'var(--text-dim)'}; font-family: var(--font-mono); margin-top: 2px;">
                        ${targets.length} Target${targets.length !== 1 ? 's' : ''}
                    </div>
                </div>
            </div>

            ${targetsListHtml}
            ${actionBtnHtml}
        </div>
    `;
}

function renderEmptyNodeInspector() {
    if (!elements.graphInspectorBody) return;
    elements.graphInspectorBody.innerHTML = `
        <div class="placeholder-view" style="padding: 20px 0; text-align: center;">
            <p style="font-size: 0.8rem; opacity: 0.6;">Click any node in the canvas to inspect connections, degree centrality, and linked evidence.</p>
        </div>
    `;
}

window.navigateToTargetVault = function(platform, target) {
    const dataTabBtn = document.querySelector('.tab-btn[data-tab="data-browser"]');
    if (dataTabBtn) dataTabBtn.click();
    if (elements.vaultSearchInput && target) {
        elements.vaultSearchInput.value = target;
        elements.vaultSearchInput.dispatchEvent(new Event('input', { bubbles: true }));
    }
};

window.searchEntityInVault = function(term) {
    const dataTabBtn = document.querySelector('.tab-btn[data-tab="data-browser"]');
    if (dataTabBtn) dataTabBtn.click();
    if (elements.globalFtsInput && term) {
        elements.globalFtsInput.value = term;
        if (elements.btnGlobalFtsSearch) elements.btnGlobalFtsSearch.click();
    }
};

// ══════════════════════════════════════════════════════
// Boot
// ══════════════════════════════════════════════════════
document.addEventListener('DOMContentLoaded', init);

