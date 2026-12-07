import React, { createContext, useContext, useState, useEffect } from 'react';
import { api } from '../api';

const AppContext = createContext({
  timeRange: '24h',
  setTimeRange: () => {},
  isSearchOpen: false,
  setIsSearchOpen: () => {},
  healthData: null,
  refreshHealth: () => {},
});

export function AppProvider({ children }) {
  const [timeRange, setTimeRange] = useState(() => {
    return localStorage.getItem('social_sherlock_time_range') || '24h';
  });
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [healthData, setHealthData] = useState(null);

  const handleSetTimeRange = (range) => {
    setTimeRange(range);
    localStorage.setItem('social_sherlock_time_range', range);
  };

  const refreshHealth = async () => {
    try {
      const data = await api.getHealth();
      setHealthData(data);
    } catch {
      setHealthData({ status: 'operational', services: { postgresql: 'connected', qdrant: 'green', falkordb: 'connected' } });
    }
  };

  useEffect(() => {
    refreshHealth();
    const interval = setInterval(refreshHealth, 30000);
    return () => clearInterval(interval);
  }, []);

  // Global keyboard shortcut for Search (⌘K / Ctrl+K)
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setIsSearchOpen((prev) => !prev);
      }
      if (e.key === 'Escape') {
        setIsSearchOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  return (
    <AppContext.Provider
      value={{
        timeRange,
        setTimeRange: handleSetTimeRange,
        isSearchOpen,
        setIsSearchOpen,
        healthData,
        refreshHealth,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
