import React, { useState, useEffect, useMemo } from 'react';
import { api } from '../api';
import CytoscapeGraph from './CytoscapeGraph';
import {
  FiShare2,
  FiDownload,
  FiRefreshCw,
  FiLayers,
  FiUsers,
  FiGlobe,
  FiSearch,
  FiX,
  FiMaximize2,
  FiAward
} from 'react-icons/fi';

import PageHeader from './ui/PageHeader';
import KpiStrip from './ui/KpiStrip';
import Button from './ui/Button';
import Chip from './ui/Chip';

export default function FleetNetworkGraph() {
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [stats, setStats] = useState({
    total_nodes: 0,
    total_edges: 0,
    monitored_targets: 0,
    cross_target_bridges: 0,
  });
  const [kolRankings, setKolRankings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedNode, setSelectedNode] = useState(null);
  const [nodeSearch, setNodeSearch] = useState('');
  const [showExportMenu, setShowExportMenu] = useState(false);

  // Source selection: 'unified' (FalkorDB Global Graph) vs 'fleet' (Osam ScrapeFleet)
  const [sourceMode, setSourceMode] = useState('unified');

  // Filters
  const [includeIocs, setIncludeIocs] = useState(true);
  const [selectedPlatform, setSelectedPlatform] = useState('ALL');
  const [layoutMode, setLayoutMode] = useState('cose'); // 'cose' (Force) | 'concentric' (Radial) | 'breadthfirst' (Hierarchy)

  const loadGraph = async () => {
    setLoading(true);
    try {
      if (sourceMode === 'unified') {
        const topoRes = await api.getNetworkTopology('global').catch(() => null);
        if (topoRes && topoRes.nodes && topoRes.nodes.length > 0) {
          setGraphData({
            nodes: topoRes.nodes || [],
            edges: topoRes.edges || [],
          });
          setStats({
            total_nodes: topoRes.stats?.node_count || topoRes.nodes.length,
            total_edges: topoRes.stats?.edge_count || topoRes.edges.length,
            monitored_targets: topoRes.stats?.target_count || 34,
            cross_target_bridges: topoRes.stats?.bridge_count || 0,
          });
          const kols = (topoRes.nodes || [])
            .filter((n) => n.isKOL || n.degree >= 3)
            .sort((a, b) => (b.pagerank || b.degree || 0) - (a.pagerank || a.degree || 0))
            .slice(0, 15)
            .map((n) => ({
              handle: n.label || n.id,
              tier: n.tier || 'INFLUENCER',
              pagerank: n.pagerank || 0.05,
              degree: n.degree || 1,
            }));
          setKolRankings(kols);
          setLoading(false);
          return;
        }
      }

      // Fallback
      const [gRes, sRes] = await Promise.all([
        api.getFleetNetworkGraph({
          limit: 1500,
          include_iocs: includeIocs,
          platform: selectedPlatform !== 'ALL' ? selectedPlatform : undefined,
        }).catch(() => ({ nodes: [], edges: [] })),
        api.getFleetNetworkStats().catch(() => null),
      ]);

      const rawNodes = gRes?.nodes || [];
      const rawEdges = gRes?.edges || [];

      if (sRes) {
        setStats({
          total_nodes: sRes.total_nodes ?? sRes.node_count ?? rawNodes.length,
          total_edges: sRes.total_edges ?? sRes.edge_count ?? rawEdges.length,
          monitored_targets: sRes.monitored_targets ?? sRes.target_count ?? 0,
          cross_target_bridges: sRes.cross_target_bridges ?? sRes.bridge_count ?? 0,
        });
      }

      const cyNodes = rawNodes.map((n) => ({
        id: String(n.id),
        label: n.label || n.id,
        category: n.group || 'entity',
        degree: n.value || n.degree || 1,
        isKOL: (n.value || n.degree || 1) >= 4 || n.group === 'target',
        metadata: {
          title: n.title || '',
          group: n.group,
          platform: n.platform,
        },
      }));

      const cyEdges = rawEdges.map((e, idx) => ({
        id: e.id || `e_${idx}`,
        source: String(e.from || e.source),
        target: String(e.to || e.target),
        relation: e.label || e.relation || 'LINKED_TO',
      }));

      setGraphData({ nodes: cyNodes, edges: cyEdges });

      const kols = [...cyNodes]
        .sort((a, b) => (b.degree || 0) - (a.degree || 0))
        .slice(0, 15)
        .map((n) => ({
          handle: n.id.replace(/^(user:|target:[a-z]+:)/, '@'),
          tier: 'COMMUNITY_NODE',
          degree: n.degree,
        }));
      setKolRankings(kols);
    } catch (err) {
      console.error('Failed to load network topology:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph();
  }, [sourceMode, includeIocs, selectedPlatform]);

  const handleExport = (format) => {
    setShowExportMenu(false);
    const url = `/api/fleet/export/graph/${format}`;
    window.open(url, '_blank');
  };

  const filteredKols = useMemo(() => {
    if (!nodeSearch.trim()) return kolRankings;
    const q = nodeSearch.toLowerCase();
    return kolRankings.filter((k) => k.handle.toLowerCase().includes(q));
  }, [kolRankings, nodeSearch]);

  return (
    <div className="network-intelligence-page" style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* ─── PageHeader (§8.5) ─── */}
      <PageHeader
        icon={<FiShare2 size={18} style={{ color: 'var(--accent)' }} />}
        title="Network Intelligence"
        subtitle="Graph topology, Louvain community clusters & influence bridge analysis"
        onRefresh={loadGraph}
        refreshing={loading}
        actions={
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', position: 'relative' }}>
            {/* Source Mode Toggle */}
            <div style={{ display: 'flex', backgroundColor: 'var(--bg-surface-2)', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', padding: '2px' }}>
              <button
                type="button"
                onClick={() => setSourceMode('unified')}
                className={`ui-btn ui-btn-sm ${sourceMode === 'unified' ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                style={{ fontSize: '11px', padding: '3px 8px' }}
              >
                <FiGlobe size={11} style={{ marginRight: '4px' }} />
                Unified
              </button>
              <button
                type="button"
                onClick={() => setSourceMode('fleet')}
                className={`ui-btn ui-btn-sm ${sourceMode === 'fleet' ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                style={{ fontSize: '11px', padding: '3px 8px' }}
              >
                <FiUsers size={11} style={{ marginRight: '4px' }} />
                Collection Fleet
              </button>
            </div>

            {/* Export ▾ Menu */}
            <div style={{ position: 'relative' }}>
              <Button
                variant="secondary"
                size="sm"
                icon={FiDownload}
                onClick={() => setShowExportMenu(!showExportMenu)}
              >
                Export ▾
              </Button>
              {showExportMenu && (
                <div
                  style={{
                    position: 'absolute',
                    top: 'calc(100% + 4px)',
                    right: 0,
                    width: '160px',
                    backgroundColor: 'var(--bg-surface-2)',
                    border: '1px solid var(--border-strong)',
                    borderRadius: 'var(--radius-sm)',
                    boxShadow: 'var(--shadow-menu)',
                    padding: '4px',
                    zIndex: 50,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '2px',
                  }}
                >
                  <button
                    type="button"
                    onClick={() => handleExport('maltego')}
                    className="ui-btn ui-btn-ghost ui-btn-sm"
                    style={{ justifyContent: 'flex-start', width: '100%', fontSize: '11px' }}
                  >
                    Maltego CSV
                  </button>
                  <button
                    type="button"
                    onClick={() => handleExport('gexf')}
                    className="ui-btn ui-btn-ghost ui-btn-sm"
                    style={{ justifyContent: 'flex-start', width: '100%', fontSize: '11px' }}
                  >
                    Gephi GEXF
                  </button>
                </div>
              )}
            </div>
          </div>
        }
      />

      {/* ─── KpiStrip (§8.5) ─── */}
      <KpiStrip
        items={[
          {
            label: 'Total Graph Nodes',
            value: (stats.total_nodes || graphData.nodes.length).toLocaleString(),
            subtext: 'Cataloged accounts & entities',
          },
          {
            label: 'Relationships / Edges',
            value: (stats.total_edges || graphData.edges.length).toLocaleString(),
            subtext: 'Observed social links & interactions',
          },
          {
            label: 'Monitored Targets',
            value: stats.monitored_targets || 0,
            subtext: 'Primary tracked entities',
          },
          {
            label: 'Cross-Target Bridges',
            value: stats.cross_target_bridges || 0,
            subtext: stats.cross_target_bridges === 0 ? 'No bridges detected between monitored targets' : 'Inter-target conduits',
            statusDot: stats.cross_target_bridges > 0 ? 'warning' : 'ok',
          },
        ]}
      />

      {/* ─── Main Content: Canvas (flex) + Right Rail (320px) (§8.5) ─── */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 320px', gap: '16px', alignItems: 'stretch' }}>
        {/* Graph Canvas Panel */}
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '16px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
            minHeight: '620px',
            position: 'relative',
          }}
        >
          {/* Canvas Toolbar: Layout controls renamed per §8.5 */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Layout:</span>
              <div style={{ display: 'flex', backgroundColor: 'var(--bg-surface-2)', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', padding: '2px' }}>
                <button
                  type="button"
                  onClick={() => setLayoutMode('cose')}
                  className={`ui-btn ui-btn-sm ${layoutMode === 'cose' ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                  style={{ fontSize: '11px', padding: '2px 8px' }}
                >
                  Force
                </button>
                <button
                  type="button"
                  onClick={() => setLayoutMode('concentric')}
                  className={`ui-btn ui-btn-sm ${layoutMode === 'concentric' ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                  style={{ fontSize: '11px', padding: '2px 8px' }}
                >
                  Radial
                </button>
                <button
                  type="button"
                  onClick={() => setLayoutMode('breadthfirst')}
                  className={`ui-btn ui-btn-sm ${layoutMode === 'breadthfirst' ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                  style={{ fontSize: '11px', padding: '2px 8px' }}
                >
                  Hierarchy
                </button>
              </div>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer', fontSize: '11px', color: 'var(--text-secondary)' }}>
                <input
                  type="checkbox"
                  checked={includeIocs}
                  onChange={(e) => setIncludeIocs(e.target.checked)}
                />
                <span>Include Entities</span>
              </label>
            </div>
          </div>

          {/* Cytoscape Canvas with Progress Feedback */}
          <div style={{ flex: 1, position: 'relative', minHeight: '520px', borderRadius: 'var(--radius-sm)', overflow: 'hidden' }}>
            {loading ? (
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: 'var(--bg-surface-2)',
                  color: 'var(--text-secondary)',
                  gap: '8px',
                }}
              >
                <FiRefreshCw className="spin" size={24} style={{ color: 'var(--accent)' }} />
                <div style={{ fontSize: '13px' }}>
                  Loading {graphData.nodes.length > 0 ? `${graphData.nodes.length} nodes` : 'topology & Louvain clusters'}...
                </div>
              </div>
            ) : graphData.nodes.length > 0 ? (
              <CytoscapeGraph
                graphData={graphData}
                onNodeClick={(node) => setSelectedNode(node)}
              />
            ) : (
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: 'var(--text-muted)',
                }}
              >
                <FiLayers size={32} style={{ marginBottom: '8px', opacity: 0.6 }} />
                <p style={{ margin: 0, fontSize: '13px' }}>
                  No network nodes cataloged. Start a collection mission to build topology.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* ─── Right Rail (320px, Always Visible) (§8.5) ─── */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {/* Node Search */}
          <div style={{ position: 'relative' }}>
            <FiSearch size={13} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
            <input
              type="text"
              placeholder="Search nodes or handles..."
              value={nodeSearch}
              onChange={(e) => setNodeSearch(e.target.value)}
              style={{
                width: '100%',
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '6px 12px 6px 30px',
                fontSize: '12px',
                color: 'var(--text-primary)',
                outline: 'none',
              }}
            />
          </div>

          {/* Legend Panel */}
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-md)',
              padding: '12px 14px',
            }}
          >
            <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '8px' }}>
              Legend (Community Encoding)
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '6px', fontSize: '11px', color: 'var(--text-secondary)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#ef4444' }} />
                <span>Target</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#2e72d2' }} />
                <span>Entity</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#10b981' }} />
                <span>Bridge Node</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#f59e0b' }} />
                <span>Influencer</span>
              </div>
            </div>
          </div>

          {/* Selected Node Summary */}
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-md)',
              padding: '14px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px', borderBottom: '1px solid var(--border)', paddingBottom: '6px' }}>
              <span style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)' }}>
                Selected Node
              </span>
              {selectedNode && (
                <button
                  type="button"
                  onClick={() => setSelectedNode(null)}
                  style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: 0 }}
                >
                  <FiX size={13} />
                </button>
              )}
            </div>

            {selectedNode ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '12px' }}>
                <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                  {selectedNode.data?.label || selectedNode.id}
                </div>
                <div style={{ color: 'var(--text-secondary)' }}>
                  Degree: <strong>{selectedNode.data?.degree || 1} connections</strong>
                </div>
                {selectedNode.data?.category && (
                  <div>
                    <Chip type="type" label={selectedNode.data.category} />
                  </div>
                )}
              </div>
            ) : (
              <p style={{ margin: 0, fontSize: '12px', color: 'var(--text-muted)' }}>
                Select a node in the graph to inspect connections and metadata.
              </p>
            )}
          </div>

          {/* Top Influential Accounts & Bridges List (Moved UP per §8.5) */}
          <div
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-md)',
              padding: '14px',
              display: 'flex',
              flexDirection: 'column',
              gap: '10px',
              maxHeight: '380px',
              overflowY: 'auto',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border)', paddingBottom: '6px' }}>
              <span style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)' }}>
                Top Accounts &amp; Bridges
              </span>
              <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>
                {filteredKols.length} listed
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              {filteredKols.map((kol, idx) => (
                <div
                  key={idx}
                  style={{
                    backgroundColor: 'var(--bg-surface-2)',
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '8px 10px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                  }}
                >
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {kol.handle}
                    </div>
                    <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>
                      {kol.degree} connections
                    </div>
                  </div>
                  <span style={{ fontSize: '10px', color: 'var(--accent)', fontFamily: 'var(--font-mono)' }}>
                    #{idx + 1}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
