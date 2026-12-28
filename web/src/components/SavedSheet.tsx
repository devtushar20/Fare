import { Bell, Bookmark, Briefcase, Home, Plane, Route, Trash2, TrendingUp } from 'lucide-react';
import type { FareAlertItem, FavouriteRouteItem, PlaceSuggestion, SavedPlaceItem } from '../types/fare';

interface SavedSheetProps {
  savedPlaces: SavedPlaceItem[];
  favouriteRoutes: FavouriteRouteItem[];
  fareAlerts: FareAlertItem[];
  hasCurrentDest: boolean;
  hasCurrentRoute: boolean;
  isPremium: boolean;
  onApplyPlaceAsDest: (place: SavedPlaceItem) => void;
  onApplyPlaceAsPickup: (place: SavedPlaceItem) => void;
  onSaveCurrentDest: (kind: 'home' | 'work' | 'custom') => void;
  onSaveCurrentRoute: () => void;
  onRemoveSavedPlace: (id: string) => void;
  onLoadFavouriteRoute: (route: FavouriteRouteItem) => void;
  onRemoveFavouriteRoute: (id: string) => void;
  onRemoveAlert: (id: string) => void;
  onViewTrends: (pickup: PlaceSuggestion, dest: PlaceSuggestion) => void;
}

