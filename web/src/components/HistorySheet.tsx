import { ChevronRight } from 'lucide-react';
import type { SearchHistoryItem } from '../types/fare';

interface HistorySheetProps {
  history: SearchHistoryItem[];
  onReload: (item: SearchHistoryItem) => void;
  onClear: () => void;
}

export function HistorySheet({ history, onReload, onClear }: HistorySheetProps) {
  return (
    <section className="bg-white rounded-[24px] sm:rounded-[26px] shadow-card border border-line/80 flex flex-col max-h-[min(58dvh,calc(100dvh-110px))] overflow-hidden pointer-events-auto">
      <div className="px-4 pt-4 pb-3 border-b border-line flex items-center justify-between shrink-0">
        <div>
          <h2 className="font-bold text-[15px] text-ink tracking-tight">Recent Searches</h2>
          <p className="text-[11px] text-muted">Tap any trip to load and compare</p>
        </div>
        {history.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            className="text-[11px] font-semibold text-red-600 hover:bg-red-50 px-2.5 py-1 rounded-full transition"
          >
            Clear
          </button>
        )}
      </div>

      <div className="p-3.5 overflow-y-auto space-y-2 flex-1">
        {history.length === 0 ? (
          <div className="py-10 text-center text-xs text-muted">No recent searches yet.</div>
        ) : (
          history.map((item, idx) => (
            <button
              key={item.id || `${item.pickup.name}-${item.destination.name}-${idx}`}
              type="button"
              onClick={() => onReload(item)}
              className="w-full text-left p-3 rounded-2xl border border-line hover:border-brand/50 transition flex items-center justify-between gap-2 press"
            >
              <div className="min-w-0">
                <p className="text-[12.5px] font-bold text-ink truncate">
                  {item.pickup.name} → {item.destination.name}
                </p>
                <p className="text-[11px] text-muted">
                  {typeof item.distance_km === 'number' ? `${item.distance_km} km` : 'Route'}
                  {typeof item.lowest_fare_inr === 'number'
                    ? ` · From ₹${Math.round(item.lowest_fare_inr)} (${item.cheapest_provider || 'Best'})`
                    : ' · Tap to compare'}
                </p>
              </div>
              <ChevronRight className="w-4 h-4 text-muted shrink-0" />
            </button>
          ))
        )}
      </div>
    </section>
  );
}
