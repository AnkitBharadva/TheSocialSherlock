import React, { useState, useEffect } from 'react';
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

const SECTION_ICONS = {
  llm: <FiCpu size={16} />,
  groq: <FiZap size={16} />,
  database: <FiDatabase size={16} />,
  scheduler: <FiClock size={16} />,
  trends: <FiTrendingUp size={16} />,
  crawler: <FiGlobe size={16} />,
  credentials: <FiKey size={16} />,
  fleet: <FiRadio size={16} />,
};

export default function ConfigurationPanel() {
  const [configData, setConfigData] = useState(null);
  const [activeSection, setActiveSection] = useState('llm');
  const [editedValues, setEditedValues] = useState({});
  const [revealedSecrets, setRevealedSecrets] = useState({});
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(null);
  const [errorMsg, setErrorMsg] = useState(null);

  // Connection Test States
  const [testingService, setTestingService] = useState({});
  const [testResults, setTestResults] = useState({});

  // System Resource Telemetry
  const [systemInfo, setSystemInfo] = useState(null);

  const loadConfig = async () => {
    try {
      const data = await api.getConfig();
      setConfigData(data);
      // Initialize edit buffers
      const initialEdits = {};
      Object.entries(data).forEach(([secId, sec]) => {
        initialEdits[secId] = {};
        Object.entries(sec.fields).forEach(([fKey, fMeta]) => {
          initialEdits[secId][fKey] = fMeta.value;
        });
      });
      setEditedValues(initialEdits);
    } catch (err) {
      setErrorMsg(`Failed to load configuration: ${err.message}`);
    }
  };

  const loadSystemInfo = async () => {
    try {
      const info = await api.getSystemInfo();
      setSystemInfo(info);
    } catch {}
  };

  useEffect(() => {
    loadConfig();
    loadSystemInfo();
    const timer = setInterval(loadSystemInfo, 8000);
    return () => clearInterval(timer);
  }, []);

  const handleFieldChange = (sectionId, fieldKey, val) => {
    setEditedValues(prev => ({
      ...prev,
      [sectionId]: {
        ...prev[sectionId],
        [fieldKey]: val
      }
    }));
  };

  const toggleRevealSecret = (key) => {
    setRevealedSecrets(prev => ({ ...prev, [key]: !prev[key] }));
  };

  const handleSaveSection = async (sectionId) => {
    setSaving(true);
    setErrorMsg(null);
    setSaveSuccess(null);
    try {
      const sectionEdits = editedValues[sectionId] || {};
      const res = await api.updateConfig(sectionId, sectionEdits);
      setSaveSuccess(`Section "${configData[sectionId]?.label}" saved and applied.`);
      await loadConfig();
      setTimeout(() => setSaveSuccess(null), 4000);
    } catch (err) {
      setErrorMsg(`Save failed: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleResetSection = async (sectionId) => {
    if (!window.confirm(`Reset "${configData[sectionId]?.label}" to default environment values?`)) return;
    try {
      await api.resetConfig(sectionId);
      await loadConfig();
      setSaveSuccess(`Reset "${configData[sectionId]?.label}" to .env defaults.`);
      setTimeout(() => setSaveSuccess(null), 3000);
    } catch (err) {
      setErrorMsg(`Reset failed: ${err.message}`);
    }
  };

  const handleTestService = async (serviceName) => {
    setTestingService(prev => ({ ...prev, [serviceName]: true }));
    try {
      const res = await api.testConnection(serviceName);
      setTestResults(prev => ({ ...prev, [serviceName]: res }));
    } catch (err) {
      setTestResults(prev => ({ ...prev, [serviceName]: { status: 'error', error: err.message } }));
    } finally {
      setTestingService(prev => ({ ...prev, [serviceName]: false }));
    }
  };

  const handleRestartScheduler = async () => {
    try {
      const res = await api.restartScheduler();
      alert(`Scheduler restarted with ${res.crawl_interval_min}m crawl interval.`);
    } catch (err) {
      alert(`Restart failed: ${err.message}`);
    }
  };

  if (!configData) {
    return (
      <div style={{ padding: 40, textAlign: 'center', color: '#94a3b8' }}>
        <FiRefreshCw className="spin" size={28} style={{ marginBottom: 12 }} />
        <div>Loading system configuration matrix...</div>
      </div>
    );
  }

  const currentSection = configData[activeSection];
  const fields = currentSection?.fields || {};

  return (
    <div style={{ padding: '24px 32px', color: '#f8fafc', maxWidth: 1600, margin: '0 auto' }}>
      {/* Top Banner */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiSettings color="#38bdf8" /> Unified System Configuration Control
          </h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Expose and dynamically configure every model, threshold, API secret, and scheduler cadence in real time without restart.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10 }}>
          {activeSection === 'scheduler' && (
            <button
              onClick={handleRestartScheduler}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                padding: '8px 14px',
                borderRadius: 8,
                background: 'rgba(56, 189, 248, 0.15)',
                border: '1px solid rgba(56, 189, 248, 0.3)',
                color: '#38bdf8',
                fontWeight: 600,
                fontSize: 13,
                cursor: 'pointer'
              }}
            >
              <FiRefreshCw size={13} /> Restart Scheduler Now
            </button>
          )}

          <button
            onClick={() => handleResetSection(activeSection)}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '8px 14px',
              borderRadius: 8,
              background: 'rgba(255,255,255,0.04)',
              border: '1px solid rgba(255,255,255,0.1)',
              color: '#cbd5e1',
              fontWeight: 600,
              fontSize: 13,
              cursor: 'pointer'
            }}
          >
            <FiRotateCcw size={13} /> Reset to Defaults
          </button>

          <button
            onClick={() => handleSaveSection(activeSection)}
            disabled={saving}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '8px 20px',
              borderRadius: 8,
              background: 'linear-gradient(135deg, #1f6cc6, #38bdf8)',
              border: 'none',
              color: '#fff',
              fontWeight: 700,
              fontSize: 13,
              cursor: saving ? 'not-allowed' : 'pointer',
              boxShadow: '0 4px 14px rgba(31, 108, 198, 0.4)'
            }}
          >
            <FiSave size={14} />
            <span>{saving ? 'Saving...' : 'Save & Apply'}</span>
          </button>
        </div>
      </div>

      {/* Notifications */}
      {saveSuccess && (
        <div style={{
          padding: '10px 16px',
          borderRadius: 8,
          background: 'rgba(16, 185, 129, 0.15)',
          border: '1px solid rgba(16, 185, 129, 0.3)',
          color: '#10b981',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          fontSize: 13
        }}>
          <FiCheckCircle size={15} />
          <span>{saveSuccess}</span>
        </div>
      )}

      {errorMsg && (
        <div style={{
          padding: '10px 16px',
          borderRadius: 8,
          background: 'rgba(239, 68, 68, 0.15)',
          border: '1px solid rgba(239, 68, 68, 0.3)',
          color: '#ef4444',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          fontSize: 13
        }}>
          <FiAlertTriangle size={15} />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Main Two-Column Layout */}
      <div style={{ display: 'grid', gridTemplateColumns: '260px 1fr', gap: 24, marginBottom: 24 }}>
        {/* Left Section Navigation Tabs */}
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 12,
          padding: 12,
          height: 'fit-content'
        }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: '#64748b', textTransform: 'uppercase', padding: '6px 12px 10px' }}>
            Configuration Matrix
          </div>
          {Object.entries(configData).map(([secId, sec]) => {
            const isAct = activeSection === secId;
            return (
              <button
                key={secId}
                onClick={() => setActiveSection(secId)}
                style={{
                  width: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  padding: '10px 14px',
                  borderRadius: 8,
                  border: 'none',
                  background: isAct ? 'rgba(56, 189, 248, 0.15)' : 'transparent',
                  color: isAct ? '#38bdf8' : '#94a3b8',
                  fontWeight: isAct ? 700 : 500,
                  fontSize: 13,
                  cursor: 'pointer',
                  textAlign: 'left',
                  transition: 'all 0.15s',
                  marginBottom: 2
                }}
              >
                <span>{SECTION_ICONS[secId] || <FiSettings size={15} />}</span>
                <span>{sec.label}</span>
              </button>
            );
          })}
        </div>

        {/* Right Active Section Form */}
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 12,
          padding: 24
        }}>
          {/* Section Header */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 20, paddingBottom: 16, borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
            <div>
              <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800, display: 'flex', alignItems: 'center', gap: 8 }}>
                {SECTION_ICONS[activeSection]} {currentSection?.label}
              </h2>
              {currentSection?.description && (
                <p style={{ margin: '6px 0 0', color: '#94a3b8', fontSize: 13 }}>
                  {currentSection.description}
                </p>
              )}
            </div>

            {/* Test Connection Button if section is a testable service */}
            {['llm', 'groq', 'database', 'fleet'].includes(activeSection) && (
              <div>
                <button
                  type="button"
                  onClick={() => handleTestService(activeSection === 'database' ? 'postgresql' : activeSection)}
                  disabled={testingService[activeSection]}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6,
                    padding: '7px 12px',
                    borderRadius: 6,
                    background: 'rgba(56, 189, 248, 0.1)',
                    border: '1px solid rgba(56, 189, 248, 0.3)',
                    color: '#38bdf8',
                    fontSize: 12,
                    fontWeight: 600,
                    cursor: testingService[activeSection] ? 'not-allowed' : 'pointer'
                  }}
                >
                  <FiActivity size={13} className={testingService[activeSection] ? 'spin' : ''} />
                  <span>{testingService[activeSection] ? 'Testing Connection...' : 'Test Connection'}</span>
                </button>

                {testResults[activeSection === 'database' ? 'postgresql' : activeSection] && (
                  <div style={{
                    marginTop: 6,
                    fontSize: 11,
                    textAlign: 'right',
                    color: testResults[activeSection === 'database' ? 'postgresql' : activeSection].status === 'connected' ? '#10b981' : '#ef4444'
                  }}>
                    {testResults[activeSection === 'database' ? 'postgresql' : activeSection].status === 'connected'
                      ? `✓ Connected (${testResults[activeSection === 'database' ? 'postgresql' : activeSection].latency_ms || 0}ms)`
                      : `✗ Error: ${testResults[activeSection === 'database' ? 'postgresql' : activeSection].detail || 'Offline'}`}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Form Fields */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 20 }}>
            {Object.entries(fields).map(([fieldKey, fieldMeta]) => {
              const currentValue = editedValues[activeSection]?.[fieldKey] !== undefined
                ? editedValues[activeSection][fieldKey]
                : fieldMeta.value;
              const isSecret = fieldMeta.type === 'secret';
              const isReadOnly = fieldMeta.type === 'readonly';
              const isRevealed = revealedSecrets[`${activeSection}_${fieldKey}`];

              return (
                <div key={fieldKey} style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                    <label style={{ fontSize: 13, fontWeight: 600, color: '#e2e8f0' }}>
                      {fieldMeta.label}
                    </label>
                    {fieldMeta.is_overridden && (
                      <span style={{ fontSize: 10, color: '#f59e0b', background: 'rgba(245, 158, 11, 0.1)', padding: '2px 6px', borderRadius: 4 }}>
                        OVERRIDDEN
                      </span>
                    )}
                  </div>

                  {fieldMeta.type === 'bool' ? (
                    <label style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer', marginTop: 4 }}>
                      <input
                        type="checkbox"
                        checked={Boolean(currentValue)}
                        onChange={e => handleFieldChange(activeSection, fieldKey, e.target.checked)}
                      />
                      <span style={{ fontSize: 13, color: '#cbd5e1' }}>Enabled</span>
                    </label>
                  ) : fieldMeta.min !== undefined && fieldMeta.max !== undefined && (fieldMeta.type === 'float' || fieldMeta.type === 'int') ? (
                    <div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                        <span style={{ fontSize: 11, color: '#94a3b8' }}>Range: {fieldMeta.min} — {fieldMeta.max}</span>
                        <strong style={{ fontSize: 13, color: '#38bdf8' }}>{currentValue}</strong>
                      </div>
                      <input
                        type="range"
                        min={fieldMeta.min}
                        max={fieldMeta.max}
                        step={fieldMeta.step || 1}
                        value={currentValue ?? fieldMeta.min}
                        onChange={e => handleFieldChange(activeSection, fieldKey, fieldMeta.type === 'int' ? Number(e.target.value) : parseFloat(e.target.value))}
                        style={{ width: '100%' }}
                      />
                    </div>
                  ) : (
                    <div style={{ position: 'relative' }}>
                      <input
                        type={isSecret && !isRevealed ? 'password' : 'text'}
                        readOnly={isReadOnly}
                        value={currentValue ?? ''}
                        onChange={e => handleFieldChange(activeSection, fieldKey, e.target.value)}
                        style={{
                          width: '100%',
                          boxSizing: 'border-box',
                          padding: '10px 12px',
                          paddingRight: isSecret ? 36 : 12,
                          borderRadius: 8,
                          background: isReadOnly ? 'rgba(0,0,0,0.3)' : 'rgba(10, 14, 26, 0.8)',
                          border: isReadOnly ? '1px dashed rgba(255,255,255,0.1)' : '1px solid rgba(255,255,255,0.1)',
                          color: isReadOnly ? '#94a3b8' : '#fff',
                          fontSize: 13,
                          fontFamily: isSecret ? 'monospace' : 'inherit'
                        }}
                      />
                      {isSecret && (
                        <button
                          type="button"
                          onClick={() => toggleRevealSecret(`${activeSection}_${fieldKey}`)}
                          style={{
                            position: 'absolute',
                            right: 8,
                            top: 10,
                            background: 'none',
                            border: 'none',
                            color: '#64748b',
                            cursor: 'pointer'
                          }}
                        >
                          {isRevealed ? <FiEyeOff size={15} /> : <FiEye size={15} />}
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

      {/* System Hardware & Resource Telemetry Card */}
      {systemInfo && (
        <div style={{
          background: 'rgba(15, 20, 34, 0.78)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: 12,
          padding: 20
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
            <FiHardDrive color="#38bdf8" />
            <h3 style={{ fontSize: 14, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Host Machine Hardware & Telemetry
            </h3>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16 }}>
            <div>
              <div style={{ fontSize: 11, color: '#64748b', fontWeight: 600 }}>CPU UTILIZATION</div>
              <div style={{ fontSize: 20, fontWeight: 800, color: '#38bdf8', marginTop: 2 }}>
                {systemInfo.cpu_percent}%
              </div>
              <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>
                {systemInfo.cpu_count} Logical Cores
              </div>
            </div>

            <div>
              <div style={{ fontSize: 11, color: '#64748b', fontWeight: 600 }}>SYSTEM RAM (MEMORY)</div>
              <div style={{ fontSize: 20, fontWeight: 800, color: '#10b981', marginTop: 2 }}>
                {systemInfo.memory?.used_gb} / {systemInfo.memory?.total_gb} GB
              </div>
              <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>
                {systemInfo.memory?.percent}% Consumed
              </div>
            </div>

            <div>
              <div style={{ fontSize: 11, color: '#64748b', fontWeight: 600 }}>PRIMARY DISK STORAGE</div>
              <div style={{ fontSize: 20, fontWeight: 800, color: '#f59e0b', marginTop: 2 }}>
                {systemInfo.disk?.free_gb} GB Free
              </div>
              <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>
                {systemInfo.disk?.total_gb} GB Total
              </div>
            </div>

            <div>
              <div style={{ fontSize: 11, color: '#64748b', fontWeight: 600 }}>ENVIRONMENT RUNTIME</div>
              <div style={{ fontSize: 20, fontWeight: 800, color: '#ec4899', marginTop: 2 }}>
                Python {systemInfo.python_version}
              </div>
              <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2, textTransform: 'capitalize' }}>
                OS: {systemInfo.os}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
