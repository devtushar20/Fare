import { TrendingUp, X } from 'lucide-react';

export interface PriceTrendsData {
  pickup_name: string;
  dest_name: string;
  sample_count: number;
  min_fare_inr: number | null;
  avg_fare_inr: number | null;
  max_fare_inr: number | null;
  points: Array<{ timestamp: string; lowest_fare_inr: number | null; route_source: string }>;
}

interface PriceTrendsModalProps {
  data: PriceTrendsData | null;
  onClose: () => void;
}

export function PriceTrendsModal({ data, onClose }: PriceTrendsModalProps) {
  if (!data) return null;

  const numericFares = data.points
    .map((p) => p.lowest_fare_inr)
    .filter((v): v is number => typeof v === 'number');
  const maxBar = Math.max(...numericFares, 1);

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/55 backdrop-blur-sm flex items-end sm:items-center justify-center p-3 sm:p-4">
      <div className="bg-white w-full max-w-sm rounded-[28px] shadow-card p-5 border border-line">
        <div className="flex items-start justify-between gap-2 mb-3">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 text-xs font-bold text-brand-dark">
              <TrendingUp className="w-4 h-4" />
              <span>Route Price Trends</span>
            </div>
            <p className="text-xs font-bold text-ink truncate mt-1">
              {data.pickup_name} → {data.dest_name}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-subtle hover:bg-gray-200 flex items-center justify-center text-muted"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {data.sample_count === 0 ? (
          <p className="py-6 text-center text-xs text-muted">
            No historical comparison snapshots stored for this exact route yet. Run comparisons on this route to build trend history.
          </p>
        ) : (
          <>
            <div className="grid grid-cols-3 gap-2 mb-4">
              <div className="p-2.5 rounded-2xl bg-brand-soft/45 text-center">
                <p className="text-[10px] font-bold text-brand-dark uppercase">Lowest</p>
                <p className="text-sm font-extrabold text-ink mt-0.5">₹{Math.round(data.min_fare_inr ?? 0)}</p>
              </div>
              <div className="p-2.5 rounded-2xl bg-subtle text-center">
                <p className="text-[10px] font-bold text-muted uppercase">Average</p>
                <p className="text-sm font-extrabold text-ink mt-0.5">₹{Math.round(data.avg_fare_inr ?? 0)}</p>
              </div>
              <div className="p-2.5 rounded-2xl bg-subtle text-center">
                <p className="text-[10px] font-bold text-muted uppercase">Highest</p>
                <p className="text-sm font-extrabold text-ink mt-0.5">₹{Math.round(data.max_fare_inr ?? 0)}</p>
              </div>
            </div>

            <div className="p-3 rounded-2xl bg-subtle border border-line">
              <p className="text-[10px] font-bold uppercase text-muted mb-2">
                Recent {data.points.length} Snapshots
              </p>
              <div className="flex items-end gap-1.5 h-24">
                {data.points.map((pt, i) => {
                  const val = pt.lowest_fare_inr ?? 0;
                  const heightPct = Math.max(12, Math.round((val / maxBar) * 100));
                  return (
                    <div key={`${pt.timestamp}-${i}`} className="flex-1 flex flex-col items-center justify-end h-full">
                      <div
                        title={`₹${Math.round(val)} (${new Date(pt.timestamp).toLocaleDateString()})`}
                        className="w-full rounded-t-md bg-brand/85 hover:bg-brand transition"
                        style={{ height: `${heightPct}%` }}
                      />
                    </div>
                  );
                })}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
