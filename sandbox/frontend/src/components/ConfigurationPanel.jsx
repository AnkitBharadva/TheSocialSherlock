import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../api';
import {
  FiSettings,
  FiCpu,
  FiZap,
  FiDatabase,
  FiClock,
  FiTrendingUp,
  FiGlobe,
  FiKey,
  FiRadio,
  FiSave,
  FiRotateCcw,
  FiCheckCircle,
  FiAlertTriangle,
  FiActivity,
  FiEye,
  FiEyeOff,
  FiHardDrive,
  FiRefreshCw
} from 'react-icons/fi';
import PageHeader from './ui/PageHeader';
import Button from './ui/Button';
import Chip from './ui/Chip';
import { useMachine } from '../machines/core';
import { configMachine } from '../machines/configMachine';

const SECTION_ICONS = {
  llm: <FiCpu size={15} />,
  groq: <FiZap size={15} />,
  database: <FiDatabase size={15} />,
  scheduler: <FiClock size={15} />,
  trends: <FiTrendingUp size={15} />,
  crawler: <FiGlobe size={15} />,
  credentials: <FiKey size={15} />,
  fleet: <FiRadio size={15} />,
};

function sanitizeSectionLabel(secId, rawLabel = '') {
  if (secId === 'groq' || rawLabel.toLowerCase().includes('groq')) {
    return 'Fast Inference Engine';
  }
  return rawLabel;
}

