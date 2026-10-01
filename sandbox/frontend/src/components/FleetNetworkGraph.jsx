import React, { useState, useEffect } from 'react';
import { api } from '../api';
import CytoscapeGraph from './CytoscapeGraph';
import {
  FiShare2,
  FiFilter,
  FiDownload,
  FiRefreshCw,
  FiLayers,
  FiActivity,
  FiUsers,
  FiInfo,
  FiMaximize2,
  FiGlobe,
  FiAward
} from 'react-icons/fi';

export default function FleetNetworkGraph() {
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [stats, setStats] = useState({
    total_nodes: 0,
    total_edges: 0,
    monitored_targets: 0,
    cross_target_bridges: 0
  });
  const [kolRankings, setKolRankings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedNode, setSelectedNode] = useState(null);

  // Source selection: 'unified' (FalkorDB Global Graph) vs 'fleet' (Osam ScrapeFleet)
  const [sourceMode, setSourceMode] = useState('unified');

  // Filters
  const [includeIocs, setIncludeIocs] = useState(true);
  const [selectedPlatform, setSelectedPlatform] = useState('ALL');

  const loadGraph = async () => {
    setLoading(true);
    try {
      if (sourceMode === 'unified') {
        // Fetch full FalkorDB property graph with PageRank & Louvain topology
        const topoRes = await api.getNetworkTopology('global').catch(() => null);

        if (topoRes && topoRes.nodes && topoRes.nodes.length > 0) {
          setGraphData({
            nodes: topoRes.nodes || [],
            edges: topoRes.edges || []
          });

          setStats({
            total_nodes: topoRes.total_nodes || topoRes.nodes.length,
            total_edges: topoRes.total_edges || topoRes.edges.length,
            monitored_targets: topoRes.monitored_targets ?? topoRes.target_count ?? 0,
            cross_target_bridges: topoRes.cross_target_bridges ?? topoRes.bridge_count ?? 0,
          });

          setKolRankings(topoRes.kol_rankings || []);
        } else {
          // Fallback to fleet graph if unified returns empty
          await loadFleetGraphFallback();
        }
      } else {
        await loadFleetGraphFallback();
      }
    } catch (err) {
      console.error('Failed to load network intelligence graph:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadFleetGraphFallback = async () => {
    try {
      const [gRes, sRes] = await Promise.all([
        api.fleetGetGraph({
          include_iocs: includeIocs,
          platform: selectedPlatform !== 'ALL' ? selectedPlatform : undefined
        }).catch(() => ({ nodes: [], edges: [] })),
        api.fleetGetGraphStats().catch(() => ({}))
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

      const cyNodes = rawNodes.map(n => ({
        id: String(n.id),
        label: n.label || n.id,
        category: n.group || 'entity',
        degree: n.value || n.degree || 1,
        isKOL: (n.value || n.degree || 1) >= 4 || n.group === 'target',
        kol_score: n.value || 1,
        tier: (n.value || 1) >= 5 ? 'MACRO_INFLUENCER' : 'COMMUNITY_NODE',
        metadata: {
          title: n.title || '',
          group: n.group,
          platform: n.platform,
        }
      }));

      const cyEdges = rawEdges.map((e, idx) => ({
        id: e.id || `e_${idx}`,
        source: String(e.from || e.source),
        target: String(e.to || e.target),
        relation: e.label || e.relation || 'LINKED_TO',
      }));

      setGraphData({ nodes: cyNodes, edges: cyEdges });

      // Generate local KOL list from highest degree nodes
      const kols = [...cyNodes]
        .sort((a, b) => (b.degree || 0) - (a.degree || 0))
        .slice(0, 20)
        .map((n, i) => ({
          handle: n.id.replace(/^(user:|target:[a-z]+:)/, '@'),
          tier: n.tier,
          pagerank: n.degree * 0.05,
          betweenness: 0,
          degree: n.degree,
          kol_score: n.degree * 1.5,
          community_id: 1,
          is_verified: false
        }));
      setKolRankings(kols);
    } catch (err) {
      console.error('Failed to load fleet fallback:', err);
    }
  };

  useEffect(() => {
    loadGraph();
  }, [sourceMode, includeIocs, selectedPlatform]);

  const handleExport = (format) => {
    const url = `/api/fleet/export/graph/${format}`;
    window.open(url, '_blank');
  };

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Top Banner */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20, flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiShare2 color="#38bdf8" /> Network Intelligence &amp; Topology Graph
          </h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Cross-target follower overlaps, Louvain community clusters, PageRank influence vectors &amp; bridge nodes.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          {/* Source Mode Toggle */}
          <div style={{
            display: 'flex',
            background: 'rgba(15, 20, 34, 0.85)',
            border: '1px solid rgba(255, 255, 255, 0.1)',
            borderRadius: 8,
            padding: 2
          }}>
            <button
              onClick={() => setSourceMode('unified')}
              style={{
                padding: '6px 12px',
                borderRadius: 6,
                border: 'none',
                background: sourceMode === 'unified' ? 'rgba(56, 189, 248, 0.2)' : 'transparent',
                color: sourceMode === 'unified' ? '#38bdf8' : '#94a3b8',
                fontWeight: sourceMode === 'unified' ? 700 : 500,
                fontSize: 12,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: 5
              }}
            >
              <FiGlobe size={13} /> Unified Intelligence (FalkorDB)
            </button>
            <button
              onClick={() => setSourceMode('fleet')}
              style={{
                padding: '6px 12px',
                borderRadius: 6,
                border: 'none',
                background: sourceMode === 'fleet' ? 'rgba(56, 189, 248, 0.2)' : 'transparent',
                color: sourceMode === 'fleet' ? '#38bdf8' : '#94a3b8',
                fontWeight: sourceMode === 'fleet' ? 700 : 500,
                fontSize: 12,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: 5
              }}
            >
              <FiUsers size={13} /> ScrapeFleet Targets
            </button>
          </div>

          <button
            onClick={() => handleExport('maltego')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '8px 14px',
              borderRadius: 8,
              background: 'rgba(255,255,255,0.04)',
              border: '1px solid rgba(255,255,255,0.1)',
              color: '#cbd5e1',
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            <FiDownload size={13} /> Export Maltego CSV
          </button>
          <button
            onClick={() => handleExport('gexf')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '8px 14px',
              borderRadius: 8,
              background: 'rgba(56, 189, 248, 0.15)',
              border: '1px solid rgba(56, 189, 248, 0.3)',
              color: '#38bdf8',
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            <FiDownload size={13} /> Export Gephi GEXF
          </button>
        </div>
      </div>

      {/* KPI Stats Strip */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(4, 1fr)',
        gap: 16,
        marginBottom: 20
      }}>
        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Total Graph Nodes</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#38bdf8', marginTop: 2 }}>{stats.total_nodes || graphData.nodes.length}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Relationships / Edges</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#10b981', marginTop: 2 }}>{stats.total_edges || graphData.edges.length}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Monitored Targets / KOLs</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#f59e0b', marginTop: 2 }}>{stats.monitored_targets || 0}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Cross-Target Bridges</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#ec4899', marginTop: 2 }}>{stats.cross_target_bridges || 0}</div>
        </div>
      </div>

      {/* Toolbar & Filters */}
      <div style={{
        background: 'rgba(15, 20, 34, 0.78)',
        border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: 10,
        padding: '10px 16px',
        marginBottom: 16,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 12
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 12, color: '#94a3b8', fontWeight: 600 }}>Platform Filter:</span>
            <select
              value={selectedPlatform}
              onChange={e => setSelectedPlatform(e.target.value)}
              style={{
                background: 'rgba(10, 14, 26, 0.8)',
                border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: 6,
                padding: '4px 10px',
                color: '#fff',
                fontSize: 12
              }}
            >
              <option value="ALL">All Platforms (Unified)</option>
              <option value="instagram">Instagram</option>
              <option value="x">X / Twitter</option>
              <option value="reddit">Reddit</option>
              <option value="telegram">Telegram</option>
            </select>
          </div>

          <label style={{ fontSize: 12, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={includeIocs}
              onChange={e => setIncludeIocs(e.target.checked)}
            />
            <span>Include Extracted Entities &amp; Semantic Topics</span>
          </label>
        </div>

        <button
          onClick={loadGraph}
          disabled={loading}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            background: 'none',
            border: 'none',
            color: '#38bdf8',
            fontSize: 12,
            fontWeight: 600,
            cursor: 'pointer'
          }}
        >
          <FiRefreshCw size={12} className={loading ? 'spin' : ''} />
          <span>Reload Topology</span>
        </button>
      </div>

      {/* Interactive Cytoscape Canvas */}
      <div style={{
        position: 'relative',
        height: 620,
        background: 'rgba(10, 14, 26, 0.95)',
        border: '1px solid rgba(255, 255, 255, 0.1)',
        borderRadius: 14,
        overflow: 'hidden',
        marginBottom: 24
      }}>
        {loading ? (
          <div style={{
            position: 'absolute',
            inset: 0,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#94a3b8',
            gap: 10
          }}>
            <FiRefreshCw className="spin" size={28} />
            <div>Computing relationship topology &amp; Louvain clusters...</div>
          </div>
        ) : (
          <CytoscapeGraph
            graphData={graphData}
            onNodeClick={(node) => setSelectedNode(node)}
          />
        )}

        {/* Selected Node Details Drawer */}
        {selectedNode && (
          <div style={{
            position: 'absolute',
            bottom: 16,
            right: 16,
            width: 320,
            background: 'rgba(15, 20, 34, 0.95)',
            border: '1px solid rgba(56, 189, 248, 0.4)',
            borderRadius: 10,
            padding: 14,
            boxShadow: '0 8px 32px rgba(0,0,0,0.6)',
            backdropFilter: 'blur(10px)',
            zIndex: 10
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <div>
                <span style={{
                  fontSize: 10,
                  textTransform: 'uppercase',
                  fontWeight: 700,
                  color: '#38bdf8',
                  background: 'rgba(56, 189, 248, 0.15)',
                  padding: '2px 6px',
                  borderRadius: 4
                }}>
                  {selectedNode.data?.category || selectedNode.category || 'Node'}
                </span>
                <h4 style={{ margin: '6px 0 2px', fontSize: 15, fontWeight: 700 }}>
                  {selectedNode.data?.label || selectedNode.label || selectedNode.id}
                </h4>
              </div>
              <button
                onClick={() => setSelectedNode(null)}
                style={{ background: 'none', border: 'none', color: '#64748b', cursor: 'pointer', fontSize: 16 }}
              >
                ✕
              </button>
            </div>

            <div style={{ fontSize: 12, color: '#94a3b8', marginTop: 10, display: 'flex', flexDirection: 'column', gap: 4 }}>
              <div>Degree Centrality: <strong style={{ color: '#fff' }}>{selectedNode.data?.degree || selectedNode.degree || 1}</strong></div>
              <div>Node ID: <code style={{ color: '#cbd5e1' }}>{selectedNode.data?.id || selectedNode.id}</code></div>
              {selectedNode.data?.metadata?.tier && (
                <div>Influence Tier: <strong style={{ color: '#f59e0b' }}>{selectedNode.data.metadata.tier}</strong></div>
              )}
              {selectedNode.data?.metadata?.pagerank !== undefined && (
                <div>PageRank: <code style={{ color: '#38bdf8' }}>{Number(selectedNode.data.metadata.pagerank).toFixed(6)}</code></div>
              )}
              {selectedNode.data?.metadata?.title && (
                <div style={{ marginTop: 4, color: '#cbd5e1', lineHeight: 1.4 }}>
                  {selectedNode.data.metadata.title}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Key Opinion Leaders (KOL) & Centrality Table */}
      {kolRankings.length > 0 && (
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 12,
          padding: '18px 20px',
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <div>
              <h2 style={{ fontSize: 16, fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
                <FiAward color="#f59e0b" /> Key Opinion Leaders (KOL) &amp; Influence Catalysts
              </h2>
              <p style={{ margin: '3px 0 0', fontSize: 12, color: '#94a3b8' }}>
                Mathematical ranking derived from PageRank, Betweenness Centrality, In-Degree, and audience amplification.
              </p>
            </div>
            <div style={{ fontSize: 12, color: '#38bdf8', fontWeight: 600 }}>
              Showing Top {Math.min(kolRankings.length, 30)} Nodes
            </div>
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid rgba(255,255,255,0.1)', color: '#94a3b8', textAlign: 'left' }}>
                  <th style={{ padding: '8px 10px' }}>Rank</th>
                  <th style={{ padding: '8px 10px' }}>Handle / Node</th>
                  <th style={{ padding: '8px 10px' }}>Classification Tier</th>
                  <th style={{ padding: '8px 10px' }}>Degree</th>
                  <th style={{ padding: '8px 10px' }}>PageRank</th>
                  <th style={{ padding: '8px 10px' }}>Betweenness</th>
                  <th style={{ padding: '8px 10px' }}>KOL Score</th>
                </tr>
              </thead>
              <tbody>
                {kolRankings.slice(0, 30).map((kol, idx) => {
                  const tierColor =
                    kol.tier === 'MACRO_INFLUENCER' ? '#f59e0b' :
                    kol.tier === 'MICRO_INFLUENCER' ? '#38bdf8' :
                    kol.tier === 'INFORMATION_BRIDGE' ? '#ec4899' :
                    kol.tier === 'AMPLIFIER' ? '#10b981' : '#94a3b8';

                  return (
                    <tr
                      key={idx}
                      style={{
                        borderBottom: '1px solid rgba(255,255,255,0.04)',
                        cursor: 'pointer',
                        transition: 'background 0.2s'
                      }}
                      onMouseEnter={e => e.currentTarget.style.backgroundColor = 'rgba(255,255,255,0.03)'}
                      onMouseLeave={e => e.currentTarget.style.backgroundColor = 'transparent'}
                      onClick={() => {
                        setSelectedNode({
                          id: kol.handle,
                          label: kol.handle,
                          category: kol.tier,
                          degree: kol.degree,
                          metadata: { ...kol }
                        });
                      }}
                    >
                      <td style={{ padding: '9px 10px', color: '#64748b', fontWeight: 700 }}>
                        #{idx + 1}
                      </td>
                      <td style={{ padding: '9px 10px', fontWeight: 600, color: '#f8fafc' }}>
                        {kol.handle}
                      </td>
                      <td style={{ padding: '9px 10px' }}>
                        <span style={{
                          fontSize: 10,
                          fontWeight: 700,
                          padding: '3px 8px',
                          borderRadius: 4,
                          color: tierColor,
                          background: `${tierColor}18`,
                          border: `1px solid ${tierColor}40`,
                          textTransform: 'uppercase'
                        }}>
                          {kol.tier}
                        </span>
                      </td>
                      <td style={{ padding: '9px 10px', fontFamily: 'var(--font-mono)', color: '#cbd5e1' }}>
                        {kol.degree || kol.in_degree + kol.out_degree || 0}
                      </td>
                      <td style={{ padding: '9px 10px', fontFamily: 'var(--font-mono)', color: '#38bdf8' }}>
                        {kol.pagerank ? Number(kol.pagerank).toFixed(6) : '0.000000'}
                      </td>
                      <td style={{ padding: '9px 10px', fontFamily: 'var(--font-mono)', color: '#ec4899' }}>
                        {kol.betweenness ? Number(kol.betweenness).toFixed(6) : '0.000000'}
                      </td>
                      <td style={{ padding: '9px 10px', fontFamily: 'var(--font-mono)', color: '#10b981', fontWeight: 700 }}>
                        {kol.kol_score ? Number(kol.kol_score).toFixed(2) : '0.00'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
