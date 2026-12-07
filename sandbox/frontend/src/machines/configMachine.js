/**
 * Configuration & System Telemetry State Machine
 * Coordinates config loading, section edits, dirty checking, saving, and service tests
 */
import { createMachine } from './core';

export const configMachine = createMachine({
  id: 'system-configuration',
  initial: 'loading',
  context: {
    configData: null,
    activeSection: 'llm',
    editedValues: {},
    revealedSecrets: {},
    saveSuccess: null,
    errorMsg: null,
    isDirty: false,
    testingService: {},
    testResults: {},
    systemInfo: null,
  },
  states: {
    loading: {
      on: {
        CONFIG_LOADED: 'clean',
        CONFIG_ERROR: 'error',
      },
    },
    clean: {
      on: {
        SELECT_SECTION: { target: 'clean' },
        EDIT_FIELD: 'dirty',
        TEST_SERVICE_START: { target: 'clean' },
        TEST_SERVICE_RESULT: { target: 'clean' },
        UPDATE_SYSTEM_INFO: { target: 'clean' },
        TOGGLE_SECRET: { target: 'clean' },
      },
    },
    dirty: {
      on: {
        SELECT_SECTION: { target: 'dirty' },
        EDIT_FIELD: { target: 'dirty' },
        START_SAVE: 'saving',
        RESET_SECTION: 'clean',
        TEST_SERVICE_START: { target: 'dirty' },
        TEST_SERVICE_RESULT: { target: 'dirty' },
        UPDATE_SYSTEM_INFO: { target: 'dirty' },
        TOGGLE_SECRET: { target: 'dirty' },
      },
    },
    saving: {
      on: {
        SAVE_SUCCESS: 'clean',
        SAVE_ERROR: 'dirty',
      },
    },
    error: {
      on: {
        RETRY: 'loading',
      },
    },
  },
  contextReducer: (ctx, action) => {
    switch (action.type) {
      case 'CONFIG_LOADED':
        return {
          ...ctx,
          configData: action.payload.configData,
          editedValues: action.payload.initialEdits,
          isDirty: false,
          errorMsg: null,
        };
      case 'CONFIG_ERROR':
        return {
          ...ctx,
          errorMsg: action.payload.error,
        };
      case 'SELECT_SECTION':
        return {
          ...ctx,
          activeSection: action.payload.sectionId,
          errorMsg: null,
        };
      case 'EDIT_FIELD': {
        const { sectionId, fieldKey, val } = action.payload;
        const nextEdits = {
          ...ctx.editedValues,
          [sectionId]: {
            ...(ctx.editedValues[sectionId] || {}),
            [fieldKey]: val,
          },
        };
        return {
          ...ctx,
          editedValues: nextEdits,
          isDirty: true,
          saveSuccess: null,
        };
      }
      case 'START_SAVE':
        return {
          ...ctx,
          errorMsg: null,
          saveSuccess: null,
        };
      case 'SAVE_SUCCESS':
        return {
          ...ctx,
          saveSuccess: action.payload.message,
          errorMsg: null,
          isDirty: false,
        };
      case 'SAVE_ERROR':
        return {
          ...ctx,
          errorMsg: action.payload.error,
        };
      case 'RESET_SECTION': {
        const { sectionId, originalValues } = action.payload;
        return {
          ...ctx,
          editedValues: {
            ...ctx.editedValues,
            [sectionId]: { ...originalValues },
          },
          isDirty: false,
          saveSuccess: action.payload.message || null,
        };
      }
      case 'TEST_SERVICE_START':
        return {
          ...ctx,
          testingService: {
            ...ctx.testingService,
            [action.payload.service]: true,
          },
        };
      case 'TEST_SERVICE_RESULT':
        return {
          ...ctx,
          testingService: {
            ...ctx.testingService,
            [action.payload.service]: false,
          },
          testResults: {
            ...ctx.testResults,
            [action.payload.service]: action.payload.result,
          },
        };
      case 'UPDATE_SYSTEM_INFO':
        return {
          ...ctx,
          systemInfo: action.payload.info,
        };
      case 'TOGGLE_SECRET':
        return {
          ...ctx,
          revealedSecrets: {
            ...ctx.revealedSecrets,
            [action.payload.key]: !ctx.revealedSecrets[action.payload.key],
          },
        };
      default:
        return { ...ctx, ...(action.payload || {}) };
    }
  },
});