export default function ConfigurationPanel() {
  const machine = useMachine(configMachine, {
    id: 'system-configuration',
  });
  const { context, state, send } = machine;

  const loadConfig = useCallback(async () => {
    try {
      const data = await api.getConfig();
      const initialEdits = {};
      Object.entries(data).forEach(([secId, sec]) => {
        initialEdits[secId] = {};
        Object.entries(sec.fields).forEach(([fKey, fMeta]) => {
          initialEdits[secId][fKey] = fMeta.value;
        });
      });
      send('CONFIG_LOADED', { configData: data, initialEdits });
    } catch (err) {
      send('CONFIG_ERROR', { error: `Failed to load configuration: ${err.message}` });
    }
  }, [send]);

  const loadSystemInfo = useCallback(async () => {
    try {
      const info = await api.getSystemInfo();
      send('UPDATE_SYSTEM_INFO', { info });
    } catch {}
  }, [send]);

  useEffect(() => {
    loadConfig();
    loadSystemInfo();
    const timer = setInterval(loadSystemInfo, 10000);
    return () => clearInterval(timer);
  }, [loadConfig, loadSystemInfo]);

  const handleFieldChange = (sectionId, fieldKey, val) => {
    send('EDIT_FIELD', { sectionId, fieldKey, val });
  };

  const toggleRevealSecret = (key) => {
    send('TOGGLE_SECRET', { key });
  };

  const handleSaveSection = async (sectionId) => {
    send('START_SAVE');
    try {
      const sectionEdits = context.editedValues[sectionId] || {};
      await api.updateConfig(sectionId, sectionEdits);
      const displayLabel = sanitizeSectionLabel(sectionId, context.configData[sectionId]?.label);
      send('SAVE_SUCCESS', {
        message: `Section "${displayLabel}" saved and applied.`,
      });
      await loadConfig();
    } catch (err) {
      send('SAVE_ERROR', { error: `Save failed: ${err.message}` });
    }
  };

  const handleResetSection = async (sectionId) => {
    const displayLabel = sanitizeSectionLabel(sectionId, context.configData[sectionId]?.label);
    try {
      await api.resetConfig(sectionId);
      await loadConfig();
      send('SAVE_SUCCESS', { message: `Reset "${displayLabel}" to defaults.` });
    } catch (err) {
      send('SAVE_ERROR', { error: `Reset failed: ${err.message}` });
    }
  };

  const handleTestService = async (serviceName) => {
    send('TEST_SERVICE_START', { service: serviceName });
    try {
      const res = await api.testConnection(serviceName);
      send('TEST_SERVICE_RESULT', { service: serviceName, result: res });
    } catch (err) {
      send('TEST_SERVICE_RESULT', { service: serviceName, result: { status: 'error', error: err.message } });
    }
  };

  const handleRestartScheduler = async () => {
    try {
      const res = await api.restartScheduler();
      send('SAVE_SUCCESS', { message: `Scheduler restarted with ${res.crawl_interval_min}m interval.` });
    } catch (err) {
      send('SAVE_ERROR', { error: `Restart failed: ${err.message}` });
    }
  };

  if (!context.configData) {
    return (
      <div
        style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}
        {...machine.bindProps()}
      >
        <PageHeader
          title="System Configuration"
          subtitle="Runtime parameters, service connections, thresholds and model providers"
        />
        {state === 'error' ? (
          <div style={{
            padding: '20px',
            background: 'rgba(205, 66, 70, 0.08)',
            border: '1px solid var(--critical)',
            borderRadius: 'var(--radius-md)',
            marginTop: 20,
            display: 'flex',
            flexDirection: 'column',
            gap: 12,
            alignItems: 'flex-start',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--critical)', fontWeight: 600 }}>
              <FiAlertTriangle size={18} />
              <span>{context.errorMsg || 'Failed to load system configuration'}</span>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: 'var(--text-secondary)' }}>
              Configuration service is unreachable or returned an error. Verify that the backend server is operational.
            </p>
            <Button variant="primary" size="sm" onClick={() => { send('RETRY'); loadConfig(); }}>
              <FiRefreshCw size={12} style={{ marginRight: 6 }} /> Retry loading configuration
            </Button>
          </div>
        ) : (
          <div style={{ padding: 60, textAlign: 'center', color: 'var(--text-muted)' }}>
            <FiRefreshCw className="spin" size={24} style={{ marginBottom: 12 }} />
            <div style={{ fontSize: 13 }}>Loading system configuration matrix...</div>
          </div>
        )}
      </div>
    );
  }

  const currentSection = context.configData[context.activeSection];
  const fields = currentSection?.fields || {};
  const currentSectionLabel = sanitizeSectionLabel(context.activeSection, currentSection?.label);
  const currentSectionDesc = (currentSection?.description || '').replace(/groq/gi, 'high-speed inference');
  const isSaving = state === 'saving';

  return (
    <div
      style={{ padding: '24px 32px', color: 'var(--text-primary)', maxWidth: 1600, margin: '0 auto' }}
      {...machine.bindProps({
        'data-active-section': context.activeSection,
        'data-dirty': context.isDirty ? 'true' : 'false',
      })}
    >
      {/* Canonical PageHeader */}
      <PageHeader
        title="System Configuration"
        subtitle="Runtime parameters, service connections, thresholds and model providers"
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            {context.activeSection === 'scheduler' && (
              <Button
                variant="secondary"
                size="sm"
                onClick={handleRestartScheduler}
              >
                <FiRefreshCw size={12} style={{ marginRight: 6 }} /> Restart scheduler
              </Button>
            )}

            <Button
              variant="ghost"
              size="sm"
              onClick={() => handleResetSection(context.activeSection)}
            >
              <FiRotateCcw size={12} style={{ marginRight: 6 }} /> Reset section
            </Button>

            <Button
              variant="primary"
              size="sm"
              onClick={() => handleSaveSection(context.activeSection)}
              disabled={isSaving}
            >
              <FiSave size={12} style={{ marginRight: 6 }} />
              {isSaving ? 'Applying...' : 'Save & Apply'}
            </Button>
          </div>
        }
      />

      {/* Notifications */}
      {context.saveSuccess && (
        <div style={{
          padding: '10px 14px',
          borderRadius: 'var(--radius-sm)',
          background: 'rgba(35, 133, 81, 0.1)',
          border: '1px solid var(--ok)',
          color: 'var(--ok)',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          fontSize: 12
        }}>
          <FiCheckCircle size={14} />
          <span>{context.saveSuccess}</span>
        </div>
      )}

      {context.errorMsg && (
        <div style={{
          padding: '10px 14px',
          borderRadius: 'var(--radius-sm)',
          background: 'rgba(205, 66, 70, 0.1)',
          border: '1px solid var(--critical)',
          color: 'var(--critical)',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          fontSize: 12
        }}>
          <FiAlertTriangle size={14} />
          <span>{context.errorMsg}</span>
        </div>
      )}

      {/* Two-Column Layout */}
      <div style={{ display: 'grid', gridTemplateColumns: '240px 1fr', gap: 20, marginBottom: 20 }}>
        {/* Left Section Navigation */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: 8,
          height: 'fit-content'
        }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', padding: '8px 10px 6px' }}>
            Configuration Matrix
          </div>
          {Object.entries(context.configData).map(([secId, sec]) => {
            const isAct = context.activeSection === secId;
            const displayLabel = sanitizeSectionLabel(secId, sec.label);
            return (
              <button
                key={secId}
                onClick={() => send('SELECT_SECTION', { sectionId: secId })}
                style={{
                  width: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  padding: '8px 12px',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  background: isAct ? 'var(--accent-tint)' : 'transparent',
                  borderLeft: isAct ? '2px solid var(--accent)' : '2px solid transparent',
                  color: isAct ? 'var(--text-primary)' : 'var(--text-secondary)',
                  fontWeight: isAct ? 600 : 400,
                  fontSize: 12,
                  cursor: 'pointer',
                  textAlign: 'left',
                  transition: 'all 0.15s',
                  marginBottom: 2
                }}
              >
                <span style={{ color: isAct ? 'var(--accent)' : 'var(--text-muted)' }}>
                  {SECTION_ICONS[secId] || <FiSettings size={14} />}
                </span>
                <span>{displayLabel}</span>
              </button>
            );
          })}
        </div>

        {/* Right Active Section Form */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: 20
        }}>
          {/* Section Header with Test Button */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 16, paddingBottom: 12, borderBottom: '1px solid var(--border)' }}>
            <div>
              <h2 style={{ margin: 0, fontSize: 15, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 8, color: 'var(--text-primary)' }}>
                {SECTION_ICONS[context.activeSection]} {currentSectionLabel}
              </h2>
              {currentSectionDesc && (
                <p style={{ margin: '4px 0 0', color: 'var(--text-secondary)', fontSize: 12 }}>
                  {currentSectionDesc}
                </p>
              )}
            </div>

            {/* Test Connection Button */}
            {['llm', 'groq', 'database', 'fleet'].includes(context.activeSection) && (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6 }}>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => handleTestService(context.activeSection === 'database' ? 'postgresql' : context.activeSection)}
                  disabled={context.testingService[context.activeSection === 'database' ? 'postgresql' : context.activeSection]}
                >
                  <FiActivity size={12} className={context.testingService[context.activeSection === 'database' ? 'postgresql' : context.activeSection] ? 'spin' : ''} style={{ marginRight: 6 }} />
                  {context.testingService[context.activeSection === 'database' ? 'postgresql' : context.activeSection] ? 'Testing...' : 'Test connection'}
                </Button>

                {context.testResults[context.activeSection === 'database' ? 'postgresql' : context.activeSection] && (
                  <div>
                    {context.testResults[context.activeSection === 'database' ? 'postgresql' : context.activeSection].status === 'connected' ? (
                      <Chip
                        variant="status"
                        status="ok"
                        label={`Connected (${context.testResults[context.activeSection === 'database' ? 'postgresql' : context.activeSection].latency_ms || 0}ms)`}
                      />
                    ) : (
                      <Chip
                        variant="status"
                        status="critical"
                        label={`Error: ${context.testResults[context.activeSection === 'database' ? 'postgresql' : context.activeSection].detail || 'Offline'}`}
                      />
                    )}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Form Fields */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
            {Object.entries(fields).map(([fieldKey, fieldMeta]) => {
              const currentValue = context.editedValues[context.activeSection]?.[fieldKey] !== undefined
                ? context.editedValues[context.activeSection][fieldKey]
                : fieldMeta.value;
              const isSecret = fieldMeta.type === 'secret';
              const isReadOnly = fieldMeta.type === 'readonly';
              const isRevealed = context.revealedSecrets[`${context.activeSection}_${fieldKey}`];
              const sanitizedFieldLabel = (fieldMeta.label || '').replace(/groq/gi, 'Inference');

              return (
                <div key={fieldKey} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <label style={{ fontSize: 12, fontWeight: 500, color: 'var(--text-secondary)' }}>
                      {sanitizedFieldLabel}
                    </label>
                    {fieldMeta.is_overridden && (
                      <Chip variant="status" status="warning" label="Overridden" />
                    )}
                  </div>

                  {fieldMeta.type === 'bool' ? (
                    <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', marginTop: 4 }}>
                      <input
                        type="checkbox"
                        checked={Boolean(currentValue)}
                        onChange={e => handleFieldChange(context.activeSection, fieldKey, e.target.checked)}
                        style={{ accentColor: 'var(--accent)' }}
                      />
                      <span style={{ fontSize: 12, color: 'var(--text-primary)' }}>Enabled</span>
                    </label>
                  ) : fieldMeta.min !== undefined && fieldMeta.max !== undefined && (fieldMeta.type === 'float' || fieldMeta.type === 'int') ? (
                    <div style={{ background: 'var(--bg-surface-2)', padding: '8px 10px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4, fontSize: 11 }}>
                        <span style={{ color: 'var(--text-muted)' }}>Min {fieldMeta.min} · Max {fieldMeta.max}</span>
                        <span style={{ color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontWeight: 600 }}>{currentValue}</span>
                      </div>
                      <input
                        type="range"
                        min={fieldMeta.min}
                        max={fieldMeta.max}
                        step={fieldMeta.step || 1}
                        value={currentValue ?? fieldMeta.min}
                        onChange={e => handleFieldChange(context.activeSection, fieldKey, fieldMeta.type === 'int' ? Number(e.target.value) : parseFloat(e.target.value))}
                        style={{ width: '100%', accentColor: 'var(--accent)' }}
                      />
                    </div>
                  ) : (
                    <div style={{ position: 'relative' }}>
                      <input
                        type={isSecret && !isRevealed ? 'password' : 'text'}
                        readOnly={isReadOnly}
                        value={currentValue ?? ''}
                        onChange={e => handleFieldChange(context.activeSection, fieldKey, e.target.value)}
                        style={{
                          width: '100%',
                          boxSizing: 'border-box',
                          padding: '7px 10px',
                          paddingRight: isSecret ? 34 : 10,
                          borderRadius: 'var(--radius-sm)',
                          background: isReadOnly ? 'var(--bg-app)' : 'var(--bg-surface-2)',
                          border: isReadOnly ? '1px dashed var(--border)' : '1px solid var(--border-strong)',
                          color: isReadOnly ? 'var(--text-muted)' : 'var(--text-primary)',
                          fontSize: 12,
                          fontFamily: isSecret || fieldKey.includes('url') || fieldKey.includes('model') ? 'var(--font-mono)' : 'inherit',
                          outline: 'none'
                        }}
                      />
                      {isSecret && (
                        <button
                          type="button"
                          onClick={() => toggleRevealSecret(`${context.activeSection}_${fieldKey}`)}
                          style={{
                            position: 'absolute',
                            right: 8,
                            top: 8,
                            background: 'none',
                            border: 'none',
                            color: 'var(--text-muted)',
                            cursor: 'pointer'
                          }}
                          title={isRevealed ? 'Hide secret' : 'Show secret'}
                        >
                          {isRevealed ? <FiEyeOff size={14} /> : <FiEye size={14} />}
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* System Hardware & Resource Telemetry */}
      {context.systemInfo && (
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: 16
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
            <FiHardDrive size={14} style={{ color: 'var(--accent)' }} />
            <h3 style={{ fontSize: 11, fontWeight: 600, margin: 0, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--text-muted)' }}>
              Host Hardware & Runtime Telemetry
            </h3>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16 }}>
            <div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>CPU UTILIZATION</div>
              <div style={{ fontSize: 18, fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: 2 }}>
                {context.systemInfo.cpu_percent}%
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                {context.systemInfo.cpu_count} logical cores
              </div>
            </div>

            <div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>SYSTEM RAM</div>
              <div style={{ fontSize: 18, fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: 2 }}>
                {context.systemInfo.memory?.used_gb} / {context.systemInfo.memory?.total_gb} GB
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                {context.systemInfo.memory?.percent}% consumed
              </div>
            </div>

            <div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>DISK STORAGE</div>
              <div style={{ fontSize: 18, fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: 2 }}>
                {context.systemInfo.disk?.free_gb} GB free
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                {context.systemInfo.disk?.total_gb} GB total
              </div>
            </div>

            <div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>ENVIRONMENT RUNTIME</div>
              <div style={{ fontSize: 18, fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: 2 }}>
                Python {context.systemInfo.python_version}
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', textTransform: 'capitalize' }}>
                OS: {context.systemInfo.os}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
