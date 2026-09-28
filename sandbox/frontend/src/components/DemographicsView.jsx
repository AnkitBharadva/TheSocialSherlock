import React from 'react';
import {
  Users,
  Globe,
  Briefcase,
  Languages,
  Calendar,
  Lock,
} from 'lucide-react';

const COUNTRY_FLAGS = {
  'India': '🇮🇳',
  'United States': '🇺🇸',
  'United Kingdom': '🇬🇧',
  'Pakistan': '🇵🇰',
  'Canada': '🇨🇦',
  'Australia': '🇦🇺',
  'Germany': '🇩🇪',
  'UAE': '🇦🇪',
  'Japan': '🇯🇵',
  'Brazil': '🇧🇷',
  'France': '🇫🇷',
  'Nigeria': '🇳🇬',
  'Indonesia': '🇮🇩',
  'Russia': '🇷🇺',
  'Global / Unspecified': '🌐',
};

const LANGUAGE_NAMES = {
  'en': 'English (EN)',
  'hi': 'Hindi (HI)',
  'ur': 'Urdu (UR)',
  'es': 'Spanish (ES)',
  'fr': 'French (FR)',
  'de': 'German (DE)',
  'ru': 'Russian (RU)',
  'ar': 'Arabic (AR)',
  'zh': 'Chinese (ZH)',
  'ja': 'Japanese (JA)',
};

