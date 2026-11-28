import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import Layout from '../components/Layout';
import SEO from '../components/SEO';
import Breadcrumbs from '../components/Breadcrumbs';
import { Coaching } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Textarea } from '../components/ui/textarea';
import { Button } from '../components/ui/button';
import { Checkbox } from '../components/ui/checkbox';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '../components/ui/select';
import { useToast } from '../hooks/use-toast';
import { Users, Scale, ClipboardList, Calculator, BookOpen, ShieldAlert, Loader2, CheckCircle2, Sparkles, Lock, CreditCard } from 'lucide-react';
import TierCards from '../components/coaching/TierCards';
import Testimonials from '../components/coaching/Testimonials';
import { Coaches } from '../lib/api';

const AREAS = [
  { value: 'weightloss', label: 'Weight loss', icon: Scale, blurb: 'Peptide-supported weight loss approach and lifestyle guidance.' },
  { value: 'peptide_info', label: 'Peptide Information', icon: BookOpen, blurb: 'Learn what each peptide is, how it works and when to use it.' },
  { value: 'dosage_guide', label: 'Dosage Guide', icon: Calculator, blurb: 'Reference dosing for the compound you are researching.' },
  { value: 'how_to_guide', label: 'How-to Guide', icon: ClipboardList, blurb: 'Vials, pens, reconstitution — practical walkthroughs.' },
];

