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
export type MobileTab = 'home' | 'compare' | 'history' | 'saved';

export interface PlaceSuggestion {
  id: string;
  name: string;
  area: string;
  lat: number;
  lng: number;
  match_type?: 'exact' | 'nearby' | 'saved' | 'recent';
  distance_km?: number | null;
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
  currency: string;
  quote_type: 'live' | 'estimated' | 'unavailable';
  is_live: boolean;
  estimated_pickup_min: number | null;
  journey_duration_min: number | null;
  availability: 'available' | 'unavailable' | 'partner_access_required';
  is_fresh: boolean;
  price_diff_from_category_cheapest: number | null;
  is_cheapest_in_category: boolean;
  booking_deep_link: DeepLinkPayload;
}

export interface RecommendationCard {
  quote_id: string;
  provider_id: string;
  provider_name: string;
  ride_category: RideCategory;
  ride_name: string;
  fare: number | null;
  quote_type: string;
  is_live: boolean;
  estimated_pickup_min: number | null;
  journey_duration_min: number | null;
  potential_saving_inr: number;
  reason: string;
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
  share_code: string | null;
}

export interface NearbyPickupResponse {
  alternatives: Array<{
    pickup: { id: string; name: string; area: string; lat: number; lng: number };
    walking_distance_m: number;
    walking_minutes: number;
    feeder_note: string;
    recalculated_distance_km: number;
    best_comparable_quote: RideQuote | null;
    net_saving_inr: number;
  }>;
}