export function SavedSheet({
  savedPlaces,
  favouriteRoutes,
  fareAlerts,
  hasCurrentDest,
  hasCurrentRoute,
  isPremium,
  onApplyPlaceAsDest,
  onApplyPlaceAsPickup,
  onSaveCurrentDest,
  onSaveCurrentRoute,
  onRemoveSavedPlace,
  onLoadFavouriteRoute,
  onRemoveFavouriteRoute,
  onRemoveAlert,
  onViewTrends,
}: SavedSheetProps) {
  const iconForKind = (kind: SavedPlaceItem['place_kind']) => {
    if (kind === 'home') return <Home className="w-4 h-4" />;
    if (kind === 'work') return <Briefcase className="w-4 h-4" />;
    if (kind === 'airport') return <Plane className="w-4 h-4" />;
    return <Bookmark className="w-4 h-4" />;
  };

  return (
    <section className="bg-white rounded-[24px] sm:rounded-[26px] shadow-card border border-line/80 flex flex-col max-h-[min(60dvh,calc(100dvh-110px))] overflow-hidden pointer-events-auto">
      <div className="px-4 pt-4 pb-3 border-b border-line flex items-center justify-between gap-2 shrink-0">
        <div>
          <h2 className="font-bold text-[15px] text-ink tracking-tight">Saved & Alerts</h2>
          <p className="text-[11px] text-muted">Home, Work, favourite routes & fare alerts</p>
        </div>
        <div className="flex items-center gap-1.5">
          {hasCurrentRoute && (
            <button
              type="button"
              onClick={onSaveCurrentRoute}
              className="text-[10.5px] font-bold text-ink bg-subtle px-2.5 py-1 rounded-full hover:bg-gray-200 transition press"
            >
              + Route
            </button>
          )}
          <button
            type="button"
            disabled={!hasCurrentDest}
            onClick={() => onSaveCurrentDest('custom')}
            className={`text-[10.5px] font-bold px-2.5 py-1 rounded-full transition press ${
              hasCurrentDest
                ? 'text-brand-dark bg-brand-soft hover:bg-emerald-200/70'
                : 'text-muted bg-subtle cursor-not-allowed'
            }`}
          >
            + Place
          </button>
        </div>
      </div>

      <div className="p-3.5 overflow-y-auto space-y-3 flex-1">
        {/* Quick Home / Work Save Bar when destination is chosen */}
        {hasCurrentDest && (
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => onSaveCurrentDest('home')}
              className="flex-1 py-1.5 rounded-xl bg-subtle hover:bg-brand-soft/60 text-[11px] font-semibold text-ink flex items-center justify-center gap-1.5 transition"
            >
              <Home className="w-3.5 h-3.5 text-brand" />
              <span>Set Dest as Home</span>
            </button>
            <button
              type="button"
              onClick={() => onSaveCurrentDest('work')}
              className="flex-1 py-1.5 rounded-xl bg-subtle hover:bg-brand-soft/60 text-[11px] font-semibold text-ink flex items-center justify-center gap-1.5 transition"
            >
              <Briefcase className="w-3.5 h-3.5 text-brand" />
              <span>Set Dest as Work</span>
            </button>
          </div>
        )}

        {/* Saved Places */}
        <div className="space-y-2">
          <p className="text-[10px] font-bold uppercase tracking-wider text-muted px-0.5">Saved Places</p>
          {savedPlaces.map((loc) => (
            <div key={loc.id} className="p-3 rounded-2xl border border-line flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => onApplyPlaceAsDest(loc)}
                className="flex-1 min-w-0 text-left flex items-center gap-2.5 press"
              >
                <div className="w-8 h-8 rounded-xl bg-brand-soft text-brand-dark flex items-center justify-center shrink-0">
                  {iconForKind(loc.place_kind)}
                </div>
                <div className="min-w-0">
                  <p className="text-[12.5px] font-bold text-ink truncate">{loc.label}</p>
                  <p className="text-[11px] text-muted truncate">{loc.area}</p>
                </div>
              </button>
              <div className="flex items-center gap-1 shrink-0">
                <button
                  type="button"
                  onClick={() => onApplyPlaceAsPickup(loc)}
                  className="px-2 py-1 rounded-lg bg-subtle hover:bg-gray-200 text-[10px] font-semibold text-ink"
                >
                  Pickup
                </button>
                <button
                  type="button"
                  onClick={() => onRemoveSavedPlace(loc.id)}
                  className="w-7 h-7 rounded-full hover:bg-red-50 text-muted hover:text-red-600 flex items-center justify-center"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>

        {/* Favourite Routes */}
        {favouriteRoutes.length > 0 && (
          <div className="space-y-2 pt-1">
            <p className="text-[10px] font-bold uppercase tracking-wider text-muted px-0.5">
              Favourite Routes
            </p>
            {favouriteRoutes.map((rt) => (
              <div key={rt.id} className="p-3 rounded-2xl border border-line flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onLoadFavouriteRoute(rt)}
                  className="flex-1 min-w-0 text-left flex items-center gap-2.5 press"
                >
                  <div className="w-8 h-8 rounded-xl bg-subtle text-ink flex items-center justify-center shrink-0">
                    <Route className="w-4 h-4 text-brand" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-[12.5px] font-bold text-ink truncate">{rt.label}</p>
                    <p className="text-[10.5px] text-muted truncate">
                      {rt.pickup.name} → {rt.destination.name}
                    </p>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => onViewTrends(rt.pickup, rt.destination)}
                  title={isPremium ? 'Price Trends' : 'View Price Trends'}
                  className="px-2 py-1 rounded-lg bg-subtle hover:bg-brand-soft text-[10px] font-semibold text-ink flex items-center gap-1"
                >
                  <TrendingUp className="w-3 h-3 text-brand" />
                  <span>Trends</span>
                </button>
                <button
                  type="button"
                  onClick={() => onRemoveFavouriteRoute(rt.id)}
                  className="w-7 h-7 rounded-full hover:bg-red-50 text-muted hover:text-red-600 flex items-center justify-center"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}

        {/* Fare Alerts */}
        {fareAlerts.length > 0 && (
          <div className="space-y-2 pt-1">
            <p className="text-[10px] font-bold uppercase tracking-wider text-muted px-0.5">Fare Alerts</p>
            {fareAlerts.map((al) => (
              <div key={al.id} className="p-3 rounded-2xl border border-line flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <div className="w-8 h-8 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center shrink-0">
                    <Bell className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-[12.5px] font-bold text-ink truncate">{al.route_label}</p>
                    <p className="text-[10.5px] text-muted truncate">
                      {al.category.toUpperCase()} ≤ ₹{Math.round(al.target_max_fare_inr)}
                      {al.last_observed_fare_inr ? ` · Last ₹${Math.round(al.last_observed_fare_inr)}` : ''}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onRemoveAlert(al.id)}
                  className="w-7 h-7 rounded-full hover:bg-red-50 text-muted hover:text-red-600 flex items-center justify-center"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
