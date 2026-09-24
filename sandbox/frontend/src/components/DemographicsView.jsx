import React from 'react';
import {
  Users,
  Globe,
  Briefcase,
  Languages,
  ShieldCheck,
  Calendar,
  PieChart,
  BarChart2,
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
      <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-8 text-center text-slate-400">
        <Users className="w-8 h-8 text-cyan-400 mx-auto mb-3 animate-spin" />
        <p className="font-semibold text-slate-200">Profiling audience demographics...</p>
        <p className="text-xs text-slate-500 mt-1">Extracting age cohorts, geographic markers, and linguistic distributions.</p>
      </div>
    );
  }

  const {
    total_authors_analyzed = 0,
    age_distribution = {},
    geographic_distribution = {},
    language_distribution = {},
    professional_interests = {},
  } = demographics;

  if (total_authors_analyzed === 0 && Object.keys(age_distribution).length === 0) {
    return (
      <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-8 text-center text-slate-400">
        <Users className="w-8 h-8 text-slate-500 mx-auto mb-3" />
        <p className="font-semibold text-slate-300">No author profiles cataloged for this investigation</p>
        <p className="text-xs text-slate-500 mt-1">Run a Deep Scrape or search query to ingest user handles and bio signals.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Banner / Privacy & Anonymity Header */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4 shadow-xl backdrop-blur-md">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-400">
            <Users className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-slate-100 flex items-center gap-2">
              Audience Demographic & Geographic Intelligence
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Inferred from public handles, biographies, location gazetteers, and linguistic markers
            </p>
          </div>
        </div>

        {/* k-Anonymity Compliance Badge */}
        <div className="flex items-center gap-3">
          <div className="bg-slate-950 border border-slate-800 px-3.5 py-1.5 rounded-lg text-right">
            <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider block">Audience Cohort</span>
            <span className="text-base font-extrabold text-cyan-400 font-mono">{total_authors_analyzed.toLocaleString()} authors</span>
          </div>
          <div className="bg-emerald-950/40 border border-emerald-500/30 px-3.5 py-1.5 rounded-lg flex items-center gap-2">
            <Lock className="w-4 h-4 text-emerald-400" />
            <div className="text-left">
              <span className="text-[10px] uppercase font-bold text-emerald-400 tracking-wider block">k-Anonymity Protected</span>
              <span className="text-xs text-emerald-200/80 font-mono">Aggregated Cohorts</span>
            </div>
          </div>
        </div>
      </div>

      {/* Grid: 4 Core Dimension Panels */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        
        {/* 1. Age Bracket Distribution */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 shadow-lg">
          <div className="flex items-center justify-between mb-4 pb-2 border-b border-slate-800/80">
            <div className="flex items-center gap-2 text-slate-200 font-bold">
              <Calendar className="w-4 h-4 text-amber-400" />
              <span>Age Bracket Cohorts</span>
            </div>
            <span className="text-xs text-slate-500 font-mono">Heuristic Inferred</span>
          </div>

          <div className="space-y-3">
            {Object.entries(age_distribution).map(([bracket, pct]) => (
              <div key={bracket} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-300 font-mono">{bracket} years</span>
                  <span className="font-bold text-amber-400 font-mono">{pct}%</span>
                </div>
                <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden border border-slate-800/60">
                  <div
                    className="bg-gradient-to-r from-amber-500 to-amber-400 h-full rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, pct)}%` }}
                  />
                </div>
              </div>
            ))}
            {Object.keys(age_distribution).length === 0 && (
              <p className="text-xs text-slate-500 italic py-2">Insufficient age indicators in current sample.</p>
            )}
          </div>
        </div>

        {/* 2. Geographic Distribution */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 shadow-lg">
          <div className="flex items-center justify-between mb-4 pb-2 border-b border-slate-800/80">
            <div className="flex items-center gap-2 text-slate-200 font-bold">
              <Globe className="w-4 h-4 text-cyan-400" />
              <span>Geographic Distribution</span>
            </div>
            <span className="text-xs text-slate-500 font-mono">Gazetteer Matched</span>
          </div>

          <div className="space-y-3">
            {Object.entries(geographic_distribution).map(([country, pct]) => (
              <div key={country} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-300 flex items-center gap-1.5">
                    <span className="text-sm">{COUNTRY_FLAGS[country] || '🌐'}</span>
                    {country}
                  </span>
                  <span className="font-bold text-cyan-400 font-mono">{pct}%</span>
                </div>
                <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden border border-slate-800/60">
                  <div
                    className="bg-gradient-to-r from-cyan-600 to-cyan-400 h-full rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, pct)}%` }}
                  />
                </div>
              </div>
            ))}
            {Object.keys(geographic_distribution).length === 0 && (
              <p className="text-xs text-slate-500 italic py-2">No geographic markers resolved.</p>
            )}
          </div>
        </div>

        {/* 3. Language Breakdown */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 shadow-lg">
          <div className="flex items-center justify-between mb-4 pb-2 border-b border-slate-800/80">
            <div className="flex items-center gap-2 text-slate-200 font-bold">
              <Languages className="w-4 h-4 text-emerald-400" />
              <span>Linguistic Breakdown</span>
            </div>
            <span className="text-xs text-slate-500 font-mono">Script & LangDetect</span>
          </div>

          <div className="flex flex-wrap gap-2.5 pt-1">
            {Object.entries(language_distribution).map(([code, pct]) => (
              <div
                key={code}
                className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 flex items-center gap-2.5 shadow-sm"
              >
                <div className="w-2 h-2 rounded-full bg-emerald-400" />
                <span className="text-xs font-semibold text-slate-200">
                  {LANGUAGE_NAMES[code] || code.toUpperCase()}
                </span>
                <span className="text-xs font-mono font-bold text-emerald-400 bg-emerald-950/60 px-1.5 py-0.5 rounded border border-emerald-500/20">
                  {pct}%
                </span>
              </div>
            ))}
            {Object.keys(language_distribution).length === 0 && (
              <p className="text-xs text-slate-500 italic py-2">No distinct languages classified.</p>
            )}
          </div>
        </div>

        {/* 4. Professional Interest Verticals */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 shadow-lg">
          <div className="flex items-center justify-between mb-4 pb-2 border-b border-slate-800/80">
            <div className="flex items-center gap-2 text-slate-200 font-bold">
              <Briefcase className="w-4 h-4 text-purple-400" />
              <span>Professional Interest Verticals</span>
            </div>
            <span className="text-xs text-slate-500 font-mono">Semantic Affinity</span>
          </div>

          <div className="space-y-3">
            {Object.entries(professional_interests).map(([vertical, pct]) => (
              <div key={vertical} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-300 font-mono">{vertical}</span>
                  <span className="font-bold text-purple-400 font-mono">{pct}%</span>
                </div>
                <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden border border-slate-800/60">
                  <div
                    className="bg-gradient-to-r from-purple-600 to-purple-400 h-full rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, pct)}%` }}
                  />
                </div>
              </div>
            ))}
            {Object.keys(professional_interests).length === 0 && (
              <p className="text-xs text-slate-500 italic py-2">No professional verticals mapped.</p>
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
