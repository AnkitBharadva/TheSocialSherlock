import React, { useState } from 'react';
import { FiTerminal, FiExternalLink, FiCopy, FiCheck, FiSearch } from 'react-icons/fi';
import DataTable from '../ui/DataTable';
import Chip from '../ui/Chip';
import Button from '../ui/Button';
import Inspector from '../ui/Inspector';

export default function ArtifactsTab({
  dorkList = [],
  dorkQueries = [],
}) {
  const [selectedArtifact, setSelectedArtifact] = useState(null);
  const [copiedQuery, setCopiedQuery] = useState(null);
  const [copiedRaw, setCopiedRaw] = useState(false);

  const copyText = (txt, id) => {
    navigator.clipboard.writeText(txt);
    setCopiedQuery(id);
    setTimeout(() => setCopiedQuery(null), 2000);
  };

  const columns = [
    {
      key: 'query',
      label: 'Search Operator / Target Query',
      sortable: true,
      render: (row) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <FiSearch size={12} style={{ color: 'var(--text-muted)' }} />
          <code style={{ fontSize: '12px', color: 'var(--accent)', fontFamily: 'var(--font-mono)' }}>
            {row.query || row.operator || row.dork || 'Autonomous Search Query'}
          </code>
        </div>
      ),
    },
    {
      key: 'engine',
      label: 'Engine',
      render: (row) => (
        <Chip type="type" label={row.engine || row.source || 'WARP Egress'} />
      ),
    },
    {
      key: 'results_count',
      label: 'Results Captured',
      align: 'right',
      sortable: true,
      render: (row) => {
        const count = row.results_count || (row.results && row.results.length) || (row.articles && row.articles.length) || 0;
        return (
          <span style={{ fontVariantNumeric: 'tabular-nums', fontWeight: 600, color: 'var(--text-primary)' }}>
            {count.toLocaleString()}
          </span>
        );
      },
    },
    {
      key: 'captured_at',
      label: 'Captured',
      sortable: true,
      render: (row) => {
        const d = row.captured_at || row.scraped_at;
        return (
          <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
            {d ? new Date(d).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : 'Live / Active'}
          </span>
        );
      },
    },
    {
      key: 'actions',
      label: 'Actions',
      align: 'right',
      render: (row) => (
        <Button variant="ghost" size="sm" onClick={() => setSelectedArtifact(row)}>
          Inspect
        </Button>
      ),
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* Formulated Search Operator Queries */}
      {dorkQueries.length > 0 && (
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '14px 18px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px' }}>
            <FiTerminal size={14} style={{ color: 'var(--accent)' }} />
            <h3 style={{ margin: 0, fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>
              Target-Adapted Search Operators
            </h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            {dorkQueries.map((q, idx) => (
              <div
                key={idx}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  backgroundColor: 'var(--bg-surface-2)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '6px 12px',
                }}
              >
                <code style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>
                  {q}
                </code>
                <button
                  type="button"
                  onClick={() => copyText(q, idx)}
                  className="ui-btn ui-btn-ghost ui-btn-sm"
                  title="Copy search operator"
                  style={{ padding: '2px 6px' }}
                >
                  {copiedQuery === idx ? <FiCheck size={11} color="var(--success)" /> : <FiCopy size={11} />}
                  <span style={{ fontSize: '10px' }}>{copiedQuery === idx ? 'Copied' : 'Copy'}</span>
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Artifacts Table */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '16px',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
          <div>
            <h3 style={{ margin: 0, fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)' }}>
              Search Artifacts &amp; Intelligence Payloads
            </h3>
            <p style={{ margin: '2px 0 0', fontSize: '12px', color: 'var(--text-secondary)' }}>
              Indexed search query results and autonomous harvest responses
            </p>
          </div>
          <Chip type="count" label={`${dorkList.length} artifacts`} />
        </div>

        <DataTable
          columns={columns}
          data={dorkList}
          keyField="id"
          emptyMessage="No search artifacts captured for this investigation."
          onRowClick={(row) => setSelectedArtifact(row)}
        />
      </div>

      {/* Inspector Drawer for Raw Payload */}
      <Inspector
        isOpen={Boolean(selectedArtifact)}
        onClose={() => setSelectedArtifact(null)}
        width="560px"
        title="Search Artifact Payload"
        subtitle={selectedArtifact?.query || 'Raw Query Result'}
        headerActions={
          selectedArtifact && (
            <button
              type="button"
              className="ui-btn ui-btn-ghost ui-btn-sm"
              onClick={() => {
                navigator.clipboard.writeText(JSON.stringify(selectedArtifact, null, 2));
                setCopiedRaw(true);
                setTimeout(() => setCopiedRaw(false), 2000);
              }}
            >
              {copiedRaw ? <FiCheck size={12} color="var(--success)" /> : <FiCopy size={12} />}
              <span>{copiedRaw ? 'Copied' : 'JSON'}</span>
            </button>
          )
        }
      >
        {selectedArtifact && (
          <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '14px' }}>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <Chip type="type" label={selectedArtifact.engine || 'WARP Egress'} />
              <Chip type="count" label={`${selectedArtifact.results_count || (selectedArtifact.results && selectedArtifact.results.length) || 0} results`} />
            </div>

            <div>
              <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--text-secondary)', marginBottom: '6px' }}>
                Raw Captured JSON
              </div>
              <pre
                style={{
                  backgroundColor: 'var(--bg-surface-2)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '12px',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--text-primary)',
                  overflowX: 'auto',
                  maxHeight: '70vh',
                }}
              >
                {JSON.stringify(selectedArtifact, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Inspector>
    </div>
  );
}
