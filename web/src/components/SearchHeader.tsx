import { useEffect, useRef } from 'react';
import {
  ArrowRight,
  ArrowUpDown,
  Bookmark,
  Clock,
  Compass,
  Crosshair,
  Loader2,
  MapPin,
  Plane,
  Route,
  Search,
  User as UserIcon,
  X,
} from 'lucide-react';
import type { PlaceSuggestion, SavedPlaceItem, SearchHistoryItem, UserProfile } from '../types/fare';

export interface GpsBannerState {
  type: 'hidden' | 'loading' | 'success' | 'warn' | 'error';
  message: string;
  accuracy?: number;
  showManual?: boolean;
}

interface SearchHeaderProps {
  pickupText: string;
  destText: string;
  activeField: 'pickup' | 'dest' | null;
  suggestions: PlaceSuggestion[];
  savedPlaces: SavedPlaceItem[];
  recentSearches: SearchHistoryItem[];
  airports: PlaceSuggestion[];
  routeMeta: { distanceKm: number | null; durationMin: number | null; routingAvailable: boolean } | null;
  gpsState: GpsBannerState;
  gpsLoading: boolean;
  canCompare: boolean;
  comparingLoading: boolean;
  user: UserProfile | null;
  onFocusField: (field: 'pickup' | 'dest') => void;
  onChangeText: (field: 'pickup' | 'dest', value: string) => void;
  onClearField: (field: 'pickup' | 'dest') => void;
  onSelectSuggestion: (field: 'pickup' | 'dest', place: PlaceSuggestion) => void;
  onSwap: () => void;
  onDetectGps: () => void;
  onCompare: () => void;
  onPickOnMap: (field: 'pickup' | 'dest') => void;
  onOpenAccount: () => void;
  onCloseDropdowns: () => void;
}

