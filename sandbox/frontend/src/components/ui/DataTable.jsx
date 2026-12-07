import React, { useState } from 'react';
import { FiArrowUp, FiArrowDown, FiMaximize2, FiMinimize2 } from 'react-icons/fi';

export default function DataTable({
  columns = [], // [{ key, label, align = 'left', sortable = false, render: (row) => ... }]
  data = [],
  keyField = 'id',
  onRowClick = null,
  emptyMessage = 'No records found.',
  toolbar = null,
  initialSortKey = null,
  initialSortDir = 'asc',
  className = '',
}) {
  const [density, setDensity] = useState(() => {
    return localStorage.getItem('social_sherlock_table_density') || 'comfortable';
  });
  const [sortKey, setSortKey] = useState(initialSortKey);
  const [sortDir, setSortDir] = useState(initialSortDir);

  const toggleDensity = () => {
    const next = density === 'comfortable' ? 'compact' : 'comfortable';
    setDensity(next);
    localStorage.setItem('social_sherlock_table_density', next);
  };

  const handleSort = (col) => {
    if (!col.sortable) return;
    if (sortKey === col.key) {
      setSortDir(prev => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(col.key);
      setSortDir('asc');
    }
  };

  const sortedData = React.useMemo(() => {
    if (!sortKey) return data;
    return [...data].sort((a, b) => {
      let valA = a[sortKey];
      let valB = b[sortKey];
      if (typeof valA === 'string') valA = valA.toLowerCase();
      if (typeof valB === 'string') valB = valB.toLowerCase();
      if (valA < valB) return sortDir === 'asc' ? -1 : 1;
      if (valA > valB) return sortDir === 'asc' ? 1 : -1;
      return 0;
    });
  }, [data, sortKey, sortDir]);

  return (
    <div className={`ui-datatable-container ${density} ${className}`.trim()}>
      {/* Table Toolbar */}
      <div className="ui-datatable-toolbar">
        <div className="ui-datatable-toolbar-left">
          {toolbar}
          <span className="ui-datatable-count">{data.length} records</span>
        </div>
        <div className="ui-datatable-toolbar-right">
          <button
            type="button"
            className="ui-datatable-density-toggle"
            onClick={toggleDensity}
            title={density === 'comfortable' ? 'Switch to Compact view' : 'Switch to Comfortable view'}
          >
            {density === 'comfortable' ? <FiMinimize2 size={12} /> : <FiMaximize2 size={12} />}
            <span>{density === 'comfortable' ? 'Compact' : 'Comfortable'}</span>
          </button>
        </div>
      </div>

      {/* Table Body */}
      <div className="ui-datatable-scroll">
        <table className="ui-datatable">
          <thead>
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={`${col.sortable ? 'sortable' : ''} ${col.align === 'right' ? 'align-right' : ''}`}
                  onClick={() => handleSort(col)}
                >
                  <div className="ui-th-inner">
                    <span>{col.label}</span>
                    {col.sortable && sortKey === col.key && (
                      <span className="ui-sort-indicator">
                        {sortDir === 'asc' ? <FiArrowUp size={11} /> : <FiArrowDown size={11} />}
                      </span>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sortedData.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="ui-datatable-empty">
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              sortedData.map((row, idx) => (
                <tr
                  key={row[keyField] || idx}
                  className={onRowClick ? 'clickable' : ''}
                  onClick={() => onRowClick && onRowClick(row)}
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className={col.align === 'right' ? 'align-right' : ''}
                    >
                      {col.render ? col.render(row) : row[col.key]}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
