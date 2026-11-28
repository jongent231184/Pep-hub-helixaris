import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2, CreditCard } from 'lucide-react';
import TierCards from './TierCards';
import { Coaches } from '../../lib/api';
import { useToast } from '../../hooks/use-toast';
import { formatApiErrorDetail } from '../../lib/formatError';

export const PlanPicker = ({ plans, currentTier = null, initial = null, ctaLabel }) => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [tier, setTier] = useState(initial);
  const [busy, setBusy] = useState(false);
  const plan = plans.find(p => p.tier === tier);

  const go = async () => {
    if (!tier) return;
    setBusy(true);
    try {
      const r = await Coaches.membershipCheckout(tier);
      navigate(r.payment_link);
    } catch (err) {
      toast({ title: 'Could not start checkout', description: formatApiErrorDetail(err.response?.data?.detail) || err.message, variant: 'destructive' });
      setBusy(false);
    }
  };

  const verb = (p) => {
    if (!currentTier) return 'Start';
    const order = plans.map(x => x.tier);
    const diff = order.indexOf(p.tier) - order.indexOf(currentTier);
    return diff > 0 ? 'Upgrade to' : diff < 0 ? 'Switch to' : 'Renew';
  };

  return (
    <div data-testid="plan-picker">
      <TierCards plans={plans} selected={tier} onSelect={setTier} compact />
      <div className="mt-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 bg-slate-900 text-white rounded-xl px-5 py-4">
        <p className="text-sm" data-testid="plan-picker-summary">
          {plan ? <>{verb(plan)} <strong>{plan.name}</strong> · £{Number(plan.price_monthly).toFixed(2)} for 1 month · no auto-renew, cancel anytime</> : 'Select a plan above to continue'}
        </p>
        <button
          onClick={go}
          disabled={!tier || busy}
          className="inline-flex items-center justify-center gap-2 font-bold uppercase tracking-wider text-sm px-5 py-3 rounded-lg bg-sky-400 hover:bg-sky-300 text-slate-900 disabled:opacity-40 disabled:cursor-not-allowed"
          data-testid="plan-picker-pay-btn"
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <CreditCard className="h-4 w-4" />}
          {ctaLabel || (plan ? `Pay £${Number(plan.price_monthly).toFixed(2)} by card` : 'Continue to payment')}
        </button>
      </div>
    </div>
  );
};

export default PlanPicker;
