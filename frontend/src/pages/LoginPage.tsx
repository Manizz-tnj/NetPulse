import React, { useState } from 'react';
import { Activity, Lock, ShieldCheck } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

export function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(username.trim(), password);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090D16] flex items-center justify-center p-4">
      <div className="w-full max-w-sm bg-[#111827] border border-[#1F2937] rounded p-6">
        <div className="flex items-center gap-3 pb-4 mb-5 border-b border-[#1F2937]">
          <div className="w-9 h-9 rounded bg-sky-600/20 border border-sky-500/40 flex items-center justify-center text-sky-400">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-slate-100">NetPulse NOC Console</h1>
            <p className="text-[11px] text-slate-400">Enterprise Network Monitoring & Diagnostics</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Username</label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              className="w-full px-3 py-2 text-xs bg-[#090D16] border border-[#1F2937] rounded text-slate-100 focus:outline-none focus:border-sky-500"
              placeholder="admin"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full px-3 py-2 text-xs bg-[#090D16] border border-[#1F2937] rounded text-slate-100 focus:outline-none focus:border-sky-500"
              placeholder="Enter NOC password"
            />
          </div>

          {error && (
            <div className="text-xs text-red-400 bg-red-950/40 border border-red-500/30 rounded px-3 py-2">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2 px-3 bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white text-xs font-semibold rounded flex items-center justify-center gap-2 transition-colors"
          >
            <Lock className="w-3.5 h-3.5" />
            {submitting ? 'Authenticating...' : 'Sign In to NOC'}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-[#1F2937] flex items-center gap-2 text-[11px] text-slate-500">
          <ShieldCheck className="w-4 h-4 text-slate-400 shrink-0" />
          <span>Role-based access control enabled. Authorized lab networks only.</span>
        </div>
      </div>
    </div>
  );
}
