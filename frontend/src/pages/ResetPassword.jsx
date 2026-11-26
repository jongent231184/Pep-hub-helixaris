import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import Layout from '../components/Layout';
import Breadcrumbs from '../components/Breadcrumbs';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Button } from '../components/ui/button';
import { Auth } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { formatApiErrorDetail } from '../lib/formatError';
import { useToast } from '../hooks/use-toast';
import { Loader2 } from 'lucide-react';

const ResetPassword = () => {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') || '';
  const navigate = useNavigate();
  const { login } = useAuth();
  const { toast } = useToast();
  const [pw, setPw] = useState('');
  const [pw2, setPw2] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    if (pw.length < 8) return setError('Password must be at least 8 characters.');
    if (pw !== pw2) return setError('Passwords do not match.');
    setBusy(true);
    try {
      const r = await Auth.resetPassword(token, pw);
      toast({ title: 'Password updated', description: 'You can now log in with your new password.' });
      if (r.email) {
        try { await login(r.email, pw); navigate('/account'); return; } catch (_) { /* fall through */ }
      }
      navigate('/login');
    } catch (err) {
      setError(formatApiErrorDetail(err.response?.data?.detail) || err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Layout>
      <div className="max-w-md mx-auto px-4 py-10">
        <Breadcrumbs items={[{ label: 'Home', to: '/' }, { label: 'Log In', to: '/login' }, { label: 'Reset password' }]} />
        <h1 className="text-3xl font-black uppercase mt-6 mb-6">Choose a new password</h1>
        {!token ? (
          <div className="border rounded-lg p-6 bg-white text-sm" data-testid="reset-missing-token">
            This reset link is incomplete. <Link to="/forgot-password" className="text-sky-600 font-semibold">Request a new one</Link>.
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4 border rounded-lg p-6 bg-white" data-testid="reset-password-form">
            <div><Label>New password</Label><Input required type="password" autoComplete="new-password" value={pw} onChange={e => setPw(e.target.value)} className="mt-1" data-testid="reset-password-input" /></div>
            <div><Label>Confirm new password</Label><Input required type="password" autoComplete="new-password" value={pw2} onChange={e => setPw2(e.target.value)} className="mt-1" data-testid="reset-password-confirm" /></div>
            {error && <p className="text-sm text-red-600" data-testid="reset-error">{error}</p>}
            <Button type="submit" disabled={busy} className="w-full bg-sky-500 hover:bg-sky-600 text-white font-bold uppercase tracking-wider h-11" data-testid="reset-submit-btn">
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Save new password'}
            </Button>
          </form>
        )}
      </div>
    </Layout>
  );
};

export default ResetPassword;
