import { useState } from 'react';
import {
  ArrowRight,
  Bell,
  Clock,
  Footprints,
  Navigation,
  Share2,
  Sparkles,
  TrendingDown,
  WifiOff,
  Zap,
} from 'lucide-react';
import type {
  ComparisonResponse,
  NearbyPickupResponse,
  PlaceSuggestion,
  RideCategory,
  RideQuote,
  SortMode,
  SponsoredAdSlot,
} from '../types/fare';

const CATEGORY_OPTIONS: { id: RideCategory; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'bike', label: 'Bike' },
  { id: 'auto', label: 'Auto' },
  { id: 'mini', label: 'Mini' },
  { id: 'hatchback', label: 'Hatchback' },
  { id: 'sedan', label: 'Sedan' },
  { id: 'suv', label: 'SUV' },
  { id: 'premium', label: 'Premium' },
];

interface CompareSheetProps {
  comparison: ComparisonResponse | null;
  nearbyPickups: NearbyPickupResponse | null;
  nearbyLoading: boolean;
  activeCategory: RideCategory;
  activeSort: SortMode;
  includeEstimates: boolean;
  sponsoredAd: SponsoredAdSlot | null;
  isPremiumUser: boolean;
  onSelectCategory: (cat: RideCategory) => void;
  onSelectSort: (sort: SortMode) => void;
  onToggleIncludeEstimates: () => void;
  onEdit: () => void;
  onOpenHandoff: (quote: RideQuote) => void;
  onLoadNearbyPickups: () => void;
  onSwitchPickup: (altPickup: PlaceSuggestion) => void;
  onShareComparison: () => void;
  onCreateFareAlert: () => void;
}

