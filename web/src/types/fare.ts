export type RideCategory =
  | 'all'
  | 'bike'
  | 'auto'
  | 'mini'
  | 'hatchback'
  | 'sedan'
  | 'suv'
  | 'premium'
  | 'other';

export type SortMode = 'price_asc' | 'pickup_asc' | 'duration_asc' | 'provider_asc';
export type NavTab = 'home' | 'compare' | 'history' | 'saved';

export interface PlaceSuggestion {
  id: string;
  name: string;
  area: string;
  lat: number;
  lng: number;
  kind?: string;
  match_type?: 'exact' | 'nearby' | 'saved' | 'recent';
  distance_km?: number | null;
  walking_distance_m?: number;
  walking_minutes?: number;
  isGps?: boolean;
  accuracy?: number;
}

export interface DeepLinkPayload {
  app_uri: string;
  universal_link: string;
  web_fallback: string;
  android_store_url: string;
  ios_store_url: string;
  supports_prefilled_coords: boolean;
  handoff_note: string;
}

export interface RideQuote {
  quote_id: string;
  provider_id: string;
  provider_name: string;
  provider_short: string;
  provider_bg: string;
  provider_fg: string;
  ride_category: RideCategory;
  ride_name: string;
  fare: number | null;
  fare_min: number | null;
  fare_max: number | null;
  currency: string;
  quote_type: 'live' | 'estimated' | 'unavailable';
  is_live: boolean;
  estimated_pickup_min: number | null;
  journey_duration_min: number | null;
  availability: 'available' | 'unavailable' | 'partner_access_required';
  quote_timestamp: string;
  expires_at: string;
  is_fresh: boolean;
  price_diff_from_category_cheapest: number | null;
  is_cheapest_in_category: boolean;
  data_source: string;
  disclaimer: string;
  booking_deep_link: DeepLinkPayload;
}

export interface RecommendationCard {
  quote_id: string;
  provider_id: string;
  provider_name: string;
  ride_category: RideCategory;
  ride_name: string;
  fare: number | null;
  currency: string;
  quote_type: string;
  is_live: boolean;
  estimated_pickup_min: number | null;
  journey_duration_min: number | null;
  potential_saving_inr: number;
  compared_against: string | null;
  reason: string;
}

export interface ProviderStatus {
  provider_id: string;
  provider_name: string;
  provider_short: string;
  provider_bg: string;
  provider_fg: string;
  integration_status: 'live_connected' | 'partner_access_required' | 'unavailable' | 'error' | 'timeout';
  status_reason: string;
  quote_count: number;
  has_live_quotes: boolean;
  latency_ms: number;
  deep_link: DeepLinkPayload | null;
}

export interface RouteGeometry {
  type: 'LineString';
  coordinates: [number, number][];
}

export interface RouteAlternative {
  distance_km: number;
  duration_min: number;
  summary?: string;
  geometry: RouteGeometry;
  polyline: [number, number][];
}

export interface RouteResult {
  routing_available: boolean;
  route_source: string;
  status_message?: string | null;
  distance_km: number | null;
  duration_min: number | null;
  summary?: string | null;
  geometry: RouteGeometry | null;
  polyline: [number, number][];
  alternatives: RouteAlternative[];
}

export interface ComparisonResponse {
  route: RouteResult & {
    pickup: { name: string; lat: number; lng: number };
    destination: { name: string; lat: number; lng: number };
  };
  summary: {
    total_quotes: number;
    live_quote_count: number;
    estimated_quote_count: number;
    unavailable_providers: string[];
    quote_ttl_seconds: number;
    generated_at: string;
    category_counts: Record<string, number>;
    transparency_notice: string;
  };
  recommendations: {
    cheapest_comparable: RecommendationCard | null;
    fastest_pickup: RecommendationCard | null;
    shortest_journey: RecommendationCard | null;
    best_value: RecommendationCard | null;
  };
  quotes: RideQuote[];
  provider_statuses: ProviderStatus[];
  share_code: string | null;
}

export interface NearbyPickupAlternative {
  pickup: { id: string; name: string; area: string; lat: number; lng: number };
  walking_distance_m: number;
  walking_minutes: number;
  feeder_cost_estimate_inr: number;
  feeder_note: string;
  routing_available?: boolean;
  recalculated_distance_km: number | null;
  recalculated_duration_min: number | null;
  route_source: string;
  best_comparable_quote: RideQuote | null;
  gross_saving_inr: number;
  net_saving_inr: number;
  worth_switching: boolean;
  fresh_quotes_count: number;
}

export interface NearbyPickupResponse {
  original_pickup: { name: string; lat: number; lng: number };
  destination: { name: string; lat: number; lng: number };
  routing_available?: boolean;
  original_distance_km: number | null;
  original_best_fare_inr: number | null;
  compared_category: string;
  alternatives: NearbyPickupAlternative[];
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone_e164: string | null;
  auth_provider: string;
  preferred_currency: string;
  preferred_category: string;
  tier: 'free' | 'premium';
  notifications_enabled: boolean;
  consents: Record<string, boolean>;
}

export interface SavedPlaceItem {
  id: string;
  label: string;
  place_kind: 'home' | 'work' | 'airport' | 'custom';
  name: string;
  area: string;
  lat: number;
  lng: number;
}

export interface FavouriteRouteItem {
  id: string;
  label: string;
  pickup: PlaceSuggestion;
  destination: PlaceSuggestion;
}

export interface SearchHistoryItem {
  id?: string;
  pickup: PlaceSuggestion;
  destination: PlaceSuggestion;
  distance_km: number | null;
  duration_min?: number | null;
  lowest_fare_inr?: number | null;
  cheapest_provider?: string | null;
  searched_at?: string;
}

export interface FareAlertItem {
  id: string;
  route_label: string;
  pickup_name: string;
  dest_name: string;
  category: string;
  target_max_fare_inr: number;
  is_active: boolean;
  last_observed_fare_inr: number | null;
  last_triggered_at: string | null;
}

export interface SponsoredAdSlot {
  campaign_id: string;
  sponsor_name: string;
  headline: string;
  cta_label: string;
  target_url: string;
  disclosure: string;
}
