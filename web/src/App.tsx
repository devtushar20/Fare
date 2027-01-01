import { useCallback, useEffect, useRef, useState } from 'react';
import {
  clearUserHistory,
  compareNearbyPickups,
  compareRides,
  createFareAlert,
  createFavouriteRoute,
  createSavedPlace,
  deleteAccount,
  deleteFareAlert,
  deleteFavouriteRoute,
  deleteSavedPlace,
  exportMyData,
  fetchAirports,
  fetchFareAlerts,
  fetchFavouriteRoutes,
  fetchMe,
  fetchPriceTrends,
  fetchRoute,
  fetchSavedPlaces,
  fetchSponsoredSlot,
  fetchUserHistory,
  getAuthToken,
  loginUser,
  recordUserHistory,
  registerUser,
  reverseGeocode,
  searchLocations,
  setAuthToken,
  trackAnalyticsEvent,
  trackReferralRedirect,
  updateConsents,
  upgradeToPremium,
} from './api/client';
import { AccountModal } from './components/AccountModal';
import { BottomNav } from './components/BottomNav';
import { CompareSheet } from './components/CompareSheet';
import { FareMap, type MapSafePadding } from './components/FareMap';
import { HandoffModal } from './components/HandoffModal';
import { HistorySheet } from './components/HistorySheet';
import { PriceTrendsModal, type PriceTrendsData } from './components/PriceTrendsModal';
import { SavedSheet } from './components/SavedSheet';
import { type GpsBannerState, SearchHeader } from './components/SearchHeader';
import type {
  ComparisonResponse,
  FareAlertItem,
  FavouriteRouteItem,
  NavTab,
  NearbyPickupResponse,
  PlaceSuggestion,
  RideCategory,
  RideQuote,
  RouteResult,
  SavedPlaceItem,
  SearchHistoryItem,
  SortMode,
  SponsoredAdSlot,
  UserProfile,
} from './types/fare';

const DEFAULT_PICKUP: PlaceSuggestion = {
  id: 'hiranandani',
  name: 'Powai, Hiranandani Gardens',
  area: 'Powai, Mumbai 400076',
  lat: 19.1197,
  lng: 72.9051,
  match_type: 'exact',
};

const DEFAULT_SAVED_PLACES: SavedPlaceItem[] = [
  {
    id: 'bkc-default',
    label: 'BKC Office Hub',
    place_kind: 'work',
    name: 'BKC (Bandra Kurla Complex) G Block',
    area: 'G Block, Bandra East, Mumbai 400051',
    lat: 19.0653,
    lng: 72.8687,
  },
  {
    id: 't2-default',
    label: 'Mumbai Airport T2',
    place_kind: 'airport',
    name: 'Mumbai Airport Terminal 2 (CSMIA T2)',
    area: 'Sahar, Andheri East, Mumbai 400099',
    lat: 19.0974,
    lng: 72.8745,
  },
];

