/**
 * Social Sherlock — Agent-Ready Finite State Machine Engine
 * Zero-dependency, native React 18 FSM with Agent Introspection Bus
 * Elevates UX (deterministic transitions), DX (declarative tables), and AX (introspectable states)
 */
import { useReducer, useEffect, useRef, useCallback, useMemo } from 'react';

// Global Agent Introspection Bus
if (typeof window !== 'undefined' && !window.__SHERLOCK_STATE__) {
  const registry = new Map();

  window.__SHERLOCK_STATE__ = {
    register: (id, getSnapshot, send) => {
      registry.set(id, { getSnapshot, send });
    },
    unregister: (id) => {
      registry.delete(id);
    },
    get: (id) => {
      const entry = registry.get(id);
      if (!entry) return null;
      return entry.getSnapshot();
    },
    list: () => {
      const res = {};
      for (const [id, entry] of registry.entries()) {
        res[id] = entry.getSnapshot();
      }
      return res;
    },
    send: (id, eventType, payload) => {
      const entry = registry.get(id);
      if (!entry) {
        console.warn(`[Sherlock FSM] Machine "${id}" not found.`);
        return false;
      }
      return entry.send(eventType, payload);
    },
  };
}

/**
 * Creates an immutable state machine specification
 * @param {Object} config Machine configuration object
 */
export function createMachine(config) {
  const {
    id = 'machine',
    initial,
    context = {},
    states = {},
    contextReducer = (ctx, action) => ({ ...ctx, ...(action.payload || {}) }),
  } = config;

  return {
    id,
    initial,
    initialContext: context,
    states,
    contextReducer,
  };
}

/**
 * Hook to consume a finite state machine inside a React component
 * @param {Object} machineSpec Machine specification created with createMachine
 * @param {Object} options Optional machine overrides (initialContext, onTransition)
 */
export function useMachine(machineSpec, options = {}) {
  const { id, initial, states, initialContext, contextReducer } = machineSpec;
  const mergedContext = useMemo(
    () => ({ ...initialContext, ...(options.initialContext || {}) }),
    []
  );

  const reducer = (state, action) => {
    const currentStateConfig = states[state.value];
    if (!currentStateConfig) {
      console.warn(`[Sherlock FSM] State "${state.value}" not defined in machine "${id}"`);
      return state;
    }

    const transition = currentStateConfig.on ? currentStateConfig.on[action.type] : undefined;
    if (!transition) {
      // Event not handled in current state: keep current state, but allow context update if targeted
      if (action.updateContextOnly) {
        const nextCtx = contextReducer(state.context, action);
        return { ...state, context: nextCtx };
      }
      return state;
    }

    let targetState = null;
    let guardPassed = true;

    if (typeof transition === 'string') {
      targetState = transition;
    } else if (typeof transition === 'object') {
      if (transition.guard && typeof transition.guard === 'function') {
        guardPassed = transition.guard(state.context, action);
      }
      if (guardPassed) {
        targetState = transition.target;
      }
    }

    if (!guardPassed || !targetState) {
      return state;
    }

    // Compute updated context
    const nextContext = transition.reducer
      ? transition.reducer(state.context, action)
      : contextReducer(state.context, action);

    return {
      value: targetState,
      context: nextContext,
      history: state.value,
    };
  };

  const [machineState, dispatch] = useReducer(reducer, {
    value: initial,
    context: mergedContext,
    history: null,
  });

  const stateRef = useRef(machineState);
  stateRef.current = machineState;

  const send = useCallback((eventOrType, payload) => {
    const action = typeof eventOrType === 'string'
      ? { type: eventOrType, payload }
      : { ...eventOrType };

    dispatch(action);
    if (options.onTransition) {
      options.onTransition(stateRef.current, action);
    }
  }, [options.onTransition]);

  const updateContext = useCallback((patchOrFn) => {
    if (typeof patchOrFn === 'function') {
      dispatch({
        type: '__CONTEXT_UPDATE__',
        updateContextOnly: true,
        payload: patchOrFn(stateRef.current.context),
      });
    } else {
      dispatch({
        type: '__CONTEXT_UPDATE__',
        updateContextOnly: true,
        payload: patchOrFn,
      });
    }
  }, []);

  const matches = useCallback((stateValue) => {
    return machineState.value === stateValue;
  }, [machineState.value]);

  const can = useCallback((eventType) => {
    const currentConfig = states[machineState.value];
    if (!currentConfig || !currentConfig.on) return false;
    const transition = currentConfig.on[eventType];
    if (!transition) return false;
    if (typeof transition === 'object' && transition.guard) {
      return transition.guard(machineState.context, { type: eventType });
    }
    return true;
  }, [machineState.value, machineState.context, states]);

  const possibleEvents = useMemo(() => {
    const currentConfig = states[machineState.value];
    if (!currentConfig || !currentConfig.on) return [];
    return Object.keys(currentConfig.on).filter((ev) => can(ev));
  }, [machineState.value, can, states]);

  // Register with Agent Introspection Bus
  useEffect(() => {
    if (typeof window === 'undefined' || !window.__SHERLOCK_STATE__) return;

    const instanceId = options.id || id;
    const getSnapshot = () => ({
      id: instanceId,
      state: stateRef.current.value,
      context: stateRef.current.context,
      history: stateRef.current.history,
      possibleEvents,
    });

    window.__SHERLOCK_STATE__.register(instanceId, getSnapshot, send);

    return () => {
      window.__SHERLOCK_STATE__.unregister(instanceId);
    };
  }, [id, options.id, possibleEvents, send]);

  const bindProps = useCallback((extraAttrs = {}) => ({
    'data-machine': options.id || id,
    'data-state': machineState.value,
    ...extraAttrs,
  }), [id, options.id, machineState.value]);

  return {
    state: machineState.value,
    context: machineState.context,
    history: machineState.history,
    matches,
    can,
    possibleEvents,
    send,
    updateContext,
    bindProps,
  };
}
