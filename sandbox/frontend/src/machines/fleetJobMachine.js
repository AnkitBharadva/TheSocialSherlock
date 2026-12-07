/**
 * Fleet Studio Job & Stream State Machine
 * Coordinates fleet health, job launch, and terminal live log stream
 */
import { createMachine } from './core';

export const fleetJobMachine = createMachine({
  id: 'fleet-job-launcher',
  initial: 'checking_health',
  context: {
    fleetStatus: { online: false, checking: true, error: null },
    // Form config
    platform: 'telegram',
    target: '',
    isHashtag: false,
    maxPosts: 15,
    maxComments: 10,
    allPosts: false,
    allComments: false,
    downloadMedia: true,
    scrapeStories: false,
    scrapeHighlights: false,
    concurrency: 3,
    pacing: 'balanced',
    cookieSelection: 'auto',
    availableCookies: [],
    leases: [],

    // Active Job & Stream
    jobs: [],
    activeJobId: null,
    logs: [],
    logFilter: 'ALL',
    autoScroll: true,
    isPaused: false,
    logCollapsed: false,
    copiedLogs: false,
    streamMode: 'idle', // 'idle' | 'websocket' | 'polling'
    launchError: null,
  },
  states: {
    checking_health: {
      on: {
        HEALTH_OK: 'fleet_ready',
        HEALTH_OFFLINE: 'fleet_offline',
      },
    },
    fleet_offline: {
      on: {
        RETRY_HEALTH: 'checking_health',
        SET_FORM: { target: 'fleet_offline' },
      },
    },
    fleet_ready: {
      on: {
        HEALTH_OFFLINE: 'fleet_offline',
        START_LAUNCH: 'launching',
        SELECT_JOB: { target: 'fleet_ready' },
        SET_FORM: { target: 'fleet_ready' },
        UPDATE_STREAM: { target: 'fleet_ready' },
        UPDATE_LOGS: { target: 'fleet_ready' },
      },
    },
    launching: {
      on: {
        LAUNCH_SUCCESS: 'streaming',
        LAUNCH_ERROR: 'fleet_ready',
      },
    },
    streaming: {
      on: {
        JOB_COMPLETED: 'fleet_ready',
        JOB_STOPPED: 'fleet_ready',
        JOB_FAILED: 'fleet_ready',
        SELECT_JOB: { target: 'streaming' },
        UPDATE_LOGS: { target: 'streaming' },
        SET_STREAM_MODE: { target: 'streaming' },
        UPDATE_STREAM: { target: 'streaming' },
        START_LAUNCH: 'launching',
      },
    },
  },
  contextReducer: (ctx, action) => {
    switch (action.type) {
      case 'HEALTH_OK':
        return {
          ...ctx,
          fleetStatus: { online: true, checking: false, error: null },
        };
      case 'HEALTH_OFFLINE':
        return {
          ...ctx,
          fleetStatus: { online: false, checking: false, error: action.payload?.error || 'Fleet offline' },
        };
      case 'RETRY_HEALTH':
        return {
          ...ctx,
          fleetStatus: { ...ctx.fleetStatus, checking: true },
        };
      case 'SET_FORM':
        return {
          ...ctx,
          ...action.payload,
        };
      case 'START_LAUNCH':
        return {
          ...ctx,
          launchError: null,
        };
      case 'LAUNCH_SUCCESS':
        return {
          ...ctx,
          activeJobId: action.payload?.job_id || ctx.activeJobId,
          launchError: null,
          streamMode: 'websocket',
        };
      case 'LAUNCH_ERROR':
        return {
          ...ctx,
          launchError: action.payload?.error || 'Launch failed',
        };
      case 'SELECT_JOB':
        return {
          ...ctx,
          activeJobId: action.payload?.jobId ?? ctx.activeJobId,
        };
      case 'UPDATE_LOGS':
        return {
          ...ctx,
          logs: action.payload?.logs ?? ctx.logs,
        };
      case 'SET_STREAM_MODE':
        return {
          ...ctx,
          streamMode: action.payload?.mode || ctx.streamMode,
        };
      case 'UPDATE_STREAM':
        return {
          ...ctx,
          ...action.payload,
        };
      case 'JOB_COMPLETED':
      case 'JOB_STOPPED':
      case 'JOB_FAILED':
        return {
          ...ctx,
          streamMode: 'idle',
        };
      default:
        return { ...ctx, ...(action.payload || {}) };
    }
  },
});
