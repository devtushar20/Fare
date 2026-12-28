import type {
  ComparisonResponse,
  FareAlertItem,
  FavouriteRouteItem,
  NearbyPickupResponse,
  PlaceSuggestion,
  RideCategory,
  SavedPlaceItem,
  SearchHistoryItem,
  SortMode,
  SponsoredAdSlot,
  UserProfile,
} from '../types/fare';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1';

let authToken: string | null = (() => {
  try {
    return localStorage.getItem('fare_access_token');
  } catch {
    return null;
  }
})();

export function setAuthToken(token: string | null) {
  authToken = token;
  try {
    if (token) localStorage.setItem('fare_access_token', token);
    else localStorage.removeItem('fare_access_token');
  } catch {
    // ignore storage failures
  }
}

export function getAuthToken(): string | null {
  return authToken;
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers || {});
  if (!headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json');
  }
  headers.set('X-Platform', 'web');
  if (authToken) {
    headers.set('Authorization', `Bearer ${authToken}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      if (typeof errData?.detail === 'string') msg = errData.detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export async function searchLocations(
  q: string,
  anchorLat: number,
  anchorLng: number,
): Promise<{ query: string; results: PlaceSuggestion[]; source: string }> {
  const params = new URLSearchParams({
    q,
    anchor_lat: String(anchorLat),
    anchor_lng: String(anchorLng),
    limit: '8',
  });
  return apiFetch(`/locations/search?${params.toString()}`);
}

export async function reverseGeocode(lat: number, lng: number) {
  const params = new URLSearchParams({ lat: String(lat), lng: String(lng) });
  return apiFetch<{ name: string; area: string; lat: number; lng: number; source: string; ok: boolean }>(
    `/locations/reverse?${params.toString()}`,
  );
}

export async function fetchAirports() {
  return apiFetch<{ city: string; airports: PlaceSuggestion[] }>('/locations/airports');
}

export async function fetchRoute(pickupLat: number, pickupLng: number, destLat: number, destLng: number) {
  return apiFetch<{ distance_km: number; duration_min: number; polyline: [number, number][]; route_source: string }>(
    '/locations/route',
    {
      method: 'POST',
      body: JSON.stringify({
        pickup_lat: pickupLat,
        pickup_lng: pickupLng,
        dest_lat: destLat,
        dest_lng: destLng,
      }),
    },
  );
}

export async function compareRides(params: {
  pickup: PlaceSuggestion;
  destination: PlaceSuggestion;
  category?: RideCategory;
  sort_by?: SortMode;
  include_estimates?: boolean;
}): Promise<ComparisonResponse> {
  return apiFetch<ComparisonResponse>('/compare', {
    method: 'POST',
    body: JSON.stringify({
      pickup: {
        name: params.pickup.name,
        area: params.pickup.area || 'Mumbai, Maharashtra',
        lat: params.pickup.lat,
        lng: params.pickup.lng,
      },
      destination: {
        name: params.destination.name,
        area: params.destination.area || 'Mumbai, Maharashtra',
        lat: params.destination.lat,
        lng: params.destination.lng,
      },
      category: params.category || 'all',
      sort_by: params.sort_by || 'price_asc',
      include_estimates: params.include_estimates ?? true,
      platform: 'web',
      save_snapshot: true,
    }),
  });
}

export async function compareNearbyPickups(params: {
  pickup: PlaceSuggestion;
  destination: PlaceSuggestion;
  category?: RideCategory;
  include_estimates?: boolean;
}): Promise<NearbyPickupResponse> {
  return apiFetch<NearbyPickupResponse>('/compare/nearby-pickups', {
    method: 'POST',
    body: JSON.stringify({
      pickup: {
        name: params.pickup.name,
        area: params.pickup.area || 'Mumbai, Maharashtra',
        lat: params.pickup.lat,
        lng: params.pickup.lng,
      },
      destination: {
        name: params.destination.name,
        area: params.destination.area || 'Mumbai, Maharashtra',
        lat: params.destination.lat,
        lng: params.destination.lng,
      },
      category: params.category || 'all',
      include_estimates: params.include_estimates ?? true,
      max_alternatives: 3,
    }),
  });
}

export async function fetchSharedComparison(shareCode: string) {
  return apiFetch<{
    share_code: string;
    pickup_name: string;
    dest_name: string;
    distance_km: number;
    duration_min: number;
    created_at: string;
    snapshot: Record<string, unknown>;
  }>(`/compare/share/${encodeURIComponent(shareCode)}`);
}

// Auth & Profile
export async function registerUser(payload: { email: string; full_name: string; password: string; consents: Record<string, boolean> }) {
  return apiFetch<{ access_token: string; user: UserProfile }>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function loginUser(payload: { email: string; password: string }) {
  return apiFetch<{ access_token: string; user: UserProfile }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function fetchMe(): Promise<UserProfile> {
  return apiFetch<UserProfile>('/users/me');
}

export async function updateConsents(consents: Record<string, boolean>): Promise<UserProfile> {
  return apiFetch<UserProfile>('/users/me/consents', {
    method: 'PUT',
    body: JSON.stringify({ consents }),
  });
}

export async function deleteAccount(): Promise<{ deleted: boolean }> {
  return apiFetch('/users/me', { method: 'DELETE' });
}

export async function exportMyData(): Promise<Record<string, unknown>> {
  return apiFetch('/users/me/export');
}

// Saved Places, Favourite Routes & History
export async function fetchSavedPlaces(): Promise<{ places: SavedPlaceItem[] }> {
  return apiFetch('/users/me/saved-places');
}

export async function createSavedPlace(place: Omit<SavedPlaceItem, 'id'>): Promise<SavedPlaceItem> {
  return apiFetch('/users/me/saved-places', { method: 'POST', body: JSON.stringify(place) });
}

export async function deleteSavedPlace(placeId: string): Promise<void> {
  return apiFetch(`/users/me/saved-places/${placeId}`, { method: 'DELETE' });
}

export async function fetchFavouriteRoutes(): Promise<{ routes: FavouriteRouteItem[] }> {
  return apiFetch('/users/me/favourite-routes');
}

export async function createFavouriteRoute(payload: {
  label: string;
  pickup: PlaceSuggestion;
  destination: PlaceSuggestion;
}): Promise<FavouriteRouteItem> {
  return apiFetch('/users/me/favourite-routes', { method: 'POST', body: JSON.stringify(payload) });
}

export async function deleteFavouriteRoute(routeId: string): Promise<void> {
  return apiFetch(`/users/me/favourite-routes/${routeId}`, { method: 'DELETE' });
}

export async function fetchUserHistory(): Promise<{ history: SearchHistoryItem[] }> {
  return apiFetch('/users/me/history');
}

export async function recordUserHistory(item: SearchHistoryItem): Promise<void> {
  await apiFetch('/users/me/history', { method: 'POST', body: JSON.stringify(item) });
}

export async function clearUserHistory(): Promise<void> {
  await apiFetch('/users/me/history', { method: 'DELETE' });
}

// Smart Features: Fare Alerts & Price Trends
export async function fetchFareAlerts(): Promise<{ alerts: FareAlertItem[] }> {
  return apiFetch('/smart/alerts');
}

export async function createFareAlert(payload: {
  route_label: string;
  pickup_name: string;
  pickup_lat: number;
  pickup_lng: number;
  dest_name: string;
  dest_lat: number;
  dest_lng: number;
  category: string;
  target_max_fare_inr: number;
}): Promise<FareAlertItem> {
  return apiFetch('/smart/alerts', { method: 'POST', body: JSON.stringify(payload) });
}

export async function deleteFareAlert(alertId: string): Promise<void> {
  await apiFetch(`/smart/alerts/${alertId}`, { method: 'DELETE' });
}

export async function fetchPriceTrends(pickupName: string, destName: string) {
  const params = new URLSearchParams({ pickup_name: pickupName, dest_name: destName });
  return apiFetch<{
    pickup_name: string;
    dest_name: string;
    sample_count: number;
    min_fare_inr: number | null;
    avg_fare_inr: number | null;
    max_fare_inr: number | null;
    points: Array<{ timestamp: string; lowest_fare_inr: number | null; route_source: string }>;
  }>(`/smart/price-trends?${params.toString()}`);
}

// Monetization & Analytics
export async function trackReferralRedirect(payload: {
  provider_id: string;
  category: string;
  ride_name: string;
  quoted_fare: number | null;
  quote_type: string;
  platform: 'web' | 'android' | 'ios';
}) {
  return apiFetch<{ click_code: string; tracked: boolean }>('/monetization/referrals/track', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function fetchSponsoredSlot(): Promise<{ ad: SponsoredAdSlot | null }> {
  return apiFetch('/monetization/ads/slot?city=mumbai');
}

export async function upgradeToPremium(): Promise<UserProfile> {
  return apiFetch('/monetization/premium/activate', { method: 'POST' });
}

export async function trackAnalyticsEvent(eventName: string, properties: Record<string, unknown> = {}) {
  try {
    await apiFetch('/analytics/events', {
      method: 'POST',
      body: JSON.stringify({ event_name: eventName, platform: 'web', properties }),
    });
  } catch {
    // Never break UX on analytics failure
  }
}