export function App() {
  const [pickup, setPickup] = useState<PlaceSuggestion | null>(DEFAULT_PICKUP);
  const [destination, setDestination] = useState<PlaceSuggestion | null>(null);
  const [pickupText, setPickupText] = useState(DEFAULT_PICKUP.name);
  const [destText, setDestText] = useState('');

  const [activeField, setActiveField] = useState<'pickup' | 'dest' | null>(null);
  const [suggestions, setSuggestions] = useState<PlaceSuggestion[]>([]);
  const [airports, setAirports] = useState<PlaceSuggestion[]>([]);

  const [gpsLocation, setGpsLocation] = useState<{ lat: number; lng: number; accuracy: number } | null>(null);
  const [gpsState, setGpsState] = useState<GpsBannerState>({ type: 'hidden', message: '' });
  const [gpsLoading, setGpsLoading] = useState(false);

  const [isSatellite, setIsSatellite] = useState(true);
  const [mapPickTarget, setMapPickTarget] = useState<'pickup' | 'dest' | null>(null);
  const [routeData, setRouteData] = useState<RouteResult | null>(null);
  const [routeLoading, setRouteLoading] = useState(false);
  const [selectedRouteIndex, setSelectedRouteIndex] = useState(0);

  const [activeTab, setActiveTab] = useState<NavTab>('home');
  const [activeCategory, setActiveCategory] = useState<RideCategory>('all');
  const [activeSort, setActiveSort] = useState<SortMode>('price_asc');
  const [includeEstimates, setIncludeEstimates] = useState(true);

  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [comparingLoading, setComparingLoading] = useState(false);
  const [nearbyPickups, setNearbyPickups] = useState<NearbyPickupResponse | null>(null);
  const [nearbyLoading, setNearbyLoading] = useState(false);

  const [handoffQuote, setHandoffQuote] = useState<RideQuote | null>(null);
  const [accountOpen, setAccountOpen] = useState(false);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [guestConsents, setGuestConsents] = useState<Record<string, boolean>>({
    location_search: true,
    history_retention: true,
    analytics: true,
  });

  const [savedPlaces, setSavedPlaces] = useState<SavedPlaceItem[]>(() => {
    try {
      const raw = localStorage.getItem('fare_saved_places_v3');
      return raw ? (JSON.parse(raw) as SavedPlaceItem[]) : DEFAULT_SAVED_PLACES;
    } catch {
      return DEFAULT_SAVED_PLACES;
    }
  });
  const [favouriteRoutes, setFavouriteRoutes] = useState<FavouriteRouteItem[]>(() => {
    try {
      const raw = localStorage.getItem('fare_fav_routes_v3');
      return raw ? (JSON.parse(raw) as FavouriteRouteItem[]) : [];
    } catch {
      return [];
    }
  });
  const [history, setHistory] = useState<SearchHistoryItem[]>(() => {
    try {
      const raw = localStorage.getItem('fare_history_v3');
      return raw ? (JSON.parse(raw) as SearchHistoryItem[]) : [];
    } catch {
      return [];
    }
  });
  const [fareAlerts, setFareAlerts] = useState<FareAlertItem[]>([]);
  const [sponsoredAd, setSponsoredAd] = useState<SponsoredAdSlot | null>(null);
  const [trendsData, setTrendsData] = useState<PriceTrendsData | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [safePadding, setSafePadding] = useState<MapSafePadding>({
    top: 200,
    bottom: 70,
    leftPanelWidth: 0,
  });

  const appRootRef = useRef<HTMLDivElement | null>(null);
  const searchTimerRef = useRef<number | null>(null);
  const gpsWatchRef = useRef<number | null>(null);
  const gpsTimeoutRef = useRef<number | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  // Dynamically measure rendered top search panel & bottom nav bounds for exact map framing
  useEffect(() => {
    const measureChrome = () => {
      const root = appRootRef.current;
      if (!root) return;
      const cardEl = root.querySelector('.fare-search-card');
      const navPillEl = root.querySelector('nav .glass-light');
      const cardRect = cardEl?.getBoundingClientRect();
      const navRect = navPillEl?.getBoundingClientRect();
      const vw = window.innerWidth;
      const vh = window.visualViewport?.height || window.innerHeight;

      const top = cardRect ? Math.ceil(cardRect.bottom) : 196;
      const bottom = navRect ? Math.ceil(Math.max(60, vh - navRect.top)) : 70;
      const leftPanelWidth = vw >= 640 && cardRect ? Math.ceil(cardRect.right) : 0;

      setSafePadding((prev) =>
        prev.top === top && prev.bottom === bottom && prev.leftPanelWidth === leftPanelWidth
          ? prev
          : { top, bottom, leftPanelWidth },
      );
    };

    measureChrome();
    const ro = new ResizeObserver(measureChrome);
    if (appRootRef.current) {
      const cardEl = appRootRef.current.querySelector('.fare-search-card');
      const navPillEl = appRootRef.current.querySelector('nav .glass-light');
      if (cardEl) ro.observe(cardEl);
      if (navPillEl) ro.observe(navPillEl);
    }
    window.addEventListener('resize', measureChrome);
    window.visualViewport?.addEventListener('resize', measureChrome);
    return () => {
      ro.disconnect();
      window.removeEventListener('resize', measureChrome);
      window.visualViewport?.removeEventListener('resize', measureChrome);
    };
  }, [activeField, gpsState.type, routeData]);

  const notify = useCallback((msg: string) => {
    setToastMsg(msg);
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(() => setToastMsg(null), 2600);
  }, []);

  // Load initial airports, sponsored slot, and authenticated profile if token stored
  useEffect(() => {
    fetchAirports()
      .then((res) => setAirports(res.airports))
      .catch(() => {});
    fetchSponsoredSlot()
      .then((res) => setSponsoredAd(res.ad))
      .catch(() => {});

    if (getAuthToken()) {
      fetchMe()
        .then(async (profile) => {
          setUser(profile);
          const [sp, fr, hist, al] = await Promise.all([
            fetchSavedPlaces(),
            fetchFavouriteRoutes(),
            fetchUserHistory(),
            fetchFareAlerts(),
          ]);
          setSavedPlaces(sp.places);
          setFavouriteRoutes(fr.routes);
          setHistory(hist.history);
          setFareAlerts(al.alerts);
        })
        .catch(() => {
          setAuthToken(null);
        });
    }
  }, []);

  // Keep real road route preview synced whenever pickup or destination changes
  useEffect(() => {
    if (!pickup || !destination) {
      setRouteData(null);
      setRouteLoading(false);
      setSelectedRouteIndex(0);
      return;
    }
    let cancelled = false;
    setRouteData(null);
    setSelectedRouteIndex(0);
    setRouteLoading(true);
    fetchRoute(pickup.lat, pickup.lng, destination.lat, destination.lng)
      .then((res) => {
        if (cancelled) return;
        setRouteData(res);
      })
      .catch(() => {
        if (cancelled) return;
        setRouteData({
          routing_available: false,
          route_source: 'routing_unavailable',
          status_message: 'Road routing service unavailable.',
          distance_km: null,
          duration_min: null,
          geometry: null,
          polyline: [],
          alternatives: [],
        });
      })
      .finally(() => {
        if (!cancelled) setRouteLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [pickup, destination]);

  const activeRouteOption =
    routeData?.routing_available && selectedRouteIndex > 0
      ? routeData.alternatives[selectedRouteIndex - 1]
      : null;
  const routeMeta = routeData
    ? {
        routingAvailable: routeData.routing_available,
        distanceKm: activeRouteOption ? activeRouteOption.distance_km : routeData.distance_km,
        durationMin: activeRouteOption ? activeRouteOption.duration_min : routeData.duration_min,
      }
    : null;

  const loadSuggestions = useCallback(
    async (q: string) => {
      const anchor = pickup || DEFAULT_PICKUP;
      try {
        const res = await searchLocations(q, anchor.lat, anchor.lng);
        setSuggestions(res.results);
      } catch {
        setSuggestions([]);
      }
    },
    [pickup],
  );

  const handleFocusField = (field: 'pickup' | 'dest') => {
    setActiveField(field);
    const val = field === 'pickup' ? pickupText : destText;
    void loadSuggestions(val);
  };

  const handleChangeText = (field: 'pickup' | 'dest', value: string) => {
    setActiveField(field);
    if (field === 'pickup') {
      setPickupText(value);
      if (pickup && value !== pickup.name) setPickup(null);
    } else {
      setDestText(value);
      if (destination && value !== destination.name) setDestination(null);
    }
    if (searchTimerRef.current) window.clearTimeout(searchTimerRef.current);
    searchTimerRef.current = window.setTimeout(() => {
      void loadSuggestions(value);
    }, 220);
  };

  const handleClearField = (field: 'pickup' | 'dest') => {
    if (field === 'pickup') {
      setPickupText('');
      setPickup(null);
      setGpsState({ type: 'hidden', message: '' });
    } else {
      setDestText('');
      setDestination(null);
    }
    setComparison(null);
  };

  const handleSelectSuggestion = (field: 'pickup' | 'dest', place: PlaceSuggestion) => {
    if (field === 'pickup') {
      setPickup(place);
      setPickupText(place.name);
      setGpsState({ type: 'hidden', message: '' });
    } else {
      setDestination(place);
      setDestText(place.name);
    }
    setActiveField(null);
    setNearbyPickups(null);
  };

  const handleSwap = () => {
    const prevP = pickup;
    const prevD = destination;
    const prevPT = pickupText;
    const prevDT = destText;
    setPickup(prevD);
    setDestination(prevP);
    setPickupText(prevDT);
    setDestText(prevPT);
    setActiveField(null);
    setGpsState({ type: 'hidden', message: '' });
    notify('Swapped pickup & destination');
  };

  const stopGpsWatch = useCallback(() => {
    if (gpsWatchRef.current !== null && navigator.geolocation) {
      navigator.geolocation.clearWatch(gpsWatchRef.current);
      gpsWatchRef.current = null;
    }
    if (gpsTimeoutRef.current !== null) {
      window.clearTimeout(gpsTimeoutRef.current);
      gpsTimeoutRef.current = null;
    }
    setGpsLoading(false);
  }, []);

  const handleDetectGps = useCallback(() => {
    if (!navigator.geolocation) {
      setGpsState({ type: 'error', message: 'Geolocation unavailable in this browser.', showManual: true });
      return;
    }
    stopGpsWatch();
    setGpsLoading(true);
    setGpsState({ type: 'loading', message: 'Detecting your precise location…' });

    let bestFix: { lat: number; lng: number; accuracy: number } | null = null;

    const finalize = async () => {
      stopGpsWatch();
      if (!bestFix) return;
      setGpsLocation(bestFix);
      try {
        const rev = await reverseGeocode(bestFix.lat, bestFix.lng);
        const gpsPlace: PlaceSuggestion = {
          id: `gps-${Date.now()}`,
          name: rev.name,
          area: rev.area,
          lat: bestFix.lat,
          lng: bestFix.lng,
          isGps: true,
          accuracy: bestFix.accuracy,
        };
        setPickup(gpsPlace);
        setPickupText(gpsPlace.name);
        setActiveField(null);
        setGpsState(
          bestFix.accuracy > 60
            ? {
                type: 'warn',
                message: `Low GPS accuracy (~${Math.round(bestFix.accuracy)}m) — drag pin or edit`,
                accuracy: bestFix.accuracy,
                showManual: true,
              }
            : {
                type: 'success',
                message: `Current location detected (±${Math.round(bestFix.accuracy)}m)`,
                accuracy: bestFix.accuracy,
              },
        );
        notify('Current location detected');
      } catch {
        setGpsState({
          type: 'warn',
          message: 'Address lookup failed — tap to edit manually',
          accuracy: bestFix.accuracy,
          showManual: true,
        });
      }
    };

    gpsWatchRef.current = navigator.geolocation.watchPosition(
      (pos) => {
        const fix = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        };
        if (!bestFix || fix.accuracy < bestFix.accuracy) bestFix = fix;
        setGpsLocation(bestFix);

        if (fix.accuracy <= 35) {
          void finalize();
        } else {
          setGpsState({ type: 'loading', message: 'Improving location accuracy…', accuracy: fix.accuracy });
          if (gpsTimeoutRef.current === null) {
            gpsTimeoutRef.current = window.setTimeout(() => void finalize(), 7500);
          }
        }
      },
      (err) => {
        stopGpsWatch();
        if (err.code === 1) {
          setGpsState({
            type: 'error',
            message: 'Location permission denied. Enable GPS or enter pickup manually.',
            showManual: true,
          });
        } else {
          setGpsState({
            type: 'warn',
            message: 'GPS unavailable or timed out. Enter manually.',
            showManual: true,
          });
        }
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 },
    );
  }, [notify, stopGpsWatch]);

  const handlePickupPinAdjust = useCallback(
    async (lat: number, lng: number) => {
      setGpsState({ type: 'loading', message: 'Updating pickup address…' });
      try {
        const rev = await reverseGeocode(lat, lng);
        const adjusted: PlaceSuggestion = {
          id: `pin-p-${Date.now()}`,
          name: rev.name,
          area: rev.area,
          lat,
          lng,
        };
        setPickup(adjusted);
        setPickupText(adjusted.name);
        setGpsState({ type: 'success', message: 'Pickup updated from map' });
        notify('Pickup adjusted on map');
      } catch {
        setPickup({ id: `pin-p-${Date.now()}`, name: `${lat.toFixed(4)}, ${lng.toFixed(4)}`, area: 'Mumbai', lat, lng });
        setPickupText(`${lat.toFixed(4)}, ${lng.toFixed(4)}`);
      }
    },
    [notify],
  );

  const handleDestPinAdjust = useCallback(
    async (lat: number, lng: number) => {
      try {
        const rev = await reverseGeocode(lat, lng);
        const adjusted: PlaceSuggestion = {
          id: `pin-d-${Date.now()}`,
          name: rev.name,
          area: rev.area,
          lat,
          lng,
        };
        setDestination(adjusted);
        setDestText(adjusted.name);
        notify('Destination updated from map');
      } catch {
        setDestination({ id: `pin-d-${Date.now()}`, name: `${lat.toFixed(4)}, ${lng.toFixed(4)}`, area: 'Mumbai', lat, lng });
        setDestText(`${lat.toFixed(4)}, ${lng.toFixed(4)}`);
      }
    },
    [notify],
  );

  const executeCompare = useCallback(
    async (
      customPickup?: PlaceSuggestion,
      customDest?: PlaceSuggestion,
      cat: RideCategory = activeCategory,
      sort: SortMode = activeSort,
      est: boolean = includeEstimates,
    ) => {
      const p = customPickup || pickup;
      const d = customDest || destination;
      if (!p || !d) return;

      setComparingLoading(true);
      setActiveField(null);
      try {
        const res = await compareRides({
          pickup: p,
          destination: d,
          category: cat,
          sort_by: sort,
          include_estimates: est,
        });
        setComparison(res);
        setRouteData(res.route);
        setSelectedRouteIndex(0);
        setActiveTab('compare');

        const cheapest = res.recommendations.cheapest_comparable;
        const allowHistory = user ? user.consents.history_retention !== false : guestConsents.history_retention;
        if (allowHistory) {
          const histItem: SearchHistoryItem = {
            pickup: p,
            destination: d,
            distance_km: res.route.distance_km,
            duration_min: res.route.duration_min,
            lowest_fare_inr: cheapest?.fare ?? null,
            cheapest_provider: cheapest?.provider_name ?? null,
          };
          setHistory((prev) => {
            const filtered = prev.filter(
              (x) => !(x.pickup.name === p.name && x.destination.name === d.name),
            );
            const next = [histItem, ...filtered].slice(0, 15);
            try {
              localStorage.setItem('fare_history_v3', JSON.stringify(next));
            } catch {
              // ignore
            }
            return next;
          });
          if (user) {
            void recordUserHistory(histItem).catch(() => {});
          }
        }
        void trackAnalyticsEvent('compare_triggered', {
          category: cat,
          distance_km: res.route.distance_km,
        });
      } catch (err) {
        notify(err instanceof Error ? err.message : 'Unable to compare rides');
      } finally {
        setComparingLoading(false);
      }
    },
    [activeCategory, activeSort, destination, guestConsents.history_retention, includeEstimates, notify, pickup, user],
  );

  const handleLoadNearbyPickups = async () => {
    if (!pickup || !destination) return;
    setNearbyLoading(true);
    try {
      const res = await compareNearbyPickups({
        pickup,
        destination,
        category: activeCategory,
        include_estimates: includeEstimates,
      });
      setNearbyPickups(res);
    } catch {
      notify('Could not evaluate nearby pickups');
    } finally {
      setNearbyLoading(false);
    }
  };

  const handleSwitchPickup = (altPickup: PlaceSuggestion) => {
    setPickup(altPickup);
    setPickupText(altPickup.name);
    setNearbyPickups(null);
    notify(`Switched pickup to ${altPickup.name}`);
    void executeCompare(altPickup, destination || undefined);
  };

  const handleShareComparison = async () => {
    if (!comparison) return;
    const best = comparison.recommendations.cheapest_comparable;
    const shareText = `FARE Ride Comparison (${comparison.route.pickup.name} → ${comparison.route.destination.name}, ${comparison.route.distance_km} km)\n${
      best ? `Best Option: ${best.ride_name} ₹${Math.round(best.fare || 0)} (${best.is_live ? 'Live' : 'Estimate'})` : 'Check options on FARE'
    }${comparison.share_code ? `\nShare Code: ${comparison.share_code}` : ''}`;
    try {
      await navigator.clipboard.writeText(shareText);
      notify(comparison.share_code ? `Copied comparison (${comparison.share_code})` : 'Comparison copied');
    } catch {
      notify('Share ready');
    }
  };

  const handleCreateFareAlert = async () => {
    if (!pickup || !destination) return;
    if (!user) {
      notify('Sign in from Account to enable Fare Alerts');
      setAccountOpen(true);
      return;
    }
    const bestFare = comparison?.recommendations.cheapest_comparable?.fare || 200;
    const target = Math.max(20, Math.round(bestFare * 0.9));
    try {
      const created = await createFareAlert({
        route_label: `${pickup.name} → ${destination.name}`,
        pickup_name: pickup.name,
        pickup_lat: pickup.lat,
        pickup_lng: pickup.lng,
        dest_name: destination.name,
        dest_lat: destination.lat,
        dest_lng: destination.lng,
        category: activeCategory === 'all' ? 'auto' : activeCategory,
        target_max_fare_inr: target,
      });
      setFareAlerts((prev) => [created, ...prev]);
      notify(`Fare alert set for ≤ ₹${target}`);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Unable to save alert');
    }
  };

  const handleTrackAndLaunch = async (quote: RideQuote, mode: 'app' | 'web') => {
    const dl = quote.booking_deep_link;
    try {
      await trackReferralRedirect({
        provider_id: quote.provider_id,
        category: quote.ride_category,
        ride_name: quote.ride_name,
        quoted_fare: quote.fare,
        quote_type: quote.quote_type,
        platform: 'web',
      });
    } catch {
      // non-blocking
    }
    setHandoffQuote(null);
    if (mode === 'web') {
      window.open(dl.web_fallback, '_blank', 'noopener,noreferrer');
      notify(`Opened ${quote.provider_name} web fallback`);
      return;
    }
    notify(`Launching ${quote.provider_name}…`);
    const openedAt = Date.now();
    window.location.href = dl.app_uri;
    window.setTimeout(() => {
      if (document.visibilityState === 'visible' && Date.now() - openedAt < 2200) {
        window.open(dl.universal_link || dl.web_fallback, '_blank', 'noopener,noreferrer');
      }
    }, 1200);
  };

  const savePlacesLocally = (next: SavedPlaceItem[]) => {
    setSavedPlaces(next);
    try {
      localStorage.setItem('fare_saved_places_v3', JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const handleSaveCurrentDest = async (kind: 'home' | 'work' | 'custom') => {
    if (!destination) {
      notify('Select a destination first');
      return;
    }
    const label = kind === 'home' ? 'Home' : kind === 'work' ? 'Work' : destination.name;
    if (user) {
      try {
        const created = await createSavedPlace({
          label,
          place_kind: kind,
          name: destination.name,
          area: destination.area,
          lat: destination.lat,
          lng: destination.lng,
        });
        setSavedPlaces((prev) => [created, ...prev]);
        notify(`Saved ${label}`);
        return;
      } catch (err) {
        notify(err instanceof Error ? err.message : 'Save failed');
        return;
      }
    }
    const newItem: SavedPlaceItem = {
      id: `local-${Date.now()}`,
      label,
      place_kind: kind,
      name: destination.name,
      area: destination.area,
      lat: destination.lat,
      lng: destination.lng,
    };
    savePlacesLocally([newItem, ...savedPlaces.filter((x) => x.label !== label)]);
    notify(`Saved ${label}`);
  };

  return (
    <div ref={appRootRef} className="relative w-full h-[100dvh] min-h-0 overflow-hidden">
      <FareMap
        pickup={pickup}
        destination={destination}
        gpsLocation={gpsLocation}
        routeData={routeData}
        routeLoading={routeLoading}
        selectedRouteIndex={selectedRouteIndex}
        isSatellite={isSatellite}
        mapPickTarget={mapPickTarget}
        safePadding={safePadding}
        onSelectRouteIndex={(idx) => {
          setSelectedRouteIndex(idx);
          notify(idx === 0 ? 'Selected primary road route' : `Selected alternative route ${idx}`);
        }}
        onToggleLayer={() => {
          setIsSatellite((prev) => !prev);
          notify(isSatellite ? 'Switched to Street Map' : 'Switched to Satellite View');
        }}
        onSetSatellite={setIsSatellite}
        onMapPickTargetChange={setMapPickTarget}
        onPickupDrag={(lat, lng) => void handlePickupPinAdjust(lat, lng)}
        onDestDrag={(lat, lng) => void handleDestPinAdjust(lat, lng)}
        onNotify={notify}
      />

      <SearchHeader
        pickupText={pickupText}
        destText={destText}
        activeField={activeField}
        suggestions={suggestions}
        savedPlaces={savedPlaces}
        recentSearches={history}
        airports={airports}
        routeMeta={routeMeta}
        gpsState={gpsState}
        gpsLoading={gpsLoading}
        canCompare={Boolean(pickup && destination)}
        comparingLoading={comparingLoading}
        user={user}
        onFocusField={handleFocusField}
        onChangeText={handleChangeText}
        onClearField={handleClearField}
        onSelectSuggestion={handleSelectSuggestion}
        onSwap={handleSwap}
        onDetectGps={handleDetectGps}
        onCompare={() => void executeCompare()}
        onPickOnMap={(target) => {
          setMapPickTarget(target);
          notify(`Tap map to place ${target === 'pickup' ? 'Pickup' : 'Destination'}`);
        }}
        onOpenAccount={() => setAccountOpen(true)}
        onCloseDropdowns={() => setActiveField(null)}
      />

      {/* Bottom Sheets */}
      <main className="fixed z-30 bottom-[82px] sm:bottom-[84px] inset-x-2.5 sm:inset-x-auto sm:left-5 sm:w-[360px] md:w-[420px] pointer-events-none">
        {activeTab === 'compare' && (
          <CompareSheet
            comparison={comparison}
            nearbyPickups={nearbyPickups}
            nearbyLoading={nearbyLoading}
            activeCategory={activeCategory}
            activeSort={activeSort}
            includeEstimates={includeEstimates}
            sponsoredAd={sponsoredAd}
            isPremiumUser={user?.tier === 'premium'}
            onSelectCategory={(cat) => {
              setActiveCategory(cat);
              void executeCompare(undefined, undefined, cat, activeSort, includeEstimates);
            }}
            onSelectSort={(sort) => {
              setActiveSort(sort);
              void executeCompare(undefined, undefined, activeCategory, sort, includeEstimates);
            }}
            onToggleIncludeEstimates={() => {
              const next = !includeEstimates;
              setIncludeEstimates(next);
              void executeCompare(undefined, undefined, activeCategory, activeSort, next);
            }}
            onEdit={() => setActiveTab('home')}
            onOpenHandoff={setHandoffQuote}
            onLoadNearbyPickups={() => void handleLoadNearbyPickups()}
            onSwitchPickup={handleSwitchPickup}
            onShareComparison={() => void handleShareComparison()}
            onCreateFareAlert={() => void handleCreateFareAlert()}
          />
        )}

        {activeTab === 'history' && (
          <HistorySheet
            history={history}
            onReload={(item) => {
              setPickup(item.pickup);
              setDestination(item.destination);
              setPickupText(item.pickup.name);
              setDestText(item.destination.name);
              void executeCompare(item.pickup, item.destination);
            }}
            onClear={() => {
              setHistory([]);
              try {
                localStorage.removeItem('fare_history_v3');
              } catch {
                // ignore
              }
              if (user) void clearUserHistory().catch(() => {});
              notify('History cleared');
            }}
          />
        )}

        {activeTab === 'saved' && (
          <SavedSheet
            savedPlaces={savedPlaces}
            favouriteRoutes={favouriteRoutes}
            fareAlerts={fareAlerts}
            hasCurrentDest={Boolean(destination)}
            hasCurrentRoute={Boolean(pickup && destination)}
            isPremium={user?.tier === 'premium'}
            onApplyPlaceAsDest={(sp) => {
              const place: PlaceSuggestion = {
                id: sp.id,
                name: sp.name,
                area: sp.area,
                lat: sp.lat,
                lng: sp.lng,
              };
              setDestination(place);
              setDestText(place.name);
              setActiveTab('home');
              notify(`Destination set to ${sp.label}`);
            }}
            onApplyPlaceAsPickup={(sp) => {
              const place: PlaceSuggestion = {
                id: sp.id,
                name: sp.name,
                area: sp.area,
                lat: sp.lat,
                lng: sp.lng,
              };
              setPickup(place);
              setPickupText(place.name);
              setActiveTab('home');
              notify(`Pickup set to ${sp.label}`);
            }}
            onSaveCurrentDest={(kind) => void handleSaveCurrentDest(kind)}
            onSaveCurrentRoute={async () => {
              if (!pickup || !destination) return;
              const label = `${pickup.name} → ${destination.name}`;
              if (user) {
                const created = await createFavouriteRoute({ label, pickup, destination });
                setFavouriteRoutes((prev) => [created, ...prev]);
              } else {
                const item: FavouriteRouteItem = {
                  id: `fr-${Date.now()}`,
                  label,
                  pickup,
                  destination,
                };
                const next = [item, ...favouriteRoutes];
                setFavouriteRoutes(next);
                try {
                  localStorage.setItem('fare_fav_routes_v3', JSON.stringify(next));
                } catch {
                  // ignore
                }
              }
              notify('Saved favourite route');
            }}
            onRemoveSavedPlace={async (id) => {
              if (user) await deleteSavedPlace(id).catch(() => {});
              savePlacesLocally(savedPlaces.filter((x) => x.id !== id));
            }}
            onLoadFavouriteRoute={(rt) => {
              setPickup(rt.pickup);
              setDestination(rt.destination);
              setPickupText(rt.pickup.name);
              setDestText(rt.destination.name);
              void executeCompare(rt.pickup, rt.destination);
            }}
            onRemoveFavouriteRoute={async (id) => {
              if (user) await deleteFavouriteRoute(id).catch(() => {});
              const next = favouriteRoutes.filter((x) => x.id !== id);
              setFavouriteRoutes(next);
              try {
                localStorage.setItem('fare_fav_routes_v3', JSON.stringify(next));
              } catch {
                // ignore
              }
            }}
            onRemoveAlert={async (id) => {
              await deleteFareAlert(id).catch(() => {});
              setFareAlerts((prev) => prev.filter((a) => a.id !== id));
            }}
            onViewTrends={async (p, d) => {
              try {
                const t = await fetchPriceTrends(p.name, d.name);
                setTrendsData(t);
              } catch {
                notify('Could not load route price trends');
              }
            }}
          />
        )}
      </main>

      <BottomNav
        activeTab={activeTab}
        hideOnMobile={activeField !== null}
        onSelectTab={setActiveTab}
      />

      <HandoffModal
        quote={handoffQuote}
        pickup={pickup}
        destination={destination}
        onClose={() => setHandoffQuote(null)}
        onTrackAndLaunch={(q, mode) => void handleTrackAndLaunch(q, mode)}
        onCopy={async (txt) => {
          try {
            await navigator.clipboard.writeText(txt);
            notify('Booking link copied');
          } catch {
            notify('Copy failed');
          }
        }}
      />

      <AccountModal
        open={accountOpen}
        user={user}
        guestConsents={guestConsents}
        onClose={() => setAccountOpen(false)}
        onLogin={async (email, password) => {
          const res = await loginUser({ email, password });
          setAuthToken(res.access_token);
          setUser(res.user);
          const [sp, fr, hist, al] = await Promise.all([
            fetchSavedPlaces(),
            fetchFavouriteRoutes(),
            fetchUserHistory(),
            fetchFareAlerts(),
          ]);
          setSavedPlaces(sp.places);
          setFavouriteRoutes(fr.routes);
          setHistory(hist.history);
          setFareAlerts(al.alerts);
          notify(`Signed in as ${res.user.full_name}`);
        }}
        onRegister={async (email, fullName, password, consents) => {
          const res = await registerUser({ email, full_name: fullName, password, consents });
          setAuthToken(res.access_token);
          setUser(res.user);
          notify(`Welcome to FARE, ${res.user.full_name}`);
        }}
        onLogout={() => {
          setAuthToken(null);
          setUser(null);
          setFareAlerts([]);
          notify('Signed out');
        }}
        onUpdateConsents={async (next) => {
          setGuestConsents(next);
          if (user) {
            const updated = await updateConsents(next);
            setUser(updated);
          }
          notify('Privacy preferences updated');
        }}
        onUpgradePremium={async () => {
          try {
            const updated = await upgradeToPremium();
            setUser(updated);
            notify('FARE Premium activated');
          } catch (err) {
            notify(
              err instanceof Error
                ? err.message
                : 'Premium activation is currently unavailable.',
            );
          }
        }}
        onExportData={async () => {
          const data = await exportMyData();
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'fare-personal-data-export.json';
          a.click();
          URL.revokeObjectURL(url);
          notify('Personal data exported');
        }}
        onDeleteAccount={async () => {
          await deleteAccount();
          setAuthToken(null);
          setUser(null);
          setFareAlerts([]);
          setAccountOpen(false);
          notify('Account & personal data permanently deleted');
        }}
      />

      <PriceTrendsModal data={trendsData} onClose={() => setTrendsData(null)} />

      {toastMsg && (
        <div className="fixed bottom-24 left-1/2 -translate-x-1/2 z-[120] glass-dark text-white text-xs font-medium px-4 py-2.5 rounded-full shadow-float flex items-center gap-2 max-w-[92vw]">
          <span className="w-2 h-2 rounded-full bg-brand shrink-0" />
          <span className="truncate">{toastMsg}</span>
        </div>
      )}
    </div>
  );
}

export default App;