export default function DemographicsView({ demographics = {}, loading = false }) {
  if (loading) {
    return (
      <div 
        style={{
          background: 'rgba(17, 22, 29, 0.85)',
          border: '1px solid #242c36',
          borderRadius: '12px',
          padding: '48px 24px',
          textAlign: 'center',
          backdropFilter: 'blur(8px)',
        }}
      >
        <Users size={36} className="spin" style={{ color: '#00e5ff', margin: '0 auto 16px', display: 'block' }} />
        <h4 style={{ color: '#f1f5f9', fontWeight: 800, fontSize: '15px', margin: '0 0 6px 0', fontFamily: 'var(--font-mono)' }}>
          PROFILING AUDIENCE DEMOGRAPHICS...
        </h4>
        <p style={{ color: '#64748b', fontSize: '12px', margin: 0, fontFamily: 'var(--font-mono)' }}>
          Extracting age cohorts, geographic markers, and linguistic distributions.
        </p>
      </div>
    );
  }

  const {
    total_authors_analyzed = 0,
    age_distribution = {},
    geographic_distribution = {},
    language_distribution = {},
    professional_interests = {},
  } = (demographics && typeof demographics === 'object') ? demographics : {};

  if (total_authors_analyzed === 0 && Object.keys(age_distribution).length === 0) {
    return (
      <div 
        style={{
          background: 'rgba(17, 22, 29, 0.85)',
          border: '1px solid #242c36',
          borderRadius: '12px',
          padding: '40px 24px',
          textAlign: 'center',
          backdropFilter: 'blur(8px)',
        }}
      >
        <Users size={36} style={{ color: '#64748b', margin: '0 auto 12px', opacity: 0.8 }} />
        <h4 style={{ color: '#f1f5f9', fontWeight: 800, fontSize: '15px', margin: '0 0 6px 0', fontFamily: 'var(--font-mono)' }}>
          NO AUTHOR PROFILES CATALOGED FOR THIS INVESTIGATION
        </h4>
        <p style={{ color: '#64748b', fontSize: '12px', margin: 0, fontFamily: 'var(--font-mono)' }}>
          Run an Investigation or Osam ScrapeFleet job to ingest user handles, bios, and linguistic markers.
        </p>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Top Banner / Privacy & Anonymity Header */}
      <div 
        style={{
          background: 'rgba(17, 22, 29, 0.95)',
          border: '1px solid #242c36',
          borderRadius: '12px',
          padding: '20px',
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '16px',
          boxShadow: '0 8px 32px rgba(0, 0, 0, 0.45)',
          backdropFilter: 'blur(12px)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div 
            style={{
              padding: '10px',
              borderRadius: '8px',
              backgroundColor: 'rgba(0, 229, 255, 0.12)',
              border: '1px solid rgba(0, 229, 255, 0.35)',
              color: '#00e5ff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Users size={22} />
          </div>
          <div>
            <h3 style={{ margin: 0, fontSize: '16px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
              AUDIENCE DEMOGRAPHIC & GEOGRAPHIC INTELLIGENCE
            </h3>
            <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
              Inferred from public author handles, bios, location gazetteers, and linguistic markers
            </p>
          </div>
        </div>

        {/* k-Anonymity Compliance Badge */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div 
            style={{
              backgroundColor: '#090d13',
              border: '1px solid #242c36',
              padding: '8px 14px',
              borderRadius: '8px',
              textAlign: 'right',
            }}
          >
            <span style={{ fontSize: '10px', textTransform: 'uppercase', fontWeight: 700, color: '#64748b', letterSpacing: '0.05em', display: 'block' }}>
              Audience Cohort
            </span>
            <span style={{ fontSize: '16px', fontWeight: 800, color: '#00e5ff', fontFamily: 'var(--font-mono)' }}>
              {total_authors_analyzed.toLocaleString()} authors
            </span>
          </div>
          <div 
            style={{
              backgroundColor: 'rgba(6, 78, 59, 0.3)',
              border: '1px solid rgba(16, 185, 129, 0.35)',
              padding: '8px 14px',
              borderRadius: '8px',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
            }}
          >
            <Lock size={16} style={{ color: '#34d399' }} />
            <div>
              <span style={{ fontSize: '10px', textTransform: 'uppercase', fontWeight: 800, color: '#34d399', letterSpacing: '0.05em', display: 'block' }}>
                k-Anonymity Protected
              </span>
              <span style={{ fontSize: '11px', color: '#a7f3d0', fontFamily: 'var(--font-mono)' }}>
                Aggregated Cohorts (N ≥ 5)
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Grid: 4 Core Dimension Panels */}
      <div 
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))',
          gap: '20px',
        }}
      >
        {/* 1. Age Bracket Distribution */}
        <div 
          style={{
            background: 'rgba(17, 22, 29, 0.9)',
            border: '1px solid #242c36',
            borderRadius: '12px',
            padding: '20px',
            boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
          }}
        >
          <div 
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '16px',
              paddingBottom: '10px',
              borderBottom: '1px solid #1e2632',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#f1f5f9', fontWeight: 800, fontSize: '14px', fontFamily: 'var(--font-mono)' }}>
              <Calendar size={16} style={{ color: '#f59e0b' }} />
              <span>AGE BRACKET COHORTS</span>
            </div>
            <span style={{ fontSize: '10px', color: '#64748b', fontFamily: 'var(--font-mono)', fontWeight: 700 }}>
              HEURISTIC INFERRED
            </span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {Object.entries(age_distribution).map(([bracket, pct]) => (
              <div key={bracket}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11px', marginBottom: '4px' }}>
                  <span style={{ fontWeight: 700, color: '#cbd5e1', fontFamily: 'var(--font-mono)' }}>{bracket} years</span>
                  <span style={{ fontWeight: 800, color: '#f59e0b', fontFamily: 'var(--font-mono)' }}>{pct}%</span>
                </div>
                <div style={{ width: '100%', backgroundColor: '#090d13', borderRadius: '999px', height: '7px', overflow: 'hidden', border: '1px solid #1e2632' }}>
                  <div
                    style={{
                      background: 'linear-gradient(90deg, #d97706, #fbbf24)',
                      height: '100%',
                      borderRadius: '999px',
                      width: `${Math.min(100, pct)}%`,
                      transition: 'width 0.4s ease',
                    }}
                  />
                </div>
              </div>
            ))}
            {Object.keys(age_distribution).length === 0 && (
              <p style={{ fontSize: '12px', color: '#64748b', fontStyle: 'italic', margin: '8px 0' }}>
                Insufficient age indicators in current sample.
              </p>
            )}
          </div>
        </div>

        {/* 2. Geographic Distribution */}
        <div 
          style={{
            background: 'rgba(17, 22, 29, 0.9)',
            border: '1px solid #242c36',
            borderRadius: '12px',
            padding: '20px',
            boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
          }}
        >
          <div 
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '16px',
              paddingBottom: '10px',
              borderBottom: '1px solid #1e2632',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#f1f5f9', fontWeight: 800, fontSize: '14px', fontFamily: 'var(--font-mono)' }}>
              <Globe size={16} style={{ color: '#00e5ff' }} />
              <span>GEOGRAPHIC DISTRIBUTION</span>
            </div>
            <span style={{ fontSize: '10px', color: '#64748b', fontFamily: 'var(--font-mono)', fontWeight: 700 }}>
              GAZETTEER MATCHED
            </span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {Object.entries(geographic_distribution).map(([country, pct]) => (
              <div key={country}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11px', marginBottom: '4px' }}>
                  <span style={{ fontWeight: 700, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <span style={{ fontSize: '13px' }}>{COUNTRY_FLAGS[country] || '🌐'}</span>
                    <span>{country}</span>
                  </span>
                  <span style={{ fontWeight: 800, color: '#00e5ff', fontFamily: 'var(--font-mono)' }}>{pct}%</span>
                </div>
                <div style={{ width: '100%', backgroundColor: '#090d13', borderRadius: '999px', height: '7px', overflow: 'hidden', border: '1px solid #1e2632' }}>
                  <div
                    style={{
                      background: 'linear-gradient(90deg, #0284c7, #38bdf8)',
                      height: '100%',
                      borderRadius: '999px',
                      width: `${Math.min(100, pct)}%`,
                      transition: 'width 0.4s ease',
                    }}
                  />
                </div>
              </div>
            ))}
            {Object.keys(geographic_distribution).length === 0 && (
              <p style={{ fontSize: '12px', color: '#64748b', fontStyle: 'italic', margin: '8px 0' }}>
                No geographic markers resolved.
              </p>
            )}
          </div>
        </div>

        {/* 3. Language Breakdown */}
        <div 
          style={{
            background: 'rgba(17, 22, 29, 0.9)',
            border: '1px solid #242c36',
            borderRadius: '12px',
            padding: '20px',
            boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
          }}
        >
          <div 
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '16px',
              paddingBottom: '10px',
              borderBottom: '1px solid #1e2632',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#f1f5f9', fontWeight: 800, fontSize: '14px', fontFamily: 'var(--font-mono)' }}>
              <Languages size={16} style={{ color: '#10b981' }} />
              <span>LINGUISTIC BREAKDOWN</span>
            </div>
            <span style={{ fontSize: '10px', color: '#64748b', fontFamily: 'var(--font-mono)', fontWeight: 700 }}>
              SCRIPT & LANGDETECT
            </span>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px' }}>
            {Object.entries(language_distribution).map(([code, pct]) => (
              <div
                key={code}
                style={{
                  backgroundColor: '#090d13',
                  border: '1px solid #242c36',
                  borderRadius: '8px',
                  padding: '8px 12px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                  boxShadow: '0 2px 6px rgba(0,0,0,0.2)',
                }}
              >
                <div style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#10b981' }} />
                <span style={{ fontSize: '11px', fontWeight: 700, color: '#f1f5f9' }}>
                  {LANGUAGE_NAMES[code] || code.toUpperCase()}
                </span>
                <span 
                  style={{ 
                    fontSize: '11px', 
                    fontFamily: 'var(--font-mono)', 
                    fontWeight: 800, 
                    color: '#34d399', 
                    backgroundColor: 'rgba(6, 78, 59, 0.4)', 
                    padding: '2px 6px', 
                    borderRadius: '4px',
                    border: '1px solid rgba(16, 185, 129, 0.3)',
                  }}
                >
                  {pct}%
                </span>
              </div>
            ))}
            {Object.keys(language_distribution).length === 0 && (
              <p style={{ fontSize: '12px', color: '#64748b', fontStyle: 'italic', margin: '8px 0' }}>
                No distinct languages classified.
              </p>
            )}
          </div>
        </div>

        {/* 4. Professional Interest Verticals */}
        <div 
          style={{
            background: 'rgba(17, 22, 29, 0.9)',
            border: '1px solid #242c36',
            borderRadius: '12px',
            padding: '20px',
            boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
          }}
        >
          <div 
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '16px',
              paddingBottom: '10px',
              borderBottom: '1px solid #1e2632',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#f1f5f9', fontWeight: 800, fontSize: '14px', fontFamily: 'var(--font-mono)' }}>
              <Briefcase size={16} style={{ color: '#a855f7' }} />
              <span>PROFESSIONAL INTEREST VERTICALS</span>
            </div>
            <span style={{ fontSize: '10px', color: '#64748b', fontFamily: 'var(--font-mono)', fontWeight: 700 }}>
              SEMANTIC AFFINITY
            </span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {Object.entries(professional_interests).map(([vertical, pct]) => (
              <div key={vertical}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11px', marginBottom: '4px' }}>
                  <span style={{ fontWeight: 700, color: '#cbd5e1', fontFamily: 'var(--font-mono)' }}>{vertical}</span>
                  <span style={{ fontWeight: 800, color: '#c084fc', fontFamily: 'var(--font-mono)' }}>{pct}%</span>
                </div>
                <div style={{ width: '100%', backgroundColor: '#090d13', borderRadius: '999px', height: '7px', overflow: 'hidden', border: '1px solid #1e2632' }}>
                  <div
                    style={{
                      background: 'linear-gradient(90deg, #9333ea, #c084fc)',
                      height: '100%',
                      borderRadius: '999px',
                      width: `${Math.min(100, pct)}%`,
                      transition: 'width 0.4s ease',
                    }}
                  />
                </div>
              </div>
            ))}
            {Object.keys(professional_interests).length === 0 && (
              <p style={{ fontSize: '12px', color: '#64748b', fontStyle: 'italic', margin: '8px 0' }}>
                No professional verticals mapped.
              </p>
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
