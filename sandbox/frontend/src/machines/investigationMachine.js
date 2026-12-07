/**
 * Investigation Lifecycle State Machine
 * Centralizes the mission lifecycle:
 * idle -> submitting -> polling -> ready (or failed)
 */
import { createMachine } from './core';

export const investigationMachine = createMachine({
  id: 'investigation-lifecycle',
  initial: 'idle',
  context: {
    query: '',
    forceRefresh: false,
    scrapeEngine: 'fast',
    historicalDays: 90,
    selectedOsamPlatforms: ['x', 'instagram', 'reddit'],
    cockpitOsamDownloadMedia: false,
    cockpitOsamMaxComments: 10,
    showOptionsPopover: false,

    missionData: null,
    missionStatus: null,
    error: null,
    investigationId: null,

    // Deep views & selection
    selectedNode: null,
    selectedPostForDossier: null,
    copiedBrief: false,

    // Vault telemetry
    vaultSummary: null,
    recentInvestigations: [],
    loadingRecent: false,

    // Deep analytics
    emotionData: null,
    emotionLoading: false,
    demographicsData: null,
    demographicsLoading: false,
  },
  states: {
    idle: {
      on: {
        START_SEARCH: 'submitting',
        LOAD_INVESTIGATION: 'submitting',
        SET_CONFIG: { target: 'idle' },
        TOGGLE_OPTIONS: { target: 'idle' },
      },
    },
    submitting: {
      on: {
        CACHE_HIT: 'ready',
        POLL_START: 'polling',
        FAIL: 'failed',
        ABORT: 'idle',
      },
    },
    polling: {
      on: {
        POLL_UPDATE: { target: 'polling' },
        COMPLETE: 'ready',
        FAIL: 'failed',
        ABORT: 'idle',
      },
    },
    ready: {
      on: {
        START_SEARCH: 'submitting',
        LOAD_INVESTIGATION: 'submitting',
        SELECT_NODE: { target: 'ready' },
        SELECT_POST: { target: 'ready' },
        UPDATE_ANALYTICS: { target: 'ready' },
        RESET: 'idle',
      },
    },
    failed: {
      on: {
        RETRY: 'submitting',
        START_SEARCH: 'submitting',
        LOAD_INVESTIGATION: 'submitting',
        DISMISS: 'idle',
      },
    },
  },
  contextReducer: (ctx, action) => {
    switch (action.type) {
      case 'START_SEARCH':
        return {
          ...ctx,
          query: action.payload?.query ?? ctx.query,
          forceRefresh: action.payload?.forceRefresh ?? ctx.forceRefresh,
          error: null,
          missionStatus: 'STARTING',
          selectedNode: null,
          emotionData: null,
          demographicsData: null,
        };
      case 'LOAD_INVESTIGATION':
        return {
          ...ctx,
          query: action.payload?.query ?? ctx.query,
          investigationId: action.payload?.id ?? ctx.investigationId,
          error: null,
          missionStatus: 'LOADING',
          selectedNode: null,
          emotionData: null,
          demographicsData: null,
        };
      case 'CACHE_HIT':
        return {
          ...ctx,
          missionData: action.payload.dossier,
          missionStatus: 'COMPLETED',
          investigationId: action.payload.investigation_id || null,
          error: null,
        };
      case 'POLL_START':
        return {
          ...ctx,
          investigationId: action.payload.investigationId,
          missionStatus: 'STARTED',
          error: null,
        };
      case 'POLL_UPDATE':
        return {
          ...ctx,
          missionStatus: action.payload.status,
        };
      case 'COMPLETE':
        return {
          ...ctx,
          missionData: action.payload.dossier,
          missionStatus: 'COMPLETED',
          error: null,
        };
      case 'FAIL':
        return {
          ...ctx,
          error: action.payload?.error || 'Investigation pipeline failed',
          missionStatus: 'FAILED',
        };
      case 'ABORT':
      case 'DISMISS':
      case 'RESET':
        return {
          ...ctx,
          error: null,
          missionStatus: null,
          investigationId: null,
        };
      case 'SET_CONFIG':
        return {
          ...ctx,
          ...action.payload,
        };
      case 'TOGGLE_OPTIONS':
        return {
          ...ctx,
          showOptionsPopover: !ctx.showOptionsPopover,
        };
      case 'SELECT_NODE':
        return {
          ...ctx,
          selectedNode: action.payload?.node ?? null,
        };
      case 'SELECT_POST':
        return {
          ...ctx,
          selectedPostForDossier: action.payload?.post ?? null,
        };
      case 'UPDATE_ANALYTICS':
        return {
          ...ctx,
          ...action.payload,
        };
      case 'SET_VAULT_DATA':
        return {
          ...ctx,
          ...action.payload,
        };
      default:
        return { ...ctx, ...(action.payload || {}) };
    }
  },
});
