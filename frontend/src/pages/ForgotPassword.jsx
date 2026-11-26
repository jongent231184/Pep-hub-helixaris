import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import Layout from '../components/Layout';
import Breadcrumbs from '../components/Breadcrumbs';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Button } from '../components/ui/button';
import { Auth } from '../lib/api';
import { formatApiErrorDetail } from '../lib/formatError';
import { Loader2, MailCheck } from 'lucide-react';

const ForgotPassword = () => {
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError('');
    try {
      await Auth.forgotPassword(email.trim());
      setSent(true);
    } catch (err) {
      setError(formatApiErrorDetail(err.response?.data?.detail) || err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Layout>
      <div className="max-w-md mx-auto px-4 py-10">
        <Breadcrumbs items={[{ label: 'Home', to: '/' }, { label: 'Log In', to: '/login' }, { label: 'Forgotten password' }]} />
        <h1 className="text-3xl font-black uppercase mt-6 mb-2">Forgotten password</h1>
        <p className="text-sm text-slate-600 mb-6">Enter the email you registered with and we'll send you a link to choose a new password.</p>
        {sent ? (
          <div className="border rounded-lg p-6 bg-white text-center" data-testid="forgot-password-sent">
            <MailCheck className="h-10 w-10 text-emerald-500 mx-auto mb-3" />
            <p className="font-semibold">Check your inbox</p>
            <p className="text-sm text-slate-600 mt-1">If an account exists for <strong>{email}</strong>, a reset link is on its way. It's valid for 60 minutes — check your spam folder if it doesn't arrive.</p>
            <Link to="/login" className="inline-block mt-5 text-sky-600 font-semibold text-sm" data-testid="forgot-back-to-login">Back to log in</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4 border rounded-lg p-6 bg-white" data-testid="forgot-password-form">
            <div><Label>Email</Label><Input required type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} className="mt-1" data-testid="forgot-email-input" /></div>
            {error && <p className="text-sm text-red-600" data-testid="forgot-error">{error}</p>}
            <Button type="submit" disabled={busy} className="w-full bg-sky-500 hover:bg-sky-600 text-white font-bold uppercase tracking-wider h-11" data-testid="forgot-submit-btn">
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Send reset link'}
            </Button>
            <p className="text-sm text-center text-slate-600">Remembered it? <Link to="/login" className="text-sky-600 font-semibold">Log in</Link></p>
          </form>
        )}
      </div>
    </Layout>
  );
};

export default ForgotPassword;
