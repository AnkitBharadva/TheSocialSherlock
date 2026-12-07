/**
 * OSAM Scrape Fleet State Machine
 * Reusable modal state machine for deep OSAM scraping
 * Eliminates duplicate states across InvestigationVaultView and PostgresVaultExplorer
 */
import { createMachine } from './core';

export const osamScrapeMachine = createMachine({
  id: 'osam-scrape-modal',
  initial: 'closed',
  context: {
    isOpen: false,
    platform: 'instagram',
    target: '',
    maxPosts: 20,
    maxComments: 10,
    yearFilter: '',
    monthFilter: '',
    downloadMedia: true,
    result: null,
    error: null,
    investigationId: null,
  },
  states: {
    closed: {
      on: {
        OPEN: 'open_idle',
      },
    },
    open_idle: {
      on: {
        CLOSE: 'closed',
        SET_FIELD: { target: 'open_idle' },
        START_SCRAPE: 'scraping',
      },
    },
    scraping: {
      on: {
        SCRAPE_SUCCESS: 'success',
        SCRAPE_ERROR: 'failed',
        CANCEL: 'open_idle',
      },
    },
    success: {
      on: {
        CLOSE: 'closed',
        RESET: 'open_idle',
      },
    },
    failed: {
      on: {
        RETRY: 'scraping',
        CLOSE: 'closed',
        RESET: 'open_idle',
      },
    },
  },
  contextReducer: (ctx, action) => {
    switch (action.type) {
      case 'OPEN':
        return {
          ...ctx,
          isOpen: true,
          platform: action.payload?.platform || ctx.platform,
          target: action.payload?.target || '',
          investigationId: action.payload?.investigationId || null,
          result: null,
          error: null,
        };
      case 'CLOSE':
        return {
          ...ctx,
          isOpen: false,
          error: null,
        };
      case 'SET_FIELD':
        return {
          ...ctx,
          ...action.payload,
        };
      case 'START_SCRAPE':
        return {
          ...ctx,
          error: null,
          result: null,
        };
      case 'SCRAPE_SUCCESS':
        return {
          ...ctx,
          result: action.payload?.result || null,
          error: null,
        };
      case 'SCRAPE_ERROR':
        return {
          ...ctx,
          error: action.payload?.error || 'Scrape operation failed',
        };
      case 'RESET':
        return {
          ...ctx,
          error: null,
          result: null,
        };
      default:
        return { ...ctx, ...(action.payload || {}) };
    }
  },
});
