import React, { useEffect, useRef, useState, useCallback } from 'react';
import cytoscape from 'cytoscape';
import { 
  Sparkles, 
  Maximize2, 
  Zap, 
  ZoomIn, 
  ZoomOut, 
  RotateCcw,
  Play,
  Pause,
  SkipForward,
  Award,
} from 'lucide-react';

const COMMUNITY_PALETTE = [
  '#38bdf8', '#a855f7', '#10b981', '#f59e0b', 
  '#ec4899', '#06b6d4', '#f97316', '#6366f1'
];

export default function CytoscapeGraph({ graphData, onNodeClick }) {
  const containerRef = useRef(null);
  const cyRef = useRef(null);
  const animFrameRef = useRef(null);
  const simNodesRef = useRef(new Map());
  const simEdgesRef = useRef([]);
  const [floatingEnabled, setFloatingEnabled] = useState(true);
  const floatingRef = useRef(true);

  // Keep ref in sync for the animation loop
  useEffect(() => {
    floatingRef.current = floatingEnabled;
  }, [floatingEnabled]);

  // Cascade Timeline Playback State
  const [cascadePlaying, setCascadePlaying] = useState(false);
  const [cascadeStep, setCascadeStep] = useState(0);

  // Cascade playback progression effect
  useEffect(() => {
    let interval = null;
    if (cascadePlaying && cyRef.current) {
      interval = setInterval(() => {
        setCascadeStep((prev) => {
          const cy = cyRef.current;
          if (!cy) return prev;
          const allNodes = cy.nodes();
          const next = prev + 1;
          if (next >= allNodes.length) {
            setCascadePlaying(false);
            allNodes.style({ opacity: 1 });
            cy.edges().style({ opacity: 1 });
            return allNodes.length;
          }
          allNodes.forEach((node, idx) => {
            if (idx <= next) {
              node.style({ opacity: 1 });
            } else {
              node.style({ opacity: 0.1 });
            }
          });
          cy.edges().forEach((edge) => {
            const src = edge.source();
            const tgt = edge.target();
            if (src.style('opacity') > 0.5 && tgt.style('opacity') > 0.5) {
              edge.style({ opacity: 1 });
            } else {
              edge.style({ opacity: 0.05 });
            }
          });
          return next;
        });
      }, 700);
    }
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [cascadePlaying]);

  const handleToggleCascade = () => {
    if (!cyRef.current) return;
    if (!cascadePlaying) {
      if (cascadeStep >= (cyRef.current.nodes().length - 1)) {
        setCascadeStep(0);
      }
      setCascadePlaying(true);
    } else {
      setCascadePlaying(false);
    }
  };

  const handleResetCascade = () => {
    setCascadePlaying(false);
    setCascadeStep(0);
    if (cyRef.current) {
      cyRef.current.nodes().style({ opacity: 1 });
      cyRef.current.edges().style({ opacity: 1 });
    }
  };

  // Recenter / Fit graph
  const handleFit = useCallback(() => {
    if (cyRef.current) {
      cyRef.current.animate({
        fit: { padding: 40 },
        duration: 400,
        easing: 'ease-out-cubic',
      });
    }
  }, []);

  // Zoom In
  const handleZoomIn = useCallback(() => {
    if (cyRef.current) {
      const currentZoom = cyRef.current.zoom();
      cyRef.current.animate({
        zoom: currentZoom * 1.25,
        duration: 250,
      });
    }
  }, []);

  // Zoom Out
  const handleZoomOut = useCallback(() => {
    if (cyRef.current) {
      const currentZoom = cyRef.current.zoom();
      cyRef.current.animate({
        zoom: currentZoom / 1.25,
        duration: 250,
      });
    }
  }, []);

  // Elastic Impulse / Scatter burst
  const handleImpulse = useCallback(() => {
    const simNodes = simNodesRef.current;
    simNodes.forEach((n) => {
      const angle = Math.random() * Math.PI * 2;
      const force = 14 + Math.random() * 16;
      n.vx += Math.cos(angle) * force;
      n.vy += Math.sin(angle) * force;
    });
  }, []);

  // Reset positions to balanced layout
  const handleReset = useCallback(() => {
    if (!cyRef.current) return;
    const layout = cyRef.current.layout({
      name: 'cose',
      animate: true,
      animationDuration: 600,
      padding: 40,
      nodeRepulsion: () => 7000,
      idealEdgeLength: () => 90,
      stop: () => {
        // Update anchors to new layout positions
        cyRef.current.nodes().forEach((node) => {
          const pos = node.position();
          const sn = simNodesRef.current.get(node.id());
          if (sn) {
            sn.x = pos.x;
            sn.y = pos.y;
            sn.anchorX = pos.x;
            sn.anchorY = pos.y;
            sn.vx = 0;
            sn.vy = 0;
          }
        });
      },
    });
    layout.run();
  }, []);

  useEffect(() => {
    if (!containerRef.current || !graphData || !graphData.nodes || graphData.nodes.length === 0) {
      return;
    }

    // Stop any existing animation frame
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }

    // Convert nodes to cytoscape format with KOL & Community coloring
    const cyNodes = graphData.nodes.map((n) => {
      const isKol = n.is_kol || (n.kol_score && n.kol_score > 3.0) || (n.degree && n.degree >= 5) || n.tier === 'MACRO_INFLUENCER';
      const cColor = n.community_id !== undefined ? COMMUNITY_PALETTE[Math.abs(n.community_id) % COMMUNITY_PALETTE.length] : (n.color || '#38bdf8');
      return {
        data: {
          id: n.id,
          label: isKol ? `👑 ${n.label || n.id}` : (n.label || n.id),
          category: n.category || 'entity',
          color: cColor,
          size: Math.max(18, Math.min(52, (n.degree || 1) * 7 + (isKol ? 22 : 14))),
          metadata: n.metadata || {},
          isKOL: isKol,
          kol_score: n.kol_score || 0,
        },
      };
    });

    // Convert edges to cytoscape format
    const cyEdges = (graphData.edges || []).map((e) => ({
      data: {
        id: e.id || `${e.source}_${e.target}_${e.relation || ''}`,
        source: String(e.source),
        target: String(e.target),
        label: e.relation || '',
      },
    }));

    // Defensively filter edges to ensure both endpoints exist in node set
    const nodeIds = new Set(cyNodes.map((n) => n.data.id));
    const validEdges = cyEdges.filter(
      (e) => nodeIds.has(e.data.source) && nodeIds.has(e.data.target)
    );

    // Cleanup previous Cytoscape instance
    if (cyRef.current) {
      cyRef.current.destroy();
      cyRef.current = null;
    }

    try {
      const cy = cytoscape({
        container: containerRef.current,
        elements: [...cyNodes, ...validEdges],
        style: [
          {
            selector: 'node',
            style: {
              'background-color': 'data(color)',
              'label': 'data(label)',
              'color': '#f8fafc',
              'font-size': '11px',
              'font-family': 'Inter, system-ui, sans-serif',
              'font-weight': 600,
              'text-valign': 'bottom',
              'text-margin-y': 7,
              'width': 'data(size)',
              'height': 'data(size)',
              'border-width': 2,
              'border-color': 'rgba(255, 255, 255, 0.4)',
              'text-outline-color': '#0a0e1a',
              'text-outline-width': 2.5,
              'text-background-opacity': 0.85,
              'text-background-color': '#0b0f19',
              'text-background-padding': '3px 6px',
              'text-background-shape': 'roundrectangle',
              'transition-property': 'opacity, border-color, border-width, box-shadow',
              'transition-duration': '0.2s',
            },
          },
          {
            selector: 'node[?isKOL]',
            style: {
              'border-color': '#f59e0b',
              'border-width': 3.5,
              'box-shadow': '0 0 24px rgba(245, 158, 11, 0.8)',
            },
          },
          {
            selector: 'node:selected',
            style: {
              'border-color': '#1f6cc6',
              'border-width': 4,
              'box-shadow': '0 0 20px rgba(31, 108, 198, 0.7)',
            },
          },
          {
            selector: 'node.hovered',
            style: {
              'border-color': '#1f6cc6',
              'border-width': 4,
              'box-shadow': '0 0 18px rgba(31, 108, 198, 0.6)',
              'z-index': 999,
            },
          },
          {
            selector: 'node.highlighted',
            style: {
              'border-color': '#b0d1c6',
              'border-width': 3,
              'box-shadow': '0 0 12px rgba(176, 209, 198, 0.4)',
              'opacity': 1,
            },
          },
          {
            selector: 'node.dimmed',
            style: {
              'opacity': 0.18,
            },
          },
          {
            selector: 'edge',
            style: {
              'width': 1.6,
              'line-color': 'rgba(100, 116, 139, 0.45)',
              'target-arrow-color': '#1f6cc6',
              'target-arrow-shape': 'triangle',
              'curve-style': 'bezier',
              'label': 'data(label)',
              'font-size': '9.5px',
              'font-family': 'Inter, system-ui, sans-serif',
              'color': '#b0d1c6',
              'text-rotation': 'autorotate',
              'text-background-color': '#090d16',
              'text-background-opacity': 0.85,
              'text-background-padding': '2px 4px',
              'arrow-scale': 0.9,
              'transition-property': 'line-color, width, opacity',
              'transition-duration': '0.2s',
            },
          },
          {
            selector: 'edge.highlighted',
            style: {
              'line-color': '#1f6cc6',
              'target-arrow-color': '#1f6cc6',
              'width': 2.6,
              'opacity': 1,
              'z-index': 998,
            },
          },
          {
            selector: 'edge.dimmed',
            style: {
              'opacity': 0.1,
            },
          },
        ],
        layout: { name: 'preset' },
      });

      cyRef.current = cy;

      // Edge link references for spring physics
      const simEdges = validEdges.map((e) => ({
        source: e.data.source,
        target: e.data.target,
        length: 85,
      }));
      simEdgesRef.current = simEdges;

      // ─── Drag & Inertia Listeners ───
      cy.on('grab', 'node', (evt) => {
        const node = evt.target;
        const sn = simNodes.get(node.id());
        if (sn) {
          sn.isDragging = true;
          sn.vx = 0;
          sn.vy = 0;
          const pos = node.position();
          sn.history = [{ x: pos.x, y: pos.y, t: performance.now() }];
        }
      });

      cy.on('drag', 'node', (evt) => {
        const node = evt.target;
        const sn = simNodes.get(node.id());
        if (sn) {
          const pos = node.position();
          sn.x = pos.x;
          sn.y = pos.y;
          const now = performance.now();
          sn.history.push({ x: pos.x, y: pos.y, t: now });
          if (sn.history.length > 5) sn.history.shift();
        }
      });

      cy.on('free', 'node', (evt) => {
        const node = evt.target;
        const sn = simNodes.get(node.id());
        if (sn) {
          sn.isDragging = false;
          // Calculate throw momentum / inertia from recent samples
          if (sn.history.length >= 2) {
            const first = sn.history[0];
            const last = sn.history[sn.history.length - 1];
            const dt = Math.max(16, last.t - first.t);
            const vx = ((last.x - first.x) / dt) * 16.6;
            const vy = ((last.y - first.y) / dt) * 16.6;
            const speed = Math.hypot(vx, vy);
            const maxSpeed = 32;
            const scale = speed > maxSpeed ? maxSpeed / speed : 1;
            sn.vx = vx * scale;
            sn.vy = vy * scale;
          }
          // The anchor follows where the user threw or left the node
          sn.anchorX = sn.x;
          sn.anchorY = sn.y;
        }
      });

      // ─── Hover Interactivity & Subgraph Isolation ───
      cy.on('mouseover', 'node', (evt) => {
        const node = evt.target;
        node.addClass('hovered');
        const neighborhood = node.neighborhood();
        neighborhood.addClass('highlighted');
        cy.elements().difference(node.closedNeighborhood()).addClass('dimmed');
      });

      cy.on('mouseout', 'node', (evt) => {
        cy.elements().removeClass('hovered highlighted dimmed');
      });

      // ─── Click / Selection Listener ───
      cy.on('tap', 'node', (evt) => {
        const node = evt.target;
        if (onNodeClick) {
          onNodeClick({
            id: node.data('id'),
            label: node.data('label'),
            category: node.data('category'),
            metadata: node.data('metadata'),
          });
        }
      });

      // ─── Continuous Physics & Floating Engine Loop ───
      let lastTime = performance.now();

      const physicsTick = (currentTime) => {
        if (!cyRef.current) return;
        lastTime = currentTime;

        const isFloating = floatingRef.current;
        const nodesMap = simNodesRef.current;
        const edgesList = simEdgesRef.current;

        // 1. Hooke's Spring forces along connected edges (Elastic Cluster Response)
        for (let i = 0; i < edgesList.length; i++) {
          const e = edgesList[i];
          const n1 = nodesMap.get(e.source);
          const n2 = nodesMap.get(e.target);
          if (!n1 || !n2) continue;

          const dx = n2.x - n1.x;
          const dy = n2.y - n1.y;
          const dist = Math.hypot(dx, dy) || 1;
          const displacement = dist - e.length;
          const springK = 0.016; // spring tension
          const fx = (dx / dist) * displacement * springK;
          const fy = (dy / dist) * displacement * springK;

          if (!n1.isDragging) {
            n1.vx += fx / n1.mass;
            n1.vy += fy / n1.mass;
          }
          if (!n2.isDragging) {
            n2.vx -= fx / n2.mass;
            n2.vy -= fy / n2.mass;
          }
        }

        // 2. Node Dynamics: Anchor recovery, Lissajous floating drift & inertia decay
        const updates = [];

        nodesMap.forEach((n) => {
          if (n.isDragging) return;

          // Anchor spring force (restores equilibrium)
          const dAnchorX = n.anchorX - n.x;
          const dAnchorY = n.anchorY - n.y;
          n.vx += dAnchorX * 0.014;
          n.vy += dAnchorY * 0.014;

          // Organic ambient floating (Lissajous micro-oscillation)
          if (isFloating) {
            const floatTargetX = n.anchorX + Math.sin(currentTime * n.freqX + n.phaseX) * n.ampX;
            const floatTargetY = n.anchorY + Math.cos(currentTime * n.freqY + n.phaseY) * n.ampY;
            n.vx += (floatTargetX - n.x) * 0.024;
            n.vy += (floatTargetY - n.y) * 0.024;
          }

          // Friction damping
          n.vx *= 0.91;
          n.vy *= 0.91;

          // Integrate position
          n.x += n.vx;
          n.y += n.vy;

          updates.push({ node: n.cyNode, x: n.x, y: n.y });
        });

        // 3. Batch render update in Cytoscape
        if (updates.length > 0) {
          cyRef.current.batch(() => {
            for (let i = 0; i < updates.length; i++) {
              updates[i].node.position({ x: updates[i].x, y: updates[i].y });
            }
          });
        }

        animFrameRef.current = requestAnimationFrame(physicsTick);
      };

      // Run COSE layout, fit viewport, and only start physics loop after layout settles
      const coseLayout = cy.layout({
        name: 'cose',
        animate: false,
        padding: 50,
        nodeRepulsion: () => 8000,
        idealEdgeLength: () => 90,
        stop: () => {
          if (!cyRef.current) return;
          cy.fit(undefined, 50);

          // Initialize Simulation State Map from true layout positions
          const simNodes = new Map();
          cy.nodes().forEach((node, idx) => {
            const pos = node.position();
            const size = node.data('size') || 24;
            simNodes.set(node.id(), {
              id: node.id(),
              cyNode: node,
              x: pos.x,
              y: pos.y,
              vx: 0,
              vy: 0,
              anchorX: pos.x,
              anchorY: pos.y,
              isDragging: false,
              history: [],
              mass: size / 16,
              phaseX: idx * 1.618,
              phaseY: idx * 2.3 + 1.2,
              freqX: 0.0009 + (idx % 5) * 0.0002,
              freqY: 0.0007 + (idx % 4) * 0.00025,
              ampX: 5 + (idx % 3) * 2.5,
              ampY: 5 + (idx % 4) * 2.2,
            });
          });
          simNodesRef.current = simNodes;

          // Start the continuous physics & floating engine loop
          animFrameRef.current = requestAnimationFrame(physicsTick);
        },
      });
      coseLayout.run();

      // ResizeObserver for dynamic container adjustments
      const ro = new ResizeObserver(() => {
        if (cyRef.current) {
          cyRef.current.resize();
        }
      });
      if (containerRef.current) {
        ro.observe(containerRef.current);
      }

      return () => {
        ro.disconnect();
        if (animFrameRef.current) {
          cancelAnimationFrame(animFrameRef.current);
          animFrameRef.current = null;
        }
        if (cyRef.current) {
          cyRef.current.destroy();
          cyRef.current = null;
        }
      };
    } catch (err) {
      console.error('Cytoscape render error:', err);
    }
  }, [graphData, onNodeClick]);

  const isEmpty = !graphData || !graphData.nodes || graphData.nodes.length === 0;

  return (
    <div style={{ position: 'relative', width: '100%', height: '560px' }}>
      {/* Cytoscape Canvas Container with High-Tech Subtle Cosmos Grid */}
      <div
        ref={containerRef}
        style={{
          width: '100%',
          height: '100%',
          backgroundColor: '#070a12',
          backgroundImage: `
            radial-gradient(ellipse at 50% 40%, rgba(15, 25, 48, 0.7) 0%, rgba(7, 10, 18, 0.98) 100%),
            radial-gradient(circle at 15% 20%, rgba(0, 240, 255, 0.03) 0%, transparent 40%),
            radial-gradient(circle at 85% 80%, rgba(168, 85, 247, 0.03) 0%, transparent 40%)
          `,
          borderRadius: '12px',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          position: 'relative',
          overflow: 'hidden',
        }}
      />

      {/* Empty State Overlay */}
      {isEmpty && (
        <div style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#94a3b8',
          gap: 12,
          padding: 24,
          textAlign: 'center',
          pointerEvents: 'none',
          zIndex: 5
        }}>
          <Sparkles size={32} color="#38bdf8" style={{ opacity: 0.6 }} />
          <div style={{ fontSize: 15, fontWeight: 700, color: '#f8fafc' }}>
            No Graph Topology Data Available
          </div>
          <div style={{ fontSize: 12, maxWidth: 420, color: '#64748b', lineHeight: 1.5 }}>
            No interactive entities or relationship vectors were discovered for the active target or platform filter. Select "All Platforms" or ingest additional targets via ScrapeFleet.
          </div>
        </div>
      )}

      {/* Floating HUD Controls Overlay */}
      <div
        style={{
          position: 'absolute',
          top: '14px',
          left: '14px',
          right: '14px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          pointerEvents: 'none',
        }}
      >
        {/* Status Indicator */}
        <div
          style={{
            pointerEvents: 'auto',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            padding: '6px 12px',
            borderRadius: '20px',
            backgroundColor: 'rgba(10, 15, 26, 0.85)',
            backdropFilter: 'blur(10px)',
            border: '1px solid #444444',
            fontSize: '11px',
            color: '#b0d1c6',
            fontFamily: 'var(--font-sans)',
            boxShadow: '0 4px 14px rgba(0,0,0,0.4)',
          }}
        >
          <span
            style={{
              width: '7px',
              height: '7px',
              borderRadius: '50%',
              backgroundColor: floatingEnabled ? '#44f343' : '#64748b',
              boxShadow: floatingEnabled ? '0 0 8px #44f343' : 'none',
              transition: 'all 0.3s ease',
            }}
          />
          <span style={{ fontWeight: 600, color: floatingEnabled ? '#f8fafc' : '#728780' }}>
            {floatingEnabled ? 'Dynamic Floating & Inertia Active' : 'Static Mode (Locked)'}
          </span>
        </div>

        {/* Action Controls */}
        <div
          style={{
            pointerEvents: 'auto',
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
            padding: '4px',
            borderRadius: '8px',
            backgroundColor: 'rgba(10, 15, 26, 0.85)',
            backdropFilter: 'blur(10px)',
            border: '1px solid #444444',
            boxShadow: '0 4px 14px rgba(0,0,0,0.4)',
          }}
        >
          <button
            onClick={() => setFloatingEnabled(!floatingEnabled)}
            title={floatingEnabled ? 'Pause floating drift' : 'Resume floating drift'}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 10px',
              borderRadius: '6px',
              border: floatingEnabled ? '1px solid rgba(31, 108, 198, 0.45)' : '1px solid transparent',
              backgroundColor: floatingEnabled ? 'rgba(31, 108, 198, 0.15)' : 'transparent',
              color: floatingEnabled ? '#1f6cc6' : '#b0d1c6',
              fontSize: '11.5px',
              fontWeight: 600,
              cursor: 'pointer',
              transition: 'all 0.2s ease',
            }}
          >
            <Sparkles size={13} />
            <span>{floatingEnabled ? 'Floating' : 'Paused'}</span>
          </button>

          <button
            onClick={handleImpulse}
            title="Apply kinetic impulse / scatter burst to test inertia physics"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '5px',
              padding: '6px 10px',
              borderRadius: '6px',
              border: '1px solid transparent',
              backgroundColor: 'transparent',
              color: '#b0d1c6',
              fontSize: '11.5px',
              fontWeight: 600,
              cursor: 'pointer',
              transition: 'all 0.2s ease',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#f8fafc'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#b0d1c6'; }}
          >
            <Zap size={13} color="#f19d19" />
            <span>Impulse</span>
          </button>

          <div style={{ width: '1px', height: '16px', backgroundColor: 'rgba(255, 255, 255, 0.12)', margin: '0 2px' }} />

          <button
            onClick={handleFit}
            title="Fit graph to view"
            style={{
              padding: '6px 8px',
              borderRadius: '6px',
              border: '1px solid transparent',
              backgroundColor: 'transparent',
              color: '#b0d1c6',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all 0.2s ease',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#f8fafc'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#b0d1c6'; }}
          >
            <Maximize2 size={13} />
          </button>

          <button
            onClick={handleReset}
            title="Reset balanced layout"
            style={{
              padding: '6px 8px',
              borderRadius: '6px',
              border: '1px solid transparent',
              backgroundColor: 'transparent',
              color: '#b0d1c6',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all 0.2s ease',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#f8fafc'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#b0d1c6'; }}
          >
            <RotateCcw size={13} />
          </button>

          <div style={{ width: '1px', height: '16px', backgroundColor: 'rgba(255, 255, 255, 0.12)', margin: '0 2px' }} />

          <button
            onClick={handleZoomIn}
            title="Zoom In"
            style={{
              padding: '6px 8px',
              borderRadius: '6px',
              border: '1px solid transparent',
              backgroundColor: 'transparent',
              color: '#b0d1c6',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all 0.2s ease',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#f8fafc'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#b0d1c6'; }}
          >
            <ZoomIn size={13} />
          </button>

          <button
            onClick={handleZoomOut}
            title="Zoom Out"
            style={{
              padding: '6px 8px',
              borderRadius: '6px',
              border: '1px solid transparent',
              backgroundColor: 'transparent',
              color: '#b0d1c6',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all 0.2s ease',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#f8fafc'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#b0d1c6'; }}
          >
            <ZoomOut size={13} />
          </button>

          <div style={{ width: '1px', height: '16px', backgroundColor: 'rgba(255, 255, 255, 0.12)', margin: '0 2px' }} />

          {/* Cascade Dissemination Player */}
          <button
            onClick={handleToggleCascade}
            title={cascadePlaying ? "Pause Cascade Replay" : "Play Chronological Cascade"}
            style={{
              padding: '6px 10px',
              borderRadius: '6px',
              border: '1px solid',
              borderColor: cascadePlaying ? '#f59e0b' : 'rgba(245, 158, 11, 0.4)',
              backgroundColor: cascadePlaying ? 'rgba(245, 158, 11, 0.2)' : 'rgba(245, 158, 11, 0.08)',
              color: '#f59e0b',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '11px',
              fontWeight: 700,
              transition: 'all 0.2s ease',
            }}
          >
            {cascadePlaying ? <Pause size={12} /> : <Play size={12} />}
            <span>{cascadePlaying ? `Cascade ${cascadeStep}` : 'Replay Cascade'}</span>
          </button>
        </div>
      </div>

      {/* Bottom Hint Banner */}
      <div
        style={{
          position: 'absolute',
          bottom: '12px',
          left: '16px',
          pointerEvents: 'none',
          fontSize: '11px',
          color: '#64748b',
          fontFamily: 'var(--font-sans)',
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          backgroundColor: 'rgba(10, 15, 26, 0.7)',
          padding: '4px 10px',
          borderRadius: '6px',
          border: '1px solid rgba(255, 255, 255, 0.05)',
        }}
      >
        <span>💡 Drag &amp; fling nodes with inertia • Connected clusters stretch with elastic physics</span>
        <span>•</span>
        <span>Hover nodes to trace relationships</span>
      </div>
    </div>
  );
}
