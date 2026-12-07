import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiSearch,
  FiX,
  FiArrowRight,
  FiShield,
  FiTrendingUp,
  FiDatabase,
  FiRadio,
  FiSettings,
  FiGlobe,
  FiShare2,
  FiCommand
} from 'react-icons/fi';
import { useApp } from '../context/AppContext';

export default function GlobalSearchModal() {
  const { isSearchOpen, setIsSearchOpen } = useApp();
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (isSearchOpen) {
      setQuery('');
      setSelectedIndex(0);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [isSearchOpen]);

  if (!isSearchOpen) return null;

  const navItems = [
    { label: 'Investigation Vault', group: 'Navigation', path: '/investigate', icon: <FiShield size={14} />, desc: 'Deep target intelligence & multi-source analysis' },
    { label: 'Command Center', group: 'Navigation', path: '/', icon: <FiTrendingUp size={14} />, desc: 'Operational briefing & high-priority shifts' },
    { label: 'Trend Radar', group: 'Navigation', path: '/trends', icon: <FiTrendingUp size={14} />, desc: 'Real-time social momentum & topic trajectory' },
    { label: 'Network Intelligence', group: 'Navigation', path: '/fleet/network', icon: <FiShare2 size={14} />, desc: 'Relationship topology & bridge accounts' },
    { label: 'Vault Explorer', group: 'Navigation', path: '/vault', icon: <FiDatabase size={14} />, desc: 'Indexed records, raw posts & entities' },
    { label: 'Collection Studio', group: 'Navigation', path: '/fleet', icon: <FiRadio size={14} />, desc: 'Scrape missions & collector fleet' },
    { label: 'Target Registry', group: 'Admin', path: '/targets', icon: <FiGlobe size={14} />, desc: 'Monitored entities & platform identifiers' },
    { label: 'System Configuration', group: 'Admin', path: '/config', icon: <FiSettings size={14} />, desc: 'Inference models, heuristics & parameters' },
  ];

  const suggestedTargets = [
    { label: 'Rahul Gandhi', group: 'Target', path: '/investigate', query: 'Rahul Gandhi', desc: 'Active investigation dossier' },
    { label: 'Narendra Modi', group: 'Target', path: '/investigate', query: 'Narendra Modi', desc: 'Active investigation dossier' },
    { label: 'ISRO Gaganyaan', group: 'Target', path: '/investigate', query: 'ISRO Gaganyaan', desc: 'Recent aerospace investigation' },
    { label: 'NVIDIA Quantum computing', group: 'Target', path: '/investigate', query: 'NVIDIA Quantum computing', desc: 'Technology cluster inquiry' },
  ];

  const allItems = [...navItems, ...suggestedTargets];
  const filtered = query.trim()
    ? allItems.filter(item =>
        item.label.toLowerCase().includes(query.toLowerCase()) ||
        item.desc.toLowerCase().includes(query.toLowerCase())
      )
    : allItems;

  const handleSelect = (item) => {
    setIsSearchOpen(false);
    if (item.query) {
      navigate(`${item.path}?q=${encodeURIComponent(item.query)}`);
    } else {
      navigate(item.path);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex(prev => (prev + 1) % (filtered.length || 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex(prev => (prev - 1 + filtered.length) % (filtered.length || 1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (filtered[selectedIndex]) {
        handleSelect(filtered[selectedIndex]);
      }
    }
  };

  return (
    <div
      className="global-search-overlay"
      onClick={() => setIsSearchOpen(false)}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="global-search-modal"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={handleKeyDown}
      >
        <div className="global-search-input-row">
          <FiSearch size={16} className="search-input-icon" />
          <input
            ref={inputRef}
            type="text"
            className="global-search-input"
            placeholder="Search targets, investigations, views, or commands... (↑↓ to navigate, ↵ to select)"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIndex(0);
            }}
          />
          <kbd className="esc-badge">ESC</kbd>
        </div>

        <div className="global-search-results">
          {filtered.length === 0 ? (
            <div className="global-search-empty">
              No matching targets or views found for "{query}"
            </div>
          ) : (
            filtered.map((item, idx) => (
              <div
                key={idx}
                className={`global-search-item ${idx === selectedIndex ? 'selected' : ''}`}
                onClick={() => handleSelect(item)}
                onMouseEnter={() => setSelectedIndex(idx)}
              >
                <div className="item-icon-wrap">
                  {item.icon || <FiShield size={14} />}
                </div>
                <div className="item-content">
                  <div className="item-title-row">
                    <span className="item-label">{item.label}</span>
                    <span className="item-group-chip">{item.group}</span>
                  </div>
                  <span className="item-desc">{item.desc}</span>
                </div>
                <FiArrowRight size={13} className="item-arrow" />
              </div>
            ))
          )}
        </div>

        <div className="global-search-footer">
          <span>Navigate with <kbd>↑</kbd> <kbd>↓</kbd></span>
          <span>Open with <kbd>↵</kbd></span>
          <span>Close with <kbd>Esc</kbd></span>
        </div>
      </div>
    </div>
  );
}
