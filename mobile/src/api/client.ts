import Constants from 'expo-constants';
import { Platform } from 'react-native';
import type {
  ComparisonResponse,
  NearbyPickupResponse,
  PlaceSuggestion,
  RideCategory,
  RouteResult,
  SortMode,
} from '../types/fare';

const BASE_URL =
  (Constants.expoConfig?.extra?.apiBaseUrl as string | undefined) ||
  (Platform.OS === 'android' ? 'http://10.0.2.2:8000/api/v1' : 'http://127.0.0.1:8000/api/v1');

let bearerToken: string | null = null;

export function setMobileToken(token: string | null) {
  bearerToken = token;
}

async function mobileFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'X-Platform': Platform.OS === 'ios' ? 'ios' : 'android',
    ...(init.body ? { 'Content-Type': 'application/json' } : {}),
  };
  if (bearerToken) {
    headers.Authorization = `Bearer ${bearerToken}`;
  }

  const resp = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { ...headers, ...(init.headers as Record<string, string> | undefined) },
  });
  if (!resp.ok) {
    throw new Error(`API error (${resp.status})`);
  }
  return (await resp.json()) as T;
}

export async function searchLocations(q: string, anchorLat: number, anchorLng: number) {
  const params = new URLSearchParams({
    q,
    anchor_lat: String(anchorLat),
    anchor_lng: String(anchorLng),
    limit: '8',
  });
  return mobileFetch<{ results: PlaceSuggestion[] }>(`/locations/search?${params.toString()}`);
}

export async function reverseGeocode(lat: number, lng: number) {
  return mobileFetch<{ name: string; area: string; lat: number; lng: number }>(
    `/locations/reverse?lat=${lat}&lng=${lng}`,
  );
}

export async function fetchRoute(pickupLat: number, pickupLng: number, destLat: number, destLng: number) {
  return mobileFetch<RouteResult>('/locations/route', {
    method: 'POST',
    body: JSON.stringify({
      pickup_lat: pickupLat,
      pickup_lng: pickupLng,
      dest_lat: destLat,
      dest_lng: destLng,
    }),
  });
}

export async function compareRides(
  pickup: PlaceSuggestion,
  destination: PlaceSuggestion,
  category: RideCategory = 'all',
  sortBy: SortMode = 'price_asc',
  includeEstimates = true,
) {
  return mobileFetch<ComparisonResponse>('/compare', {
    method: 'POST',
    body: JSON.stringify({
      pickup: { name: pickup.name, area: pickup.area, lat: pickup.lat, lng: pickup.lng },
      destination: {
        name: destination.name,
        area: destination.area,
        lat: destination.lat,
        lng: destination.lng,
      },
      category,
      sort_by: sortBy,
      include_estimates: includeEstimates,
      platform: Platform.OS === 'ios' ? 'ios' : 'android',
      save_snapshot: true,
    }),
  });
}

export async function fetchNearbyPickups(
  pickup: PlaceSuggestion,
  destination: PlaceSuggestion,
  category: RideCategory = 'all',
) {
  return mobileFetch<NearbyPickupResponse>('/compare/nearby-pickups', {
    method: 'POST',
    body: JSON.stringify({
      pickup: { name: pickup.name, area: pickup.area, lat: pickup.lat, lng: pickup.lng },
      destination: {
        name: destination.name,
        area: destination.area,
        lat: destination.lat,
        lng: destination.lng,
      },
      category,
      max_alternatives: 3,
    }),
  });
}

export async function trackReferral(payload: {
  provider_id: string;
  category: string;
  ride_name: string;
  quoted_fare: number | null;
  quote_type: string;
}) {
  return mobileFetch('/monetization/referrals/track', {
    method: 'POST',
    body: JSON.stringify({
      ...payload,
      platform: Platform.OS === 'ios' ? 'ios' : 'android',
    }),
  });
}

export async function registerDeviceToken(deviceToken: string) {
  return mobileFetch('/smart/devices/register', {
    method: 'POST',
    body: JSON.stringify({
      platform: Platform.OS === 'ios' ? 'ios' : 'android',
      device_token: deviceToken,
    }),
  });
}

export async function appleAuthSignIn(idToken: string, fullName?: string) {
  return mobileFetch<{ access_token: string }>('/auth/apple', {
    method: 'POST',
    body: JSON.stringify({ id_token: idToken, full_name: fullName }),
  });
}