const Coaching_ = () => {
  const { toast } = useToast();
  const { user, loading: authLoading } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [plans, setPlans] = useState([]);
  const [tier, setTier] = useState(null); // null = general query
  useEffect(() => { Coaches.plans().then(setPlans).catch(() => {}); }, []);
  const [buying, setBuying] = useState(false);
  const selectTier = (t) => {
    setTier(t);
    setTimeout(() => document.getElementById(t ? 'coaching-buy' : 'coaching-form')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 50);
  };

  const buyNow = useCallback(async (t) => {
    if (!t) return;
    if (!user) {
      navigate(`/login?returnTo=${encodeURIComponent(`/coaching?buy=${t}`)}`);
      return;
    }
    setBuying(true);
    try {
      const r = await Coaches.membershipCheckout(t);
      navigate(r.payment_link);
    } catch (err) {
      toast({ title: 'Could not start checkout', description: String(err.response?.data?.detail || err.message), variant: 'destructive' });
      setBuying(false);
    }
  }, [user, navigate, toast]);

  // Returning from login with ?buy=tier → go straight to payment.
  useEffect(() => {
    const t = new URLSearchParams(location.search).get('buy');
    if (t && user && !authLoading && plans.some(p => p.tier === t)) {
      setTier(t);
      buyNow(t);
    }
  }, [location.search, user, authLoading, plans, buyNow]);
  const [form, setForm] = useState({
    first_name: '',
    last_name: '',
    email: '',
    phone: '',
    area: '',
    message: '',
    waiver_accepted: false,
  });

  // Pre-fill the form for a logged-in customer once auth resolves.
  useEffect(() => {
    if (user) {
      setForm(f => ({
        ...f,
        first_name: f.first_name || user.first_name || '',
        last_name: f.last_name || user.last_name || '',
        email: f.email || user.email || '',
      }));
    }
  }, [user]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.first_name || !form.email || !form.area || !form.waiver_accepted) {
      toast({ title: 'Please fill in the required fields', description: 'Name, email, area and waiver are all required.', variant: 'destructive' });
      return;
    }
    setSubmitting(true);
    try {
      await Coaching.submit({ ...form, tier });
      setSubmitted(true);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      toast({ title: 'Could not submit request', description: String(err.response?.data?.detail || err.message), variant: 'destructive' });
    } finally {
      setSubmitting(false);
    }
  };

  const tiersSection = plans.length > 0 ? (
          <section className="mb-12" data-testid="coaching-tiers">
            <div className="flex items-end justify-between gap-4 flex-wrap mb-6">
              <div>
                <h2 className="text-xs uppercase tracking-widest text-slate-500 font-bold">Choose your level</h2>
                <p className="text-2xl md:text-3xl font-black text-slate-900 mt-1">Three monthly plans. Each builds on the last.</p>
              </div>
              <p className="text-xs text-slate-500 max-w-xs">Pay month by month by card — nothing stored, cancel any month. Your private client portal unlocks as soon as the first month is paid.</p>
            </div>
            <TierCards plans={plans} selected={tier} onSelect={selectTier} />
            {tier && (
              <div id="coaching-buy" className="mt-6 bg-slate-900 text-white rounded-xl p-5 md:p-6 flex flex-col md:flex-row md:items-center gap-4" data-testid="coaching-buy-panel">
                <div className="flex-1">
                  <p className="text-[11px] uppercase tracking-[0.2em] text-sky-300 font-bold">Ready to start?</p>
                  <p className="text-lg font-black mt-1">{plans.find(p => p.tier === tier)?.name} · £{Number(plans.find(p => p.tier === tier)?.price_monthly || 0).toFixed(2)} for your first month</p>
                  <p className="text-sm text-slate-300 mt-1">Pay by card, Apple Pay or Google Pay. Your private portal unlocks instantly and your coach is notified. No auto-renew — you pay month by month.{!user && ' You\'ll be asked to log in or create a free account first.'}</p>
                </div>
                <div className="flex flex-col gap-2 shrink-0">
                  <Button onClick={() => buyNow(tier)} disabled={buying} className="h-12 px-6 bg-sky-400 hover:bg-sky-300 text-slate-900 font-bold uppercase tracking-wider gap-2" data-testid="coaching-buy-now-btn">
                    {buying ? <Loader2 className="h-4 w-4 animate-spin" /> : <CreditCard className="h-4 w-4" />}
                    Buy now · £{Number(plans.find(p => p.tier === tier)?.price_monthly || 0).toFixed(0)}
                  </Button>
                  <button type="button" onClick={() => document.getElementById('coaching-form')?.scrollIntoView({ behavior: 'smooth', block: 'start' })} className="text-xs text-slate-300 hover:text-white underline" data-testid="coaching-request-instead-btn">
                    or send a request and chat first
                  </button>
                </div>
              </div>
            )}
            <p className="text-sm text-slate-600 mt-5">
              Not sure yet? <button type="button" onClick={() => selectTier(null)} className="text-sky-600 font-semibold hover:underline" data-testid="coaching-general-query-btn">Send James a question first</button> and pick a plan after he replies.
            </p>
          </section>
  ) : null;

  return (
    <Layout>
      <SEO
        title="Coaching & Educational Support"
        description="Educational wellness and lifestyle coaching from GHP Health. Coaches provide research-context education only, not medical or personal-use advice."
      />
      <div className="max-w-6xl mx-auto px-4 py-10">
        <Breadcrumbs items={[{ label: 'Home', to: '/' }, { label: 'Coaching' }]} />

        {authLoading ? (
          <div className="py-24 grid place-items-center">
            <Loader2 className="h-8 w-8 animate-spin text-sky-500" />
          </div>
        ) : !user ? (
          /* Auth gate — coaching is a paid, private service. Requiring an
             account keeps merchant underwriting reviews clean and blocks
             drive-by public exposure of the signup flow. */
          <>
          <div className="mt-6">{tiersSection}</div>
          <section
            className="mt-6 max-w-xl mx-auto bg-white border-2 border-sky-100 rounded-xl p-8 md:p-10 text-center"
            data-testid="coaching-auth-gate"
          >
            <div className="h-14 w-14 mx-auto rounded-full bg-sky-50 grid place-items-center">
              <Lock className="h-6 w-6 text-sky-600" />
            </div>
            <h1 className="text-3xl md:text-4xl font-black uppercase tracking-tight mt-6 text-slate-900">
              Sign in to request coaching
            </h1>
            <p className="text-slate-600 mt-3 text-sm leading-relaxed">
              1-to-1 peer education is a private, account-holder service.
              Sign in or create a free account to buy a plan or send a coaching request — it takes about 30 seconds.
            </p>
            <div className="mt-8 flex flex-col sm:flex-row gap-3 justify-center">
              <Button
                onClick={() => navigate(`/login?returnTo=${encodeURIComponent(location.pathname)}`)}
                className="bg-sky-500 hover:bg-sky-600 text-white font-bold uppercase tracking-wider h-11 px-6"
                data-testid="coaching-gate-login-btn"
              >
                Sign in
              </Button>
              <Link
                to={`/login?returnTo=${encodeURIComponent(location.pathname)}`}
                className="inline-flex items-center justify-center border border-slate-300 hover:border-slate-500 text-slate-800 font-bold uppercase tracking-wider h-11 px-6 rounded"
                data-testid="coaching-gate-register-btn"
              >
                Create account
              </Link>
            </div>
            <p className="text-[11px] text-slate-500 mt-8">
              Coaching is <strong>peer-to-peer education</strong> based on personal experience — <strong>not medical advice</strong>.
            </p>
          </section>
          <div className="mt-12"><Testimonials /></div>
          </>
        ) : (
          <>
        {/* Hero */}
        <section className="mt-6 mb-10">
          <div className="inline-flex items-center gap-2 px-3 py-1 bg-emerald-50 border border-emerald-200 rounded-full text-[11px] uppercase tracking-widest text-emerald-800 font-bold mb-4">
            <Sparkles className="h-3.5 w-3.5" /> Peer education · Non-clinical
          </div>
          <h1 className="text-4xl md:text-5xl font-black uppercase tracking-tight text-slate-900 max-w-3xl">
            1-to-1 Coaching with <span className="text-sky-600">James</span>
          </h1>
          <p className="text-slate-600 mt-4 text-base leading-relaxed max-w-2xl">
            Get a personal plan built by an experienced peptide user. James will walk you through
            your protocol, answer your questions, and check in on your progress — all remote, all on your schedule.
          </p>
          <p className="text-xs text-slate-500 mt-3 max-w-2xl">
            <strong className="text-slate-700">Please note:</strong> Coaching is peer-to-peer education based on personal experience, not medical advice, diagnosis or treatment. James is not a doctor or clinician.
          </p>
        </section>

        {!submitted && tiersSection}
        {!submitted && <Testimonials />}
        {submitted ? (
          <section className="max-w-2xl bg-white border-2 border-emerald-200 rounded-xl p-8 md:p-10" data-testid="coaching-success">
            <div className="flex items-start gap-4">
              <div className="h-12 w-12 rounded-full bg-emerald-100 grid place-items-center shrink-0">
                <CheckCircle2 className="h-6 w-6 text-emerald-600" />
              </div>
              <div>
                <h2 className="text-2xl font-black uppercase text-slate-900">Request received</h2>
                <p className="text-slate-600 mt-3">
                  Thanks, <strong>{form.first_name}</strong>. {tier
                    ? <>You've chosen the <strong className="capitalize">{tier}</strong> plan. James will review your details and email your first month's pay link to <strong>{form.email}</strong> within 48 hours — your portal unlocks the moment it's paid.</>
                    : <>James has been notified and will reply to <strong>{form.email}</strong> within 48 hours.</>} If you don&apos;t see anything, please check your spam folder.
                </p>
                <p className="text-xs text-slate-500 mt-6">Reference sent — no need to resubmit.</p>
                <Button
                  onClick={() => { setSubmitted(false); setForm({ first_name: '', last_name: '', email: '', phone: '', area: '', message: '', waiver_accepted: false }); }}
                  variant="outline"
                  className="mt-6"
                >
                  Submit another request
                </Button>
              </div>
            </div>
          </section>
        ) : (
          <div className="grid lg:grid-cols-[1fr_1.1fr] gap-8 lg:gap-12">
            {/* Left column — areas of coaching */}
            <div className="space-y-4">
              <h2 className="text-xs uppercase tracking-widest text-slate-500 font-bold">What we can cover</h2>
              {AREAS.map(a => (
                <div key={a.value} className="bg-white border border-slate-200 rounded-lg p-5 flex items-start gap-4">
                  <div className="h-10 w-10 rounded-lg bg-sky-50 text-sky-600 grid place-items-center shrink-0">
                    <a.icon className="h-5 w-5" />
                  </div>
                  <div>
                    <p className="font-black uppercase text-sm">{a.label}</p>
                    <p className="text-sm text-slate-600 mt-1">{a.blurb}</p>
                  </div>
                </div>
              ))}
              <div className="border border-amber-200 bg-amber-50 rounded-lg p-4 flex gap-2 text-xs text-amber-900">
                <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
                <p><strong>Coaching is educational, not medical.</strong> Nothing James shares constitutes medical advice or a prescription. Always consult a qualified healthcare professional before starting anything new.</p>
              </div>
            </div>

            {/* Right column — form */}
            <form id="coaching-form" onSubmit={handleSubmit} className="bg-white border border-slate-200 rounded-xl p-6 md:p-8 h-fit scroll-mt-24" data-testid="coaching-form">
              <div className="flex items-center gap-2 mb-6">
                <Users className="h-5 w-5 text-sky-600" />
                <h2 className="text-lg font-black uppercase">{tier ? `Sign up · ${tier} plan` : 'Ask a question'}</h2>
                {tier && <span className="ml-auto text-xs text-slate-500" data-testid="coaching-selected-tier">£{Number(plans.find(p => p.tier === tier)?.price_monthly || 0).toFixed(0)}/month</span>}
              </div>

              <div className="grid md:grid-cols-2 gap-4">
                <div>
                  <Label>First name *</Label>
                  <Input required value={form.first_name} onChange={e => setForm(f => ({ ...f, first_name: e.target.value }))} className="mt-1" data-testid="coaching-first-name" />
                </div>
                <div>
                  <Label>Last name</Label>
                  <Input value={form.last_name} onChange={e => setForm(f => ({ ...f, last_name: e.target.value }))} className="mt-1" />
                </div>
                <div>
                  <Label>Email *</Label>
                  <Input required type="email" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} className="mt-1" data-testid="coaching-email" />
                </div>
                <div>
                  <Label>Phone</Label>
                  <Input type="tel" value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} className="mt-1" placeholder="Optional" />
                </div>
              </div>

              <div className="mt-4">
                <Label>Area of coaching *</Label>
                <Select value={form.area} onValueChange={v => setForm(f => ({ ...f, area: v }))}>
                  <SelectTrigger className="mt-1" data-testid="coaching-area-select"><SelectValue placeholder="Choose an area…" /></SelectTrigger>
                  <SelectContent>
                    {AREAS.map(a => <SelectItem key={a.value} value={a.value}>{a.label}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>

              <div className="mt-4">
                <Label>Anything specific you&apos;d like James to know? (optional)</Label>
                <Textarea rows={4} value={form.message} onChange={e => setForm(f => ({ ...f, message: e.target.value }))} placeholder="e.g. current compound, goals, timescales…" className="mt-1" />
              </div>

              <div className="mt-6 border-l-4 border-amber-400 bg-amber-50 rounded p-3">
                <label className="flex items-start gap-3 cursor-pointer">
                  <Checkbox
                    checked={form.waiver_accepted}
                    onCheckedChange={v => setForm(f => ({ ...f, waiver_accepted: !!v }))}
                    className="mt-0.5"
                    data-testid="coaching-waiver"
                  />
                  <span className="text-xs text-slate-800 leading-relaxed">
                    I understand that GHP-Health coaching is <strong>peer-to-peer education based on personal experience</strong>. It is <strong>not medical advice</strong>, diagnosis, or treatment. James is <strong>not a licensed healthcare professional</strong>. I agree to consult a qualified doctor before starting any new protocol and I take full responsibility for my own decisions.
                  </span>
                </label>
              </div>

              <Button
                type="submit"
                disabled={submitting || !form.waiver_accepted}
                className="mt-6 w-full h-12 bg-sky-500 hover:bg-sky-600 text-white font-bold uppercase tracking-wider"
                data-testid="coaching-submit-btn"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : (tier ? `Request ${tier} plan` : 'Send question')}
              </Button>

              <p className="text-[11px] text-slate-500 mt-3 text-center">
                We&apos;ll email James at <span className="font-mono">coachghp@gmail.com</span> — you&apos;ll receive a reply within 48 hours.
              </p>
            </form>
          </div>
        )}
          </>
        )}
      </div>
    </Layout>
  );
};

export default Coaching_;
