import AsyncStorage from '@react-native-async-storage/async-storage';
import * as AppleAuthentication from 'expo-apple-authentication';
import * as Location from 'expo-location';
import { StatusBar } from 'expo-status-bar';
import { Bookmark, Clock, ListFilter, Map as MapIcon } from 'lucide-react-native';
import { useEffect, useState } from 'react';
import {
  Alert,
  AppState,
  BackHandler,
  KeyboardAvoidingView,
  Platform,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import {
  appleAuthSignIn,
  compareRides,
  fetchRoute,
  reverseGeocode,
  searchLocations,
  setMobileToken,
} from './src/api/client';
import { CompareBottomSheet } from './src/components/CompareBottomSheet';
import { FareMapView } from './src/components/FareMapView';
import { OnePageSearchCard } from './src/components/OnePageSearchCard';
import { launchProviderHandoff } from './src/services/deepLink';
import { registerForFareAlertsPush } from './src/services/pushNotifications';
import type {
  ComparisonResponse,
  MobileTab,
  PlaceSuggestion,
  RideCategory,
  RouteResult,
  SortMode,
} from './src/types/fare';

const DEFAULT_PICKUP: PlaceSuggestion = {
  id: 'hiranandani',
  name: 'Powai, Hiranandani Gardens',
  area: 'Powai, Mumbai 400076',
  lat: 19.1197,
  lng: 72.9051,
  match_type: 'exact',
};

export default function App() {
  const [pickup, setPickup] = useState<PlaceSuggestion | null>(DEFAULT_PICKUP);
  const [destination, setDestination] = useState<PlaceSuggestion | null>(null);
  const [pickupText, setPickupText] = useState(DEFAULT_PICKUP.name);
  const [destText, setDestText] = useState('');
  const [activeField, setActiveField] = useState<'pickup' | 'dest' | null>(null);
  const [suggestions, setSuggestions] = useState<PlaceSuggestion[]>([]);

  const [gpsLocation, setGpsLocation] = useState<{ lat: number; lng: number; accuracy: number } | null>(null);
  const [gpsLoading, setGpsLoading] = useState(false);
  const [gpsStatus, setGpsStatus] = useState<string | null>(null);
  const [isSatellite, setIsSatellite] = useState(true);

  const [activeTab, setActiveTab] = useState<MobileTab>('home');
  const [activeCategory, setActiveCategory] = useState<RideCategory>('all');
  const [activeSort, setActiveSort] = useState<SortMode>('price_asc');
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [routeData, setRouteData] = useState<RouteResult | null>(null);
  const [routeLoading, setRouteLoading] = useState(false);
  const [selectedRouteIndex, setSelectedRouteIndex] = useState(0);
  const [comparing, setComparing] = useState(false);
  const [history, setHistory] = useState<Array<{ pickup: PlaceSuggestion; destination: PlaceSuggestion }>>([]);

  useEffect(() => {
    void registerForFareAlertsPush();
    AsyncStorage.getItem('fare_mobile_history')
      .then((raw) => {
        if (raw) setHistory(JSON.parse(raw));
      })
      .catch(() => {});
  }, []);

  // Android hardware back-button handling
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (activeField !== null) {
        setActiveField(null);
        return true;
      }
      if (activeTab !== 'home') {
        setActiveTab('home');
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [activeField, activeTab]);

  // Keep road route synced whenever pickup or destination changes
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
        if (!cancelled) setRouteData(res);
      })
      .catch(() => {
        if (!cancelled) {
          setRouteData({
            routing_available: false,
            route_source: 'routing_unavailable',
            status_message: 'Road routing unavailable.',
            distance_km: null,
            duration_min: null,
            geometry: null,
            polyline: [],
            alternatives: [],
          });
        }
      })
      .finally(() => {
        if (!cancelled) setRouteLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [pickup, destination]);

  // Refresh comparison when app resumes from background / provider switch
  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'active' && activeTab === 'compare' && pickup && destination) {
        void runCompare(pickup, destination, activeCategory, activeSort);
      }
    });
    return () => sub.remove();
  }, [activeCategory, activeSort, activeTab, destination, pickup]);

  const loadSuggestions = async (q: string) => {
    const anchor = pickup || DEFAULT_PICKUP;
    try {
      const res = await searchLocations(q, anchor.lat, anchor.lng);
      setSuggestions(res.results);
    } catch {
      setSuggestions([]);
    }
  };

  const detectGps = async () => {
    setGpsLoading(true);
    setGpsStatus('Detecting high-accuracy GPS location…');
    try {
      const perm = await Location.requestForegroundPermissionsAsync();
      if (perm.status !== 'granted') {
        setGpsStatus('Location permission denied. Enter pickup manually.');
        return;
      }
      const pos = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
      const { latitude, longitude, accuracy } = pos.coords;
      setGpsLocation({ lat: latitude, lng: longitude, accuracy: accuracy ?? 25 });
      const rev = await reverseGeocode(latitude, longitude);
      const gpsPlace: PlaceSuggestion = {
        id: `gps-${Date.now()}`,
        name: rev.name,
        area: rev.area,
        lat: latitude,
        lng: longitude,
      };
      setPickup(gpsPlace);
      setPickupText(gpsPlace.name);
      setGpsStatus(`Detected (±${Math.round(accuracy ?? 20)}m)`);
    } catch {
      setGpsStatus('GPS unavailable. Check location services or enter manually.');
    } finally {
      setGpsLoading(false);
    }
  };

  const runCompare = async (
    p = pickup,
    d = destination,
    cat = activeCategory,
    sort = activeSort,
  ) => {
    if (!p || !d) return;
    setComparing(true);
    setActiveField(null);
    try {
      const res = await compareRides(p, d, cat, sort, true);
      setComparison(res);
      setRouteData(res.route);
      setSelectedRouteIndex(0);
      setActiveTab('compare');
      const nextHist = [{ pickup: p, destination: d }, ...history].slice(0, 10);
      setHistory(nextHist);
      void AsyncStorage.setItem('fare_mobile_history', JSON.stringify(nextHist));
    } catch {
      Alert.alert('Comparison failed', 'Ensure the FARE backend API is reachable.');
    } finally {
      setComparing(false);
    }
  };

  const handleAppleSignIn = async () => {
    try {
      const cred = await AppleAuthentication.signInAsync({
        requestedScopes: [
          AppleAuthentication.AppleAuthenticationScope.FULL_NAME,
          AppleAuthentication.AppleAuthenticationScope.EMAIL,
        ],
      });
      if (cred.identityToken) {
        const fullName = [cred.fullName?.givenName, cred.fullName?.familyName].filter(Boolean).join(' ');
        const authResp = await appleAuthSignIn(cred.identityToken, fullName || undefined);
        setMobileToken(authResp.access_token);
        Alert.alert('Signed In', 'Apple account connected to FARE.');
      }
    } catch {
      // cancelled or unsupported
    }
  };

  return (
    <SafeAreaProvider>
      <KeyboardAvoidingView
        style={styles.root}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <StatusBar style="light" />
        <FareMapView
          pickup={pickup}
          destination={destination}
          gpsLocation={gpsLocation}
          routeData={routeData}
          routeLoading={routeLoading}
          selectedRouteIndex={selectedRouteIndex}
          isSatellite={isSatellite}
          onSelectRouteIndex={setSelectedRouteIndex}
          onToggleLayer={() => setIsSatellite((prev) => !prev)}
          onAdjustPickup={async (lat, lng) => {
            try {
              const rev = await reverseGeocode(lat, lng);
              const updated: PlaceSuggestion = { id: `pin-p-${Date.now()}`, ...rev };
              setPickup(updated);
              setPickupText(updated.name);
            } catch {
              // ignore
            }
          }}
          onAdjustDestination={async (lat, lng) => {
            try {
              const rev = await reverseGeocode(lat, lng);
              const updated: PlaceSuggestion = { id: `pin-d-${Date.now()}`, ...rev };
              setDestination(updated);
              setDestText(updated.name);
            } catch {
              // ignore
            }
          }}
        />

        <SafeAreaView style={styles.overlay} pointerEvents="box-none">
          <View style={styles.topPanel}>
            <OnePageSearchCard
              pickupText={pickupText}
              destText={destText}
              activeField={activeField}
              suggestions={suggestions}
              gpsLoading={gpsLoading}
              gpsStatus={gpsStatus}
              canCompare={Boolean(pickup && destination)}
              comparing={comparing}
              routeBadge={
                routeData
                  ? routeData.routing_available && routeData.distance_km !== null
                    ? `${routeData.distance_km} km · ~${routeData.duration_min ?? '—'}m`
                    : 'Route unavailable'
                  : null
              }
              onFocusField={(f) => {
                setActiveField(f);
                void loadSuggestions(f === 'pickup' ? pickupText : destText);
              }}
              onChangeText={(f, v) => {
                setActiveField(f);
                if (f === 'pickup') {
                  setPickupText(v);
                  if (pickup && v !== pickup.name) setPickup(null);
                } else {
                  setDestText(v);
                  if (destination && v !== destination.name) setDestination(null);
                }
                void loadSuggestions(v);
              }}
              onClearField={(f) => {
                if (f === 'pickup') {
                  setPickupText('');
                  setPickup(null);
                } else {
                  setDestText('');
                  setDestination(null);
                }
              }}
              onSelectSuggestion={(f, loc) => {
                if (f === 'pickup') {
                  setPickup(loc);
                  setPickupText(loc.name);
                } else {
                  setDestination(loc);
                  setDestText(loc.name);
                }
                setActiveField(null);
              }}
              onSwap={() => {
                setPickup(destination);
                setDestination(pickup);
                setPickupText(destText);
                setDestText(pickupText);
              }}
              onDetectGps={() => void detectGps()}
              onCompare={() => void runCompare()}
            />
          </View>

          <View style={styles.bottomZone} pointerEvents="box-none">
            {activeTab === 'compare' && (
              <CompareBottomSheet
                comparison={comparison}
                activeCategory={activeCategory}
                activeSort={activeSort}
                onSelectCategory={(cat) => {
                  setActiveCategory(cat);
                  void runCompare(pickup, destination, cat, activeSort);
                }}
                onSelectSort={(s) => {
                  setActiveSort(s);
                  void runCompare(pickup, destination, activeCategory, s);
                }}
                onSelectQuote={(q) => void launchProviderHandoff(q)}
                onEdit={() => setActiveTab('home')}
              />
            )}

            {activeTab === 'history' && (
              <View style={styles.simpleSheet}>
                <Text style={styles.sheetHeading}>Recent Searches</Text>
                {history.length === 0 ? (
                  <Text style={styles.emptyText}>No recent searches yet.</Text>
                ) : (
                  history.map((h, i) => (
                    <TouchableOpacity
                      key={`${h.pickup.name}-${i}`}
                      style={styles.histItem}
                      onPress={() => {
                        setPickup(h.pickup);
                        setDestination(h.destination);
                        setPickupText(h.pickup.name);
                        setDestText(h.destination.name);
                        void runCompare(h.pickup, h.destination);
                      }}
                    >
                      <Text style={styles.histText} numberOfLines={1}>
                        {h.pickup.name} → {h.destination.name}
                      </Text>
                    </TouchableOpacity>
                  ))
                )}
              </View>
            )}

            {activeTab === 'saved' && (
              <View style={styles.simpleSheet}>
                <Text style={styles.sheetHeading}>Saved Places & Account</Text>
                {Platform.OS === 'ios' && (
                  <AppleAuthentication.AppleAuthenticationButton
                    buttonType={AppleAuthentication.AppleAuthenticationButtonType.SIGN_IN}
                    buttonStyle={AppleAuthentication.AppleAuthenticationButtonStyle.BLACK}
                    cornerRadius={14}
                    style={{ width: '100%', height: 42, marginBottom: 10 }}
                    onPress={handleAppleSignIn}
                  />
                )}
                <Text style={styles.emptyText}>
                  Home, Work & Fare Alerts sync automatically once signed in.
                </Text>
              </View>
            )}

            {/* Floating Pill Bottom Navigation */}
            <View style={styles.navWrapper}>
              <View style={styles.navPill}>
                {[
                  { id: 'home' as MobileTab, label: 'Home', Icon: MapIcon },
                  { id: 'compare' as MobileTab, label: 'Compare', Icon: ListFilter },
                  { id: 'history' as MobileTab, label: 'History', Icon: Clock },
                  { id: 'saved' as MobileTab, label: 'Saved', Icon: Bookmark },
                ].map(({ id, label, Icon }) => {
                  const active = activeTab === id;
                  return (
                    <TouchableOpacity
                      key={id}
                      onPress={() => setActiveTab(id)}
                      style={[styles.navItem, active && styles.navItemActive]}
                    >
                      <Icon size={18} color={active ? '#FFFFFF' : '#737373'} />
                      <Text style={[styles.navLabel, active && styles.navLabelActive]}>{label}</Text>
                    </TouchableOpacity>
                  );
                })}
              </View>
            </View>
          </View>
        </SafeAreaView>
      </KeyboardAvoidingView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#0b131e' },
  overlay: { flex: 1, justifyContent: 'space-between', paddingHorizontal: 12 },
  topPanel: { marginTop: 4 },
  bottomZone: { gap: 10, paddingBottom: 6 },
  simpleSheet: {
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    padding: 16,
    borderWidth: 1,
    borderColor: '#E5E7EB',
  },
  sheetHeading: { fontSize: 15, fontWeight: '700', color: '#171717', marginBottom: 8 },
  emptyText: { fontSize: 12, color: '#737373' },
  histItem: { paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: '#F3F4F6' },
  histText: { fontSize: 13, fontWeight: '600', color: '#171717' },
  navWrapper: { alignItems: 'center' },
  navPill: {
    flexDirection: 'row',
    width: '100%',
    maxWidth: 320,
    backgroundColor: 'rgba(255,255,255,0.95)',
    borderRadius: 99,
    padding: 6,
    gap: 4,
    shadowColor: '#000',
    shadowOpacity: 0.22,
    shadowRadius: 12,
    elevation: 8,
  },
  navItem: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingVertical: 8, borderRadius: 99, gap: 3 },
  navItemActive: { backgroundColor: '#171717' },
  navLabel: { fontSize: 10, fontWeight: '600', color: '#737373' },
  navLabelActive: { color: '#FFFFFF', fontWeight: '700' },
});
