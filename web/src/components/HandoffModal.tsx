import { ArrowUpRight, Copy, ExternalLink, Smartphone, X } from 'lucide-react';
import type { PlaceSuggestion, RideQuote } from '../types/fare';

interface HandoffModalProps {
  quote: RideQuote | null;
  pickup: PlaceSuggestion | null;
  destination: PlaceSuggestion | null;
  onClose: () => void;
  onTrackAndLaunch: (quote: RideQuote, mode: 'app' | 'web') => void;
  onCopy: (text: string) => void;
}

export function HandoffModal({
  quote,
  pickup,
  destination,
  onClose,
  onTrackAndLaunch,
  onCopy,
}: HandoffModalProps) {
  if (!quote || !pickup || !destination) return null;

  const dl = quote.booking_deep_link;
  const copyText = `${quote.ride_name} (${quote.provider_name}) — ${
    quote.fare !== null ? `₹${Math.round(quote.fare)} (${quote.is_live ? 'Live' : 'Estimate'})` : 'Check in app'
  }\nPickup: ${pickup.name}\nDestination: ${destination.name}\nLink: ${dl.universal_link}`;

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/55 backdrop-blur-sm flex items-end sm:items-center justify-center p-3 sm:p-4">
      <div className="bg-white w-full max-w-sm rounded-[28px] shadow-card p-5 border border-line">
        <div className="flex items-start justify-between gap-2 mb-4">
          <div className="flex items-center gap-3">
            <div
              className="w-11 h-11 rounded-2xl flex items-center justify-center font-extrabold text-sm shadow-sm"
              style={{ background: quote.provider_bg, color: quote.provider_fg }}
            >
              {quote.provider_short}
            </div>
            <div>
              <h3 className="font-extrabold text-base text-ink leading-tight">
                Continue to {quote.provider_name}
              </h3>
              <p className="text-xs text-muted">
                {quote.ride_name} ·{' '}
                {quote.fare !== null
                  ? `${quote.is_live ? 'Live' : 'Est.'} ₹${Math.round(quote.fare)}`
                  : 'Fare in app'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-subtle hover:bg-gray-200 flex items-center justify-center text-muted press"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-3.5 rounded-2xl bg-subtle space-y-2 mb-4">
          <div className="flex items-center gap-2.5 text-xs">
            <span className="w-2 h-2 rounded-full bg-brand shrink-0" />
            <span className="font-semibold text-ink truncate">{pickup.name}</span>
          </div>
          <div className="flex items-center gap-2.5 text-xs">
            <span className="w-2 h-2 rounded-[2px] bg-ink shrink-0" />
            <span className="font-semibold text-ink truncate">{destination.name}</span>
          </div>
          <div className="pt-2 mt-1 border-t border-line flex items-center justify-between gap-2 text-[11px] text-muted">
            <span>{dl.supports_prefilled_coords ? 'Pre-filled Deep Link' : 'App Launch URI'}</span>
            <code className="font-mono font-semibold text-ink bg-white px-2 py-0.5 rounded-lg border border-line truncate max-w-[180px]">
              {dl.app_uri}
            </code>
          </div>
        </div>

        <div className="space-y-2">
          <button
            type="button"
            onClick={() => onTrackAndLaunch(quote, 'app')}
            className="w-full py-3 rounded-2xl bg-brand hover:bg-brand-dark text-white font-bold text-sm transition press flex items-center justify-center gap-2"
          >
            <ExternalLink className="w-4 h-4" />
            <span>Open {quote.provider_name} App</span>
          </button>

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => onTrackAndLaunch(quote, 'web')}
              className="py-2.5 rounded-2xl bg-subtle hover:bg-gray-200 text-ink font-semibold text-xs transition press flex items-center justify-center gap-1"
            >
              <span>Web Fallback</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => onCopy(copyText)}
              className="py-2.5 rounded-2xl bg-subtle hover:bg-gray-200 text-ink font-semibold text-xs transition press flex items-center justify-center gap-1"
            >
              <Copy className="w-3.5 h-3.5" />
              <span>Copy Link</span>
            </button>
          </div>

          <div className="flex items-center justify-between pt-1 px-1 text-[10.5px] text-muted">
            <span className="flex items-center gap-1">
              <Smartphone className="w-3 h-3" />
              <span>App not installed?</span>
            </span>
            <div className="flex items-center gap-2 font-semibold text-ink">
              <a href={dl.android_store_url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                Play Store
              </a>
              <span>·</span>
              <a href={dl.ios_store_url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                App Store
              </a>
            </div>
          </div>
        </div>

        <p className="text-[10.5px] text-muted text-center mt-3 leading-relaxed">
          {dl.handoff_note} FARE does not complete bookings itself; you complete the booking directly with {quote.provider_name}.
        </p>
      </div>
    </div>
  );
}
