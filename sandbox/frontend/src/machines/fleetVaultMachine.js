/**
 * Fleet Data Vault State Machine
 * Coordinates platform-target drilldown, post inspection drawer, and PostgreSQL vault sync
 */
import { createMachine } from './core';

export const fleetVaultMachine = createMachine({
  id: 'fleet-vault-explorer',
  initial: 'idle',
  context: {
    platforms: [],
    selectedPlatform: '',
    targets: [],
    selectedTarget: null,
    profile: null,
    posts: [],
    loadingPosts: false,

    // Post inspection
    inspectingPost: null,
    postDetails: {},
    loadingDetails: false,
    activeTab: 'comments',
    likerSearch: '',
    commentSearch: '',
    copiedRaw: false,

    // Sync to PostgreSQL
    syncingVault: false,
    syncFeedback: null,

    // Full-Text Search
    searchQuery: '',
    searchResults: null,
    searching: false,
    selectedChip: null,

    // Request sequence tracking to kill race conditions
    lastTargetRequestId: 0,
  },
  states: {
    idle: {
      on: {
        LOAD_PLATFORMS_START: { target: 'idle' },
        PLATFORMS_LOADED: { target: 'idle' },
        SELECT_PLATFORM: { target: 'idle' },
        TARGETS_LOADED: { target: 'idle' },
        SELECT_TARGET: { target: 'idle' },
        POSTS_FETCH_START: 'fetching_posts',
        INSPECT_POST: 'inspecting',
        SYNC_START: 'syncing',
        SEARCH_START: 'searching',
      },
    },
    fetching_posts: {
      on: {
        POSTS_FETCH_SUCCESS: 'idle',
        POSTS_FETCH_FAIL: 'idle',
        SELECT_PLATFORM: 'idle',
        SELECT_TARGET: 'idle',
      },
    },
    inspecting: {
      on: {
        CLOSE_INSPECTOR: 'idle',
        INSPECT_POST: 'inspecting',
        SET_INSPECTOR_TAB: { target: 'inspecting' },
        DETAILS_FETCH_SUCCESS: { target: 'inspecting' },
        DETAILS_FETCH_FAIL: { target: 'inspecting' },
      },
    },
    syncing: {
      on: {
        SYNC_SUCCESS: 'idle',
        SYNC_FAIL: 'idle',
        DISMISS_SYNC_FEEDBACK: { target: 'idle' },
      },
    },
    searching: {
      on: {
        SEARCH_SUCCESS: 'idle',
        SEARCH_FAIL: 'idle',
        CLEAR_SEARCH: 'idle',
      },
    },
  },
  contextReducer: (ctx, action) => {
    switch (action.type) {
      case 'PLATFORMS_LOADED':
        return {
          ...ctx,
          platforms: action.payload.platforms,
          selectedPlatform: ctx.selectedPlatform || (action.payload.platforms[0] || ''),
        };
      case 'SELECT_PLATFORM':
        return {
          ...ctx,
          selectedPlatform: action.payload.platform,
          targets: [],
          selectedTarget: null,
          profile: null,
          posts: [],
          inspectingPost: null,
        };
      case 'TARGETS_LOADED':
        return {
          ...ctx,
          targets: action.payload.targets,
          selectedTarget: action.payload.firstTarget ?? ctx.selectedTarget,
        };
      case 'SELECT_TARGET':
        return {
          ...ctx,
          selectedTarget: action.payload.target,
          inspectingPost: null,
          syncFeedback: null,
        };
      case 'POSTS_FETCH_START':
        return {
          ...ctx,
          loadingPosts: true,
          profile: null,
          posts: [],
          lastTargetRequestId: action.payload.requestId,
        };
      case 'POSTS_FETCH_SUCCESS':
        // Guard against race conditions: only update if matching latest request ID
        if (action.payload.requestId && action.payload.requestId < ctx.lastTargetRequestId) {
          return ctx;
        }
        return {
          ...ctx,
          loadingPosts: false,
          profile: action.payload.profile,
          posts: action.payload.posts,
        };
      case 'POSTS_FETCH_FAIL':
        return {
          ...ctx,
          loadingPosts: false,
        };
      case 'INSPECT_POST':
        return {
          ...ctx,
          inspectingPost: action.payload.post,
          activeTab: 'comments',
        };
      case 'CLOSE_INSPECTOR':
        return {
          ...ctx,
          inspectingPost: null,
        };
      case 'SET_INSPECTOR_TAB':
        return {
          ...ctx,
          activeTab: action.payload.tab,
        };
      case 'DETAILS_FETCH_SUCCESS':
        return {
          ...ctx,
          loadingDetails: false,
          postDetails: {
            ...ctx.postDetails,
            [action.payload.postId]: action.payload.details,
          },
        };
      case 'DETAILS_FETCH_FAIL':
        return {
          ...ctx,
          loadingDetails: false,
        };
      case 'SYNC_START':
        return {
          ...ctx,
          syncingVault: true,
          syncFeedback: null,
        };
      case 'SYNC_SUCCESS':
        return {
          ...ctx,
          syncingVault: false,
          syncFeedback: {
            type: 'success',
            message: action.payload.message,
          },
        };
      case 'SYNC_FAIL':
        return {
          ...ctx,
          syncingVault: false,
          syncFeedback: {
            type: 'error',
            message: action.payload.message,
          },
        };
      case 'DISMISS_SYNC_FEEDBACK':
        return {
          ...ctx,
          syncFeedback: null,
        };
      case 'SEARCH_START':
        return {
          ...ctx,
          searching: true,
          searchQuery: action.payload?.query ?? ctx.searchQuery,
          selectedChip: action.payload?.chip ?? ctx.selectedChip,
        };
      case 'SEARCH_SUCCESS':
        return {
          ...ctx,
          searching: false,
          searchResults: action.payload.results,
        };
      case 'SEARCH_FAIL':
        return {
          ...ctx,
          searching: false,
          searchResults: [],
        };
      case 'CLEAR_SEARCH':
        return {
          ...ctx,
          searchQuery: '',
          searchResults: null,
          selectedChip: null,
          searching: false,
        };
      default:
        return { ...ctx, ...(action.payload || {}) };
    }
  },
});
