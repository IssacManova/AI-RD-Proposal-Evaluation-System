import { Link } from 'react-router-dom';
import Navbar from '../../components/layout/Navbar';
import {
  Brain, Upload, Search, Star, ShieldCheck, Users, BarChart2,
  ArrowRight, CheckCircle, Cpu, Database, Zap, BookOpen, FileText,
  ClipboardCheck, Sparkles, Globe, Crown,
} from 'lucide-react';

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-white">
      <Navbar />

      {/* ── Hero ─────────────────────────────────────────────────────────────── */}
      <section className="relative min-h-screen bg-hero-gradient overflow-hidden flex items-center">
        {/* Ambient orbs */}
        <div className="absolute inset-0 overflow-hidden pointer-events-none">
          <div className="absolute -top-40 -left-40 w-96 h-96 bg-primary-700/30 rounded-full blur-[120px]" />
          <div className="absolute top-1/2 right-0 w-80 h-80 bg-violet-700/20 rounded-full blur-[100px]" />
          <div className="absolute bottom-0 left-1/3 w-64 h-64 bg-primary-900/40 rounded-full blur-[80px]" />
        </div>

        {/* Grid pattern */}
        <div
          className="absolute inset-0 opacity-[0.04]"
          style={{ backgroundImage: 'radial-gradient(circle, #fff 1px, transparent 1px)', backgroundSize: '32px 32px' }}
        />

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-24 pb-20">
          <div className="grid lg:grid-cols-2 gap-16 items-center">
            {/* Left */}
            <div className="animate-slide-up">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-primary-500/20 border border-primary-500/30 text-primary-300 text-xs font-semibold mb-6">
                <Zap className="w-3 h-3" />
                Powered by Gemini AI, Sentence-BERT &amp; FAISS
              </div>
              <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold text-white leading-[1.1] mb-6">
                Smarter Research
                <span className="block text-gradient mt-1">Proposal Evaluation</span>
                <span className="block text-white">&amp; R&amp;D Discovery</span>
              </h1>
              <p className="text-lg text-white/60 leading-relaxed mb-8 max-w-lg">
                Upload, validate, and evaluate research proposals with multi-model Gemini AI, chunked FAISS
                similarity across OpenAlex &amp; arXiv white papers, and a shared R&amp;D Reference Library.
              </p>
              <div className="flex flex-wrap gap-3">
                <Link to="/register" className="btn-primary text-base px-6 py-3">
                  Get Started Free
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  to="/login"
                  className="glass px-6 py-3 rounded-xl text-sm font-semibold text-white hover:bg-white/20 transition-all duration-200 flex items-center gap-2"
                >
                  Sign In
                </Link>
              </div>
              <div className="flex flex-wrap items-center gap-5 mt-10">
                <Pill label="Human-in-the-Loop" />
                <Pill label="FAISS + OpenAlex/arXiv" />
                <Pill label="IEEE Validation" />
                <Pill label="4-Role RBAC" />
              </div>
            </div>

            {/* Right — abstract graphic */}
            <div className="hidden lg:flex justify-center animate-float">
              <div className="relative w-96 h-96">
                {/* Central orb */}
                <div className="absolute inset-0 m-auto w-48 h-48 bg-primary-600/30 rounded-full border border-primary-500/40 flex items-center justify-center">
                  <Brain className="w-20 h-20 text-primary-400 animate-pulse-slow" />
                </div>
                {/* Orbiting pills */}
                {[
                  { label: 'PDF Upload', icon: Upload, deg: 0 },
                  { label: 'AI Scoring', icon: Star, deg: 72 },
                  { label: 'FAISS Search', icon: Search, deg: 144 },
                  { label: 'R&D Library', icon: BookOpen, deg: 216 },
                  { label: 'Human Review', icon: Users, deg: 288 },
                ].map(({ label, icon: Icon, deg }) => {
                  const r = 160;
                  const rad = (deg - 90) * (Math.PI / 180);
                  const x = 192 + r * Math.cos(rad);
                  const y = 192 + r * Math.sin(rad);
                  return (
                    <div
                      key={label}
                      className="absolute -translate-x-1/2 -translate-y-1/2 glass px-3 py-2 rounded-xl flex items-center gap-2 whitespace-nowrap"
                      style={{ left: x, top: y }}
                    >
                      <Icon className="w-3.5 h-3.5 text-primary-300" />
                      <span className="text-xs font-medium text-white/80">{label}</span>
                    </div>
                  );
                })}
                {/* Orbit ring */}
                <svg className="absolute inset-0 w-full h-full opacity-20" viewBox="0 0 384 384">
                  <circle cx="192" cy="192" r="160" fill="none" stroke="#6366f1" strokeWidth="1" strokeDasharray="6 6" />
                </svg>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Features ─────────────────────────────────────────────────────────── */}
      <section id="features" className="py-24 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <span className="badge-indigo mb-3">Platform Features</span>
            <h2 className="text-3xl sm:text-4xl font-bold text-slate-900 mt-3">
              Everything you need to evaluate &amp; discover R&amp;D
            </h2>
            <p className="text-slate-500 mt-3 max-w-2xl mx-auto">
              End-to-end research proposal evaluation combined with FAISS vector search over merged OpenAlex,
              arXiv, and institutional white papers.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map((f) => <FeatureCard key={f.title} {...f} />)}
          </div>
        </div>
      </section>

      {/* ── Role-Based Portals ───────────────────────────────────────────────── */}
      <section className="py-20 bg-slate-50 border-y border-slate-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-14">
            <span className="badge-indigo mb-3">4 Role-Based Portals</span>
            <h2 className="text-3xl font-bold text-slate-900 mt-3">
              Tailored access for every stakeholder
            </h2>
            <p className="text-slate-500 mt-3 max-w-xl mx-auto">
              Dedicated dashboards and strict role-based access controls for Researchers, Reviewers, Common Users, and Admins.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {roleCards.map((r) => (
              <div key={r.title} className="card-hover p-6 flex flex-col justify-between">
                <div>
                  <div className={`w-11 h-11 rounded-2xl ${r.color} flex items-center justify-center mb-4`}>
                    <r.icon className="w-5 h-5" />
                  </div>
                  <h3 className="text-sm font-bold text-slate-800 mb-2">{r.title}</h3>
                  <p className="text-xs text-slate-500 leading-relaxed">{r.desc}</p>
                </div>
                <Link to="/register" className="text-xs font-semibold text-primary-600 hover:text-primary-700 mt-4 inline-flex items-center gap-1">
                  Join as {r.title} <ArrowRight className="w-3 h-3" />
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── How It Works ─────────────────────────────────────────────────────── */}
      <section id="how-it-works" className="py-24 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <span className="badge-indigo mb-3">Workflow</span>
            <h2 className="text-3xl sm:text-4xl font-bold text-slate-900 mt-3">How It Works</h2>
            <p className="text-slate-500 mt-3 max-w-xl mx-auto">
              From PDF upload to FAISS literature comparison, AI evaluation, and expert decision.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-5">
            {steps.map((s, i) => (
              <div key={s.title} className="card p-6 text-center">
                <div className="w-9 h-9 rounded-full bg-primary-600 text-white text-sm font-bold flex items-center justify-center mx-auto mb-4">
                  {i + 1}
                </div>
                <div className="w-11 h-11 bg-primary-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
                  <s.icon className="w-5 h-5 text-primary-600" />
                </div>
                <h3 className="text-sm font-bold text-slate-800 mb-1.5">{s.title}</h3>
                <p className="text-xs text-slate-500 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Technology ───────────────────────────────────────────────────────── */}
      <section id="technology" className="py-24 bg-slate-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-14">
            <span className="badge-indigo mb-3">Technology Stack</span>
            <h2 className="text-3xl font-bold text-slate-900 mt-3">Built on modern AI &amp; vector search</h2>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            {tech.map((t) => (
              <div key={t.name} className="card p-4 text-center hover:border-primary-200 hover:shadow-glow transition-all duration-200 group">
                <div className="text-2xl mb-2">{t.emoji}</div>
                <p className="text-xs font-bold text-slate-700">{t.name}</p>
                <p className="text-[10px] text-slate-400 mt-0.5">{t.role}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Human in the Loop ────────────────────────────────────────────────── */}
      <section className="py-24 bg-hero-gradient">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <div className="w-16 h-16 bg-primary-600/30 rounded-2xl flex items-center justify-center mx-auto mb-6 border border-primary-500/40">
            <ShieldCheck className="w-8 h-8 text-primary-400" />
          </div>
          <h2 className="text-3xl sm:text-4xl font-bold text-white mb-4">
            AI Assists. Humans Decide.
          </h2>
          <p className="text-white/60 text-lg leading-relaxed mb-8 max-w-2xl mx-auto">
            AI-generated scores and FAISS literature matches are advisory evidence. Qualified human reviewers
            inspect the original PDF and make the final funding or acceptance decision.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-2xl mx-auto">
            {['Multi-model Gemini scores', 'FAISS + OpenAlex/arXiv check', 'Final decision by reviewer'].map((item) => (
              <div key={item} className="glass px-4 py-3 rounded-xl flex items-center gap-2">
                <CheckCircle className="w-4 h-4 text-primary-400 flex-shrink-0" />
                <span className="text-xs text-white/80 font-medium">{item}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── CTA ──────────────────────────────────────────────────────────────── */}
      <section className="py-24 bg-white">
        <div className="max-w-3xl mx-auto px-4 text-center">
          <h2 className="text-3xl sm:text-4xl font-bold text-slate-900 mb-4">
            Ready to evaluate or explore R&amp;D papers?
          </h2>
          <p className="text-slate-500 mb-8">
            Sign up as a Researcher, Reviewer, or Common User to start using the platform today.
          </p>
          <div className="flex flex-wrap justify-center gap-3">
            <Link to="/register" className="btn-primary text-base px-8 py-3.5">
              Create Account
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link to="/login" className="btn-secondary text-base px-8 py-3.5">
              Sign In
            </Link>
          </div>
        </div>
      </section>

      {/* ── Footer ───────────────────────────────────────────────────────────── */}
      <footer className="bg-navy-900 border-t border-white/10 py-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 bg-primary-600 rounded-lg flex items-center justify-center">
              <Brain className="w-4 h-4 text-white" />
            </div>
            <span className="text-sm font-bold text-white">AI-RD Evaluation System</span>
          </div>
          <p className="text-xs text-white/30">
            Final Year Project · Built with FastAPI, React, Gemini AI, Sentence-BERT, FAISS &amp; OpenAlex/arXiv
          </p>
          <div className="flex gap-4">
            <Link to="/login" className="text-xs text-white/40 hover:text-white transition-colors">Sign In</Link>
            <Link to="/register" className="text-xs text-white/40 hover:text-white transition-colors">Register</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}

function Pill({ label }: { label: string }) {
  return (
    <div className="flex items-center gap-1.5">
      <div className="w-1.5 h-1.5 rounded-full bg-primary-500" />
      <span className="text-xs text-white/50 font-medium">{label}</span>
    </div>
  );
}

function FeatureCard({ icon: Icon, title, desc, color }: { icon: typeof Brain; title: string; desc: string; color: string }) {
  return (
    <div className="card-hover p-6 group">
      <div className={`w-11 h-11 rounded-2xl ${color} flex items-center justify-center mb-4`}>
        <Icon className="w-5 h-5" />
      </div>
      <h3 className="text-sm font-bold text-slate-800 mb-2">{title}</h3>
      <p className="text-xs text-slate-500 leading-relaxed">{desc}</p>
    </div>
  );
}

const features = [
  { icon: Upload,         title: 'PDF Upload & Parsing',       desc: 'Upload proposals as PDFs. PyMuPDF & SpaCy automatically extract clean text, paper authors, and abstracts.',           color: 'bg-primary-50 text-primary-600' },
  { icon: ClipboardCheck, title: 'IEEE Format Validation',     desc: 'Automatically validates 8 required IEEE sections including Abstract, Index Terms, Methodology, and References.',        color: 'bg-indigo-50 text-indigo-600'   },
  { icon: Brain,          title: 'Multi-Model Gemini AI',      desc: 'Evaluates novelty, methodology, feasibility, and clarity with automatic Flash model fallback and one-click retry.',      color: 'bg-violet-50 text-violet-600'   },
  { icon: Search,         title: 'Chunked FAISS Similarity',   desc: 'Sentence-BERT + FAISS IndexFlatIP compares proposal chunks against internal proposals and OpenAlex/arXiv papers.',      color: 'bg-sky-50 text-sky-600'         },
  { icon: Sparkles,       title: 'R&D Reference Library',      desc: 'Semantic search across published white papers and approved R&D proposals with IEEE/BibTeX citations and bookmarks.',    color: 'bg-amber-50 text-amber-600'     },
  { icon: Database,       title: 'Admin Knowledge Base',       desc: 'Admins can ingest papers live from OpenAlex or arXiv, upload white-paper PDFs, and rebuild FAISS vector indexes.',     color: 'bg-cyan-50 text-cyan-600'       },
  { icon: Users,          title: '4-Role RBAC Security',       desc: 'Isolated dashboards and permissions for Researchers, Reviewers, Common Users, and Administrators.',                    color: 'bg-emerald-50 text-emerald-600' },
  { icon: ShieldCheck,    title: 'Human-in-the-Loop',          desc: 'Reviewers can view/download the original submitted PDF and finalize decisions with qualitative expert feedback.',       color: 'bg-rose-50 text-rose-600'       },
  { icon: FileText,       title: 'PDF Reports & Downloads',    desc: 'Download full AI + human evaluation reports or access original PDFs across Reviewer, Researcher, Admin, and Library.',  color: 'bg-teal-50 text-teal-600'       },
];

const roleCards = [
  { icon: Upload,    title: 'Researcher',  desc: 'Submit PDF proposals across 28 R&D domains, check IEEE compliance, retry AI evaluation, and explore prior art.',        color: 'bg-emerald-50 text-emerald-600' },
  { icon: BarChart2, title: 'Reviewer',    desc: 'View and download original proposal PDFs, inspect FAISS similarity & AI scores, and submit expert recommendations.',     color: 'bg-sky-50 text-sky-600'         },
  { icon: BookOpen,  title: 'Common User', desc: 'Semantically search OpenAlex/arXiv white papers and approved R&D proposals, read abstracts, cite, and save papers.',     color: 'bg-violet-50 text-violet-600'   },
  { icon: Crown,     title: 'Admin',       desc: 'Manage users & roles, publish approved proposals to the library, import OpenAlex/arXiv papers, and rebuild FAISS.',     color: 'bg-amber-50 text-amber-600'     },
];

const steps = [
  { icon: Upload,         title: 'Upload Proposal',    desc: 'Researcher submits a PDF proposal across 28 supported R&D domains.' },
  { icon: ClipboardCheck, title: 'IEEE Validation',    desc: 'Rule-based engine checks all 8 IEEE sections and in-text citations.' },
  { icon: Cpu,            title: 'AI Processing',      desc: 'Multi-model Gemini evaluates quality; Sentence-BERT chunks text.' },
  { icon: Database,       title: 'FAISS Search',       desc: 'FAISS compares chunks against internal proposals & OpenAlex/arXiv.' },
  { icon: BookOpen,       title: 'Review & Publish',   desc: 'Reviewer downloads PDF, decides verdict, & papers join R&D Library.' },
];

const tech = [
  { emoji: '⚡', name: 'FastAPI',           role: 'Async REST Backend' },
  { emoji: '🍃', name: 'MongoDB Atlas',     role: 'Document Store' },
  { emoji: '🤖', name: 'Gemini AI',         role: 'Multi-Model LLM' },
  { emoji: '🧠', name: 'Sentence-BERT',     role: '384-d Embeddings' },
  { emoji: '🔍', name: 'FAISS IndexFlatIP', role: 'Vector Similarity' },
  { emoji: '🌐', name: 'OpenAlex & arXiv',  role: 'Paper Corpus' },
  { emoji: '⚛️', name: 'React + Vite',      role: 'TypeScript UI' },
  { emoji: '🔐', name: 'JWT + 4-Role RBAC', role: 'Access Control' },
];
