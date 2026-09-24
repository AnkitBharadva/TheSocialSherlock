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
  FiMaximize2
} from 'react-icons/fi';

export default function FleetNetworkGraph() {
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [stats, setStats] = useState({ total_nodes: 0, total_edges: 0, monitored_targets: 0, cross_target_bridges: 0 });
  const [loading, setLoading] = useState(true);
  const [selectedNode, setSelectedNode] = useState(null);

  // Filters
  const [includeIocs, setIncludeIocs] = useState(true);
  const [selectedPlatform, setSelectedPlatform] = useState('ALL');

  const loadGraph = async () => {
    setLoading(true);
    try {
      const [gRes, sRes] = await Promise.all([
        api.fleetGetGraph({ include_iocs: includeIocs, platform: selectedPlatform !== 'ALL' ? selectedPlatform : undefined }),
        api.fleetGetGraphStats()
      ]);

      if (sRes) setStats(sRes);

      // Transform Osam Vis.js format to CytoscapeGraph format
      const rawNodes = gRes.nodes || [];
      const rawEdges = gRes.edges || [];

      const cyNodes = rawNodes.map(n => ({
        id: String(n.id),
        label: n.label || n.id,
        category: n.group || 'entity',
        degree: n.value || 1,
        isKOL: (n.value || 1) >= 5 || n.group === 'target',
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
    } catch (err) {
      console.error('Failed to load fleet graph:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph();
  }, [includeIocs, selectedPlatform]);

  const handleExport = (format) => {
    const url = `/api/fleet/export/graph/${format}`;
    window.open(url, '_blank');
  };

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Top Banner */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiShare2 color="#38bdf8" /> Osam Network Intelligence Topology
          </h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Cross-target follower overlaps, shared IOC entities, and Louvain community cluster graph.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10 }}>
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
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Total Nodes</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#38bdf8', marginTop: 2 }}>{stats.total_nodes || graphData.nodes.length}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Relationships / Edges</div>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#10b981', marginTop: 2 }}>{stats.total_edges || graphData.edges.length}</div>
        </div>

        <div style={{ background: 'rgba(15, 20, 34, 0.78)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: 14 }}>
          <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Monitored Targets</div>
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
        justifyContent: 'space-between'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 12, color: '#94a3b8', fontWeight: 600 }}>Platform:</span>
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
              <option value="ALL">All Platforms</option>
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
            <span>Include Extracted IOCs (crypto, emails, links)</span>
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
          <span>Reload Graph</span>
        </button>
      </div>

      {/* Interactive Cytoscape Canvas */}
      <div style={{
        position: 'relative',
        height: 650,
        background: 'rgba(10, 14, 26, 0.95)',
        border: '1px solid rgba(255, 255, 255, 0.1)',
        borderRadius: 14,
        overflow: 'hidden'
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
            <div>Computing relationship topology & Louvain clusters...</div>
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
                  {selectedNode.data?.category || 'Node'}
                </span>
                <h4 style={{ margin: '6px 0 2px', fontSize: 15, fontWeight: 700 }}>
                  {selectedNode.data?.label || selectedNode.data?.id}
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
              <div>Degree Centrality: <strong style={{ color: '#fff' }}>{selectedNode.data?.degree || 1}</strong></div>
              <div>Node ID: <code style={{ color: '#cbd5e1' }}>{selectedNode.data?.id}</code></div>
              {selectedNode.data?.metadata?.title && (
                <div style={{ marginTop: 4, color: '#cbd5e1', lineHeight: 1.4 }}>
                  {selectedNode.data.metadata.title}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