export function CompareSheet({
  comparison,
  nearbyPickups,
  nearbyLoading,
  activeCategory,
  activeSort,
  includeEstimates,
  sponsoredAd,
  isPremiumUser,
  onSelectCategory,
  onSelectSort,
  onToggleIncludeEstimates,
  onEdit,
  onOpenHandoff,
  onLoadNearbyPickups,
  onSwitchPickup,
  onShareComparison,
  onCreateFareAlert,
}: CompareSheetProps) {
  const [heightMode, setHeightMode] = useState<'half' | 'full' | 'peek'>('half');
  const [showNearbyPanel, setShowNearbyPanel] = useState(false);

  const cycleHeight = () => {
    setHeightMode((prev) => (prev === 'half' ? 'full' : prev === 'full' ? 'peek' : 'half'));
  };

  const sheetHeight = heightMode === 'full' ? '76dvh' : heightMode === 'peek' ? '28dvh' : '60dvh';

  const best = comparison?.recommendations.cheapest_comparable;
  const fastest = comparison?.recommendations.fastest_pickup;
  const shortest = comparison?.recommendations.shortest_journey;
  const bestValue = comparison?.recommendations.best_value;

  const bestQuoteObj = best
    ? comparison?.quotes.find((q) => q.quote_id === best.quote_id) || comparison?.quotes[0]
    : undefined;

  const unavailableProviders =
    comparison?.provider_statuses.filter((p) => p.quote_count === 0) || [];

  return (
    <section
      className="bg-white rounded-[24px] sm:rounded-[26px] shadow-card border border-line/80 flex flex-col transition-all duration-300 pointer-events-auto overflow-hidden"
      style={{ height: sheetHeight, maxHeight: 'calc(100dvh - 108px)' }}
    >
      <button
        type="button"
        onClick={cycleHeight}
        title="Adjust sheet height"
        className="w-full pt-2.5 pb-1 flex flex-col items-center justify-center shrink-0 hover:bg-subtle/60 transition"
      >
        <span className="w-10 h-1.5 rounded-full bg-gray-300" />
      </button>

      <div className="px-4 pb-3 border-b border-line shrink-0">
        <div className="flex items-start justify-between gap-2 mb-2.5">
          <div className="min-w-0">
            <p className="text-[13px] font-bold text-ink truncate">
              {comparison
                ? `${comparison.route.pickup.name} → ${comparison.route.destination.name}`
                : 'Select pickup & destination'}
            </p>
            <p className="text-[11px] text-muted mt-0.5 truncate">
              {comparison
                ? comparison.route.routing_available && comparison.route.distance_km !== null
                  ? `${comparison.route.distance_km} km · ~${comparison.route.duration_min ?? '—'} min · ${
                      comparison.route.route_source === 'osrm_road'
                        ? 'OSRM road'
                        : comparison.route.route_source === 'mapbox_road'
                          ? 'Mapbox road'
                          : comparison.route.route_source === 'google_road'
                            ? 'Google road'
                            : 'Road'
                    }`
                  : 'Road routing unavailable — live quotes & deep links only'
                : 'Tap Edit to enter locations'}
            </p>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            {comparison && (
              <>
                <button
                  type="button"
                  onClick={onShareComparison}
                  title="Share Comparison"
                  className="w-7 h-7 rounded-full bg-subtle hover:bg-gray-200 text-ink flex items-center justify-center transition press"
                >
                  <Share2 className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={onCreateFareAlert}
                  title="Set Fare Alert"
                  className="w-7 h-7 rounded-full bg-subtle hover:bg-gray-200 text-ink flex items-center justify-center transition press"
                >
                  <Bell className="w-3.5 h-3.5" />
                </button>
              </>
            )}
            <button
              type="button"
              onClick={cycleHeight}
              className="px-2.5 py-1 rounded-full bg-subtle text-[10.5px] font-bold text-ink hover:bg-gray-200 transition"
            >
              {heightMode === 'full' ? 'Full' : heightMode === 'peek' ? 'Peek' : 'Half'}
            </button>
            <button
              type="button"
              onClick={onEdit}
              className="px-2.5 py-1 rounded-full bg-ink text-white text-[10.5px] font-bold hover:bg-black/80 transition press"
            >
              Edit
            </button>
          </div>
        </div>

        {/* Category Filter Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-2">
          {CATEGORY_OPTIONS.map((cat) => {
            const count = comparison?.summary.category_counts[cat.id] ?? 0;
            const active = activeCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => onSelectCategory(cat.id)}
                className={`shrink-0 px-3 py-1 rounded-full text-[11px] font-semibold flex items-center gap-1 transition press ${
                  active ? 'bg-brand text-white' : 'bg-subtle text-ink hover:bg-gray-200'
                }`}
              >
                <span>{cat.label}</span>
                <span className="text-[9.5px] font-bold opacity-80">{count}</span>
              </button>
            );
          })}
        </div>

        {/* Sort Controls + Live/Estimate Filter */}
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar">
            {[
              { id: 'price_asc' as SortMode, label: 'Lowest price' },
              { id: 'pickup_asc' as SortMode, label: 'Fastest pickup' },
              { id: 'duration_asc' as SortMode, label: 'Shortest' },
              { id: 'provider_asc' as SortMode, label: 'Provider' },
            ].map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => onSelectSort(s.id)}
                className={`px-2.5 py-1 rounded-full text-[10.5px] font-semibold transition press shrink-0 ${
                  activeSort === s.id
                    ? 'bg-ink text-white'
                    : 'bg-subtle text-muted hover:text-ink'
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={onToggleIncludeEstimates}
            title="Toggle between Live APIs only and Live + Estimated tariffs"
            className={`px-2 py-1 rounded-full border text-[9.5px] font-bold shrink-0 transition ${
              includeEstimates
                ? 'bg-subtle border-line text-muted hover:text-ink'
                : 'bg-brand-soft border-brand/40 text-brand-dark'
            }`}
          >
            {includeEstimates ? 'Live + Est.' : 'Live Only'}
          </button>
        </div>
      </div>

      {/* Scrollable Results Area */}
      <div className="p-3.5 overflow-y-auto space-y-2.5 flex-1">
        {!comparison ? (
          <div className="py-10 text-center text-xs text-muted">
            Enter both pickup and destination above to compare rides.
          </div>
        ) : (
          <>
            {/* Smart Nearby Pickup Banner Button */}
            <div className="rounded-2xl border border-line bg-subtle/60 p-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <div className="w-7 h-7 rounded-xl bg-brand-soft text-brand-dark flex items-center justify-center shrink-0">
                    <Footprints className="w-3.5 h-3.5" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-[11.5px] font-bold text-ink truncate">Smart Nearby Pickups</p>
                    <p className="text-[10px] text-muted truncate">Check fresh quotes from nearby spots</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    const next = !showNearbyPanel;
                    setShowNearbyPanel(next);
                    if (next) onLoadNearbyPickups();
                  }}
                  className="px-3 py-1 rounded-full bg-white border border-line hover:border-brand text-[10.5px] font-bold text-ink shrink-0 transition press"
                >
                  {showNearbyPanel ? 'Hide' : nearbyLoading ? 'Checking…' : 'Explore'}
                </button>
              </div>

              {showNearbyPanel && (
                <div className="mt-2.5 pt-2.5 border-t border-line space-y-2">
                  {nearbyLoading && (
                    <p className="text-[11px] text-muted text-center py-2">
                      Recalculating routes & fetching fresh quotes…
                    </p>
                  )}
                  {!nearbyLoading && nearbyPickups && nearbyPickups.alternatives.length === 0 && (
                    <p className="text-[11px] text-muted text-center py-1">
                      No closer alternative pickup hubs found nearby.
                    </p>
                  )}
                  {!nearbyLoading &&
                    nearbyPickups?.alternatives.map((alt) => (
                      <div
                        key={alt.pickup.id}
                        className="p-2.5 rounded-xl bg-white border border-line flex items-center justify-between gap-2"
                      >
                        <div className="min-w-0">
                          <p className="text-[12px] font-bold text-ink truncate">{alt.pickup.name}</p>
                          <p className="text-[10px] text-muted">
                            {alt.feeder_note} ·{' '}
                            {alt.recalculated_distance_km !== null
                              ? `${alt.recalculated_distance_km} km road route`
                              : 'Road route unavailable'}
                          </p>
                          <p
                            className={`text-[10.5px] font-bold mt-0.5 ${
                              alt.net_saving_inr > 0 ? 'text-brand-dark' : 'text-muted'
                            }`}
                          >
                            {alt.net_saving_inr > 0
                              ? `Net saving ₹${Math.round(alt.net_saving_inr)} (${alt.best_comparable_quote?.ride_name} ₹${Math.round(alt.best_comparable_quote?.fare || 0)})`
                              : `Est. ₹${Math.round(alt.best_comparable_quote?.fare || 0)} (no net saving)`}
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            onSwitchPickup({
                              id: alt.pickup.id,
                              name: alt.pickup.name,
                              area: alt.pickup.area,
                              lat: alt.pickup.lat,
                              lng: alt.pickup.lng,
                            })
                          }
                          className="px-2.5 py-1.5 rounded-xl bg-brand-soft text-brand-dark hover:bg-brand hover:text-white text-[10.5px] font-bold shrink-0 transition"
                        >
                          Switch
                        </button>
                      </div>
                    ))}
                </div>
              )}
            </div>

            {/* Smart Cheapest Comparable Highlight Card */}
            {best && bestQuoteObj && (
              <div className="p-3.5 rounded-2xl bg-brand-soft/45 border border-brand/30">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-brand text-white text-[10px] font-bold">
                    <TrendingDown className="w-3 h-3" />
                    <span>CHEAPEST COMPARABLE</span>
                  </span>
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                      best.is_live
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : 'bg-amber-50 text-amber-800 border-amber-200'
                    }`}
                  >
                    {best.is_live ? 'LIVE QUOTE' : 'ESTIMATE'}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-2.5 mb-2">
                  <div className="min-w-0">
                    <p className="font-extrabold text-[14.5px] text-ink truncate">{best.ride_name}</p>
                    <p className="text-[11px] text-muted">
                      {best.ride_category.toUpperCase()} · {best.estimated_pickup_min ?? '—'} min ETA ·{' '}
                      {best.journey_duration_min ?? '—'} min
                    </p>
                  </div>
                  <p className="font-extrabold text-[21px] text-ink shrink-0">
                    ₹{Math.round(best.fare ?? 0)}
                  </p>
                </div>

                <p className="text-[11px] font-semibold text-brand-dark mb-2.5">{best.reason}</p>

                <button
                  type="button"
                  onClick={() => onOpenHandoff(bestQuoteObj)}
                  className="w-full py-2.5 rounded-xl bg-brand hover:bg-brand-dark text-white font-bold text-[12.5px] transition press flex items-center justify-center gap-1.5"
                >
                  <span>Continue to {best.provider_name}</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}

            {/* Quick Smart Badges: Fastest Pickup, Shortest Journey, Best Value */}
            {(fastest || shortest || bestValue) && (
              <div className="grid grid-cols-3 gap-1.5">
                {fastest && (
                  <div className="p-2 rounded-xl bg-subtle border border-line">
                    <div className="flex items-center gap-1 text-[9.5px] font-bold text-muted uppercase">
                      <Zap className="w-3 h-3 text-amber-500" />
                      <span>Fastest</span>
                    </div>
                    <p className="text-[11px] font-bold text-ink truncate mt-0.5">{fastest.ride_name}</p>
                    <p className="text-[10px] text-muted">{fastest.estimated_pickup_min ?? '—'}m · ₹{Math.round(fastest.fare ?? 0)}</p>
                  </div>
                )}
                {shortest && (
                  <div className="p-2 rounded-xl bg-subtle border border-line">
                    <div className="flex items-center gap-1 text-[9.5px] font-bold text-muted uppercase">
                      <Clock className="w-3 h-3 text-sky-600" />
                      <span>Shortest</span>
                    </div>
                    <p className="text-[11px] font-bold text-ink truncate mt-0.5">{shortest.ride_name}</p>
                    <p className="text-[10px] text-muted">{shortest.journey_duration_min ?? '—'}m · ₹{Math.round(shortest.fare ?? 0)}</p>
                  </div>
                )}
                {bestValue && (
                  <div className="p-2 rounded-xl bg-subtle border border-line">
                    <div className="flex items-center gap-1 text-[9.5px] font-bold text-muted uppercase">
                      <Sparkles className="w-3 h-3 text-brand" />
                      <span>Best Value</span>
                    </div>
                    <p className="text-[11px] font-bold text-ink truncate mt-0.5">{bestValue.ride_name}</p>
                    <p className="text-[10px] text-muted">₹{Math.round(bestValue.fare ?? 0)}</p>
                  </div>
                )}
              </div>
            )}

            {/* All Comparable Quotes */}
            {comparison.quotes.length === 0 ? (
              <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 text-xs leading-relaxed">
                <p className="font-bold mb-1">No Live Partner Quotes Available</p>
                <p>
                  Official live API partner keys are not yet connected for this environment. Switch off{' '}
                  <strong>Live Only</strong> to view indicative Mumbai tariff benchmarks, or launch any provider app directly below.
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                {comparison.quotes.map((item) => {
                  const diff = item.price_diff_from_category_cheapest;
                  const isCheapest = item.is_cheapest_in_category;
                  return (
                    <div
                      key={item.quote_id}
                      className={`p-3 rounded-2xl border ${
                        isCheapest ? 'border-brand/50 bg-white' : 'border-line bg-white'
                      } flex items-center justify-between gap-2`}
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <div
                          className="w-9 h-9 rounded-xl flex items-center justify-center font-extrabold text-xs shrink-0"
                          style={{ background: item.provider_bg, color: item.provider_fg }}
                        >
                          {item.provider_short}
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <p className="font-bold text-[13px] text-ink truncate">{item.ride_name}</p>
                            <span className="text-[9px] font-semibold text-muted bg-subtle px-1.5 py-0.5 rounded uppercase">
                              {item.ride_category}
                            </span>
                            <span
                              className={`text-[8.5px] font-bold px-1.5 py-0.5 rounded uppercase ${
                                item.is_live
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : 'bg-amber-50 text-amber-800 border border-amber-200/60'
                              }`}
                            >
                              {item.is_live ? 'LIVE' : 'EST'}
                            </span>
                          </div>
                          <p className="text-[10.5px] text-muted">
                            {item.estimated_pickup_min ?? '—'}m ETA · {item.journey_duration_min ?? '—'}m trip ·{' '}
                            {item.is_fresh ? 'Fresh' : 'Stale'}
                          </p>
                        </div>
                      </div>

                      <div className="flex flex-col items-end gap-1 shrink-0">
                        <div className="flex items-center gap-1.5">
                          {isCheapest ? (
                            <span className="text-[9px] font-bold text-brand-dark bg-brand-soft px-1.5 py-0.5 rounded-full">
                              Cheapest
                            </span>
                          ) : typeof diff === 'number' && diff > 0 ? (
                            <span className="text-[10px] font-medium text-muted">+₹{Math.round(diff)}</span>
                          ) : null}
                          <span className="font-extrabold text-[15px] text-ink">
                            {item.fare !== null ? `₹${Math.round(item.fare)}` : 'N/A'}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => onOpenHandoff(item)}
                          className={`px-3 py-1 rounded-full text-[10.5px] font-bold transition press ${
                            isCheapest
                              ? 'bg-brand text-white hover:bg-brand-dark'
                              : 'bg-subtle text-ink hover:bg-gray-200'
                          }`}
                        >
                          Continue to {item.provider_name}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Unavailable Providers / Direct Deep Links */}
            {unavailableProviders.length > 0 && (
              <div className="p-3 rounded-2xl bg-subtle border border-line space-y-2">
                <div className="flex items-center gap-1.5 text-[11px] font-bold text-ink">
                  <WifiOff className="w-3.5 h-3.5 text-amber-600" />
                  <span>Direct App Launch (Live Quotes Unavailable)</span>
                </div>
                {unavailableProviders.map((prov) => (
                  <div key={prov.provider_id} className="flex items-center justify-between gap-2 text-[11px]">
                    <div className="min-w-0">
                      <p className="font-bold text-ink">{prov.provider_name}</p>
                      <p className="text-[10px] text-muted truncate">{prov.status_reason}</p>
                    </div>
                    {prov.deep_link && (
                      <a
                        href={prov.deep_link.universal_link}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="px-2.5 py-1 rounded-full bg-white border border-line hover:border-brand text-[10px] font-bold text-ink shrink-0 flex items-center gap-1"
                      >
                        <Navigation className="w-3 h-3" />
                        <span>Open</span>
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}

            {/* Clearly-Labelled Non-Intrusive Sponsored Slot (Hidden for FARE Premium) */}
            {!isPremiumUser && sponsoredAd && (
              <div className="p-3 rounded-2xl border border-line bg-slate-50 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <span className="text-[9px] font-bold uppercase tracking-wider text-muted">
                    {sponsoredAd.disclosure} · {sponsoredAd.sponsor_name}
                  </span>
                  <p className="text-[11.5px] font-semibold text-ink truncate mt-0.5">{sponsoredAd.headline}</p>
                </div>
                <a
                  href={sponsoredAd.target_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="px-3 py-1.5 rounded-xl bg-white border border-line hover:border-ink text-[10.5px] font-bold text-ink shrink-0"
                >
                  {sponsoredAd.cta_label}
                </a>
              </div>
            )}

            <p className="text-[10px] text-muted text-center px-2 leading-relaxed">
              {comparison.summary.transparency_notice}
            </p>
          </>
        )}
      </div>
    </section>
  );
}