export function SearchHeader({
  pickupText,
  destText,
  activeField,
  suggestions,
  savedPlaces,
  recentSearches,
  airports,
  routeMeta,
  gpsState,
  gpsLoading,
  canCompare,
  comparingLoading,
  user,
  onFocusField,
  onChangeText,
  onClearField,
  onSelectSuggestion,
  onSwap,
  onDetectGps,
  onCompare,
  onPickOnMap,
  onOpenAccount,
  onCloseDropdowns,
}: SearchHeaderProps) {
  const headerRef = useRef<HTMLElement | null>(null);
  const pickupInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (headerRef.current && !headerRef.current.contains(e.target as Node)) {
        onCloseDropdowns();
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, [onCloseDropdowns]);

  const renderDropdown = (field: 'pickup' | 'dest') => {
    if (activeField !== field) return null;

    const queryText = (field === 'pickup' ? pickupText : destText).trim();
    const showQuickChips = queryText.length < 2;

    return (
      <div className="mt-1.5 mb-2 rounded-2xl bg-white border border-line shadow-dropdown dropdown-scroll divide-y divide-line/60">
        {/* Map pin picker row */}
        <div className="px-3.5 py-2 flex items-center justify-between gap-2 bg-subtle/60">
          <button
            type="button"
            onClick={() => {
              onCloseDropdowns();
              onPickOnMap(field);
            }}
            className="text-[11.5px] font-semibold text-brand-dark hover:underline flex items-center gap-1.5"
          >
            <MapPin className="w-3.5 h-3.5" />
            <span>Set {field === 'pickup' ? 'pickup' : 'destination'} on map</span>
          </button>
          {field === 'dest' && airports.length > 0 && (
            <div className="flex items-center gap-1">
              {airports.slice(0, 2).map((ap) => (
                <button
                  key={ap.id}
                  type="button"
                  onClick={() => onSelectSuggestion('dest', ap)}
                  className="px-2 py-0.5 rounded-full bg-white border border-line hover:border-brand text-[10px] font-bold text-ink flex items-center gap-1 transition"
                >
                  <Plane className="w-2.5 h-2.5 text-brand" />
                  <span>{ap.name.includes('Terminal 2') ? 'T2' : 'T1'}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Saved Places & Recent Searches when field is blank or short */}
        {showQuickChips && savedPlaces.length > 0 && (
          <div className="px-3 py-2 space-y-1">
            <p className="text-[9.5px] font-bold uppercase tracking-wider text-muted px-0.5">Saved Places</p>
            {savedPlaces.slice(0, 3).map((sp) => (
              <button
                key={sp.id}
                type="button"
                onClick={() =>
                  onSelectSuggestion(field, {
                    id: sp.id,
                    name: sp.name,
                    area: sp.area,
                    lat: sp.lat,
                    lng: sp.lng,
                    match_type: 'saved',
                  })
                }
                className="w-full text-left px-2 py-1.5 rounded-xl hover:bg-subtle transition flex items-center gap-2.5"
              >
                <div className="w-6 h-6 rounded-lg bg-brand-soft text-brand-dark flex items-center justify-center shrink-0">
                  <Bookmark className="w-3 h-3" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-[12.5px] font-bold text-ink truncate">
                    {sp.label} · {sp.name}
                  </p>
                  <p className="text-[10.5px] text-muted truncate">{sp.area}</p>
                </div>
              </button>
            ))}
          </div>
        )}

        {showQuickChips && recentSearches.length > 0 && (
          <div className="px-3 py-2 space-y-1">
            <p className="text-[9.5px] font-bold uppercase tracking-wider text-muted px-0.5">Recent</p>
            {recentSearches.slice(0, 2).map((rec, idx) => {
              const targetLoc = field === 'pickup' ? rec.pickup : rec.destination;
              return (
                <button
                  key={`${targetLoc.name}-${idx}`}
                  type="button"
                  onClick={() => onSelectSuggestion(field, targetLoc)}
                  className="w-full text-left px-2 py-1.5 rounded-xl hover:bg-subtle transition flex items-center gap-2.5"
                >
                  <div className="w-6 h-6 rounded-lg bg-subtle text-muted flex items-center justify-center shrink-0">
                    <Clock className="w-3 h-3" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-[12.5px] font-semibold text-ink truncate">{targetLoc.name}</p>
                    <p className="text-[10.5px] text-muted truncate">{targetLoc.area}</p>
                  </div>
                </button>
              );
            })}
          </div>
        )}

        {suggestions.length === 0 ? (
          <div className="px-3.5 py-4 text-center text-xs text-muted">No matching locations found</div>
        ) : (
          suggestions.map((loc) => {
            const isExact = loc.match_type === 'exact';
            return (
              <button
                key={`${loc.id}-${loc.lat}-${loc.lng}`}
                type="button"
                onClick={() => onSelectSuggestion(field, loc)}
                className="w-full text-left px-3.5 py-2.5 hover:bg-subtle transition flex items-start gap-2.5 press"
              >
                <div
                  className={`w-7 h-7 rounded-xl ${
                    isExact ? 'bg-brand-soft text-brand-dark' : 'bg-subtle text-muted'
                  } flex items-center justify-center shrink-0 mt-0.5`}
                >
                  {isExact ? <MapPin className="w-3.5 h-3.5" /> : <Compass className="w-3.5 h-3.5" />}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[13px] font-bold text-ink truncate">{loc.name}</p>
                    <span
                      className={`text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded shrink-0 ${
                        isExact ? 'bg-brand-soft text-brand-dark' : 'bg-subtle text-muted'
                      }`}
                    >
                      {isExact
                        ? 'EXACT'
                        : `NEARBY${typeof loc.distance_km === 'number' ? ` · ${loc.distance_km} km` : ''}`}
                    </span>
                  </div>
                  <p className="text-[11px] text-muted truncate mt-0.5">{loc.area}</p>
                </div>
              </button>
            );
          })
        )}
      </div>
    );
  };

  const gpsStyleMap: Record<GpsBannerState['type'], string> = {
    hidden: 'hidden',
    loading: 'mt-2.5 px-3 py-2 rounded-xl border border-brand/25 bg-brand-soft/40 text-brand-dark text-[11px] font-medium flex items-center justify-between gap-2',
    success: 'mt-2.5 px-3 py-2 rounded-xl border border-brand/30 bg-brand-soft/55 text-brand-dark text-[11px] font-medium flex items-center justify-between gap-2',
    warn: 'mt-2.5 px-3 py-2 rounded-xl border border-amber-200 bg-amber-50 text-amber-800 text-[11px] font-medium flex items-center justify-between gap-2',
    error: 'mt-2.5 px-3 py-2 rounded-xl border border-red-200 bg-red-50 text-red-700 text-[11px] font-medium flex items-center justify-between gap-2',
  };

  return (
    <header ref={headerRef} className="fixed top-0 inset-x-0 z-30 safe-top px-2.5 sm:px-5 pointer-events-none">
      <div className="max-w-lg sm:max-w-[360px] md:max-w-[420px] sm:mx-0 mx-auto pointer-events-auto">
        <div className="fare-search-card bg-white rounded-[22px] sm:rounded-[24px] shadow-card border border-line/80 p-2.5 sm:p-4">
          {/* Brand + Route Summary + Airport Shortcut + Account */}
          <div className="fare-search-brand flex items-center justify-between gap-1.5 sm:gap-2 mb-2 sm:mb-3">
            <div className="flex items-center gap-1.5 sm:gap-2 min-w-0">
              <div className="w-6 h-6 sm:w-7 sm:h-7 rounded-full bg-brand flex items-center justify-center shadow-sm shrink-0">
                <span className="font-extrabold text-[12px] sm:text-[13px] text-white leading-none">F</span>
              </div>
              <span className="font-extrabold text-[14px] sm:text-[15px] tracking-tight text-ink">FARE</span>
              <span className="text-[10.5px] font-medium text-muted hidden sm:inline truncate">· Mumbai</span>
            </div>

            <div className="flex items-center gap-1 sm:gap-1.5 shrink-0">
              {routeMeta && (
                <div
                  className={`flex items-center gap-1 px-2 sm:px-2.5 py-0.5 sm:py-1 rounded-full border text-[10.5px] sm:text-[11px] font-semibold ${
                    routeMeta.routingAvailable && routeMeta.distanceKm !== null
                      ? 'bg-subtle border-line text-ink'
                      : 'bg-amber-50 border-amber-200 text-amber-800'
                  }`}
                >
                  <Route className={`w-3 h-3 ${routeMeta.routingAvailable ? 'text-brand' : 'text-amber-600'}`} />
                  <span>
                    {routeMeta.routingAvailable && routeMeta.distanceKm !== null
                      ? `${routeMeta.distanceKm} km · ~${routeMeta.durationMin ?? '—'}m`
                      : 'Route unavailable'}
                  </span>
                </div>
              )}

              {airports[0] && !routeMeta && (
                <button
                  type="button"
                  onClick={() => onSelectSuggestion('dest', airports[0])}
                  title="Airport Mode: Set CSMIA T2"
                  className="px-2 sm:px-2.5 py-0.5 sm:py-1 rounded-full bg-subtle hover:bg-brand-soft/60 border border-line text-[10px] sm:text-[10.5px] font-semibold text-ink flex items-center gap-1 transition"
                >
                  <Plane className="w-3 h-3 text-brand" />
                  <span>Airport</span>
                </button>
              )}

              <button
                type="button"
                onClick={onOpenAccount}
                title={user ? `${user.full_name} (${user.tier.toUpperCase()})` : 'Account & Privacy'}
                className={`w-7 h-7 rounded-full border flex items-center justify-center transition press ${
                  user
                    ? 'bg-brand-soft border-brand/40 text-brand-dark font-bold text-[11px]'
                    : 'bg-subtle border-line text-ink hover:bg-gray-200'
                }`}
              >
                {user ? user.full_name.slice(0, 1).toUpperCase() : <UserIcon className="w-3.5 h-3.5" />}
              </button>
            </div>
          </div>

          {/* Stacked One-Page Pickup & Destination Fields */}
          <div className="relative">
            {/* PICKUP */}
            <div className="relative">
              <div className="fare-input-box flex items-center gap-2 rounded-[14px] sm:rounded-2xl bg-subtle border border-transparent focus-within:bg-white focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/15 px-2.5 sm:px-3 py-2 sm:py-2.5 transition">
                <span className="w-2 h-2 sm:w-2.5 sm:h-2.5 rounded-full bg-brand ring-4 ring-brand-soft shrink-0" />
                <Search className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-muted shrink-0" />
                <input
                  ref={pickupInputRef}
                  type="text"
                  autoComplete="off"
                  placeholder="Pickup location"
                  value={pickupText}
                  onFocus={() => onFocusField('pickup')}
                  onChange={(e) => onChangeText('pickup', e.target.value)}
                  className="w-full bg-transparent text-[13px] sm:text-[13.5px] font-medium text-ink placeholder:text-muted outline-none min-w-0 pr-0.5"
                />
                {pickupText.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onClearField('pickup')}
                    title="Clear pickup"
                    className="w-6 h-6 rounded-full hover:bg-gray-200 text-muted flex items-center justify-center shrink-0 transition"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                )}
                <button
                  type="button"
                  disabled={gpsLoading}
                  onClick={onDetectGps}
                  title="Detect precise GPS location"
                  className="w-7 h-7 rounded-full bg-white border border-line hover:border-brand text-brand flex items-center justify-center shrink-0 transition press"
                >
                  {gpsLoading ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Crosshair className="w-3.5 h-3.5" />
                  )}
                </button>
              </div>
              {renderDropdown('pickup')}
            </div>

            {/* SWAP */}
            <div className="relative h-1.5 sm:h-2 flex items-center justify-end pr-10 sm:pr-11 z-10">
              <button
                type="button"
                onClick={onSwap}
                title="Swap pickup and destination"
                className="w-7 h-7 rounded-full bg-white border border-line shadow-sm hover:bg-subtle text-ink flex items-center justify-center transition press"
              >
                <ArrowUpDown className="w-3.5 h-3.5" />
              </button>
            </div>

            {/* DESTINATION */}
            <div className="relative">
              <div className="fare-input-box flex items-center gap-2 rounded-[14px] sm:rounded-2xl bg-subtle border border-transparent focus-within:bg-white focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/15 px-2.5 sm:px-3 py-2 sm:py-2.5 transition">
                <span className="w-2 h-2 sm:w-2.5 sm:h-2.5 rounded-[3px] bg-ink ring-4 ring-gray-200 shrink-0" />
                <Search className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-muted shrink-0" />
                <input
                  type="text"
                  autoComplete="off"
                  placeholder="Where are you going?"
                  value={destText}
                  onFocus={() => onFocusField('dest')}
                  onChange={(e) => onChangeText('dest', e.target.value)}
                  className="w-full bg-transparent text-[13px] sm:text-[13.5px] font-medium text-ink placeholder:text-muted outline-none min-w-0 pr-0.5"
                />
                {destText.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onClearField('dest')}
                    title="Clear destination"
                    className="w-6 h-6 rounded-full hover:bg-gray-200 text-muted flex items-center justify-center shrink-0 transition"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
              {renderDropdown('dest')}
            </div>
          </div>

          {/* Inline GPS Status Banner */}
          {gpsState.type !== 'hidden' && (
            <div className={gpsStyleMap[gpsState.type]}>
              <div className="flex items-center gap-1.5 min-w-0">
                <span
                  className={`w-2 h-2 rounded-full shrink-0 ${
                    gpsState.type === 'loading'
                      ? 'bg-brand animate-pulse'
                      : gpsState.type === 'success'
                        ? 'bg-brand'
                        : gpsState.type === 'warn'
                          ? 'bg-amber-500'
                          : 'bg-red-500'
                  }`}
                />
                <span className="truncate">{gpsState.message}</span>
                {typeof gpsState.accuracy === 'number' && Number.isFinite(gpsState.accuracy) && (
                  <span className="shrink-0 px-1.5 py-0.5 rounded-full bg-white/80 border border-current/20 text-[9.5px] font-bold">
                    ±{Math.round(gpsState.accuracy)}m
                  </span>
                )}
              </div>
              {gpsState.showManual && (
                <button
                  type="button"
                  onClick={() => {
                    pickupInputRef.current?.focus();
                    pickupInputRef.current?.select();
                  }}
                  className="shrink-0 font-bold underline whitespace-nowrap"
                >
                  Enter manually
                </button>
              )}
            </div>
          )}

          {/* Compare CTA */}
          <button
            type="button"
            disabled={!canCompare || comparingLoading}
            onClick={onCompare}
            className={`fare-compare-cta w-full mt-2 sm:mt-3 py-2.5 sm:py-3 rounded-[14px] sm:rounded-2xl font-bold text-[13px] sm:text-[13.5px] transition flex items-center justify-center gap-2 ${
              canCompare
                ? 'bg-brand hover:bg-brand-dark text-white shadow-sm press cursor-pointer'
                : 'bg-gray-200 text-gray-500 cursor-not-allowed'
            }`}
          >
            {comparingLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Fetching Quotes…</span>
              </>
            ) : (
              <>
                <span>Compare Rides</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
