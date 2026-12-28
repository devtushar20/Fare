import { useEffect, useMemo, useRef } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import MapView, { Circle, Marker, Polyline } from 'react-native-maps';
import { Layers, Maximize2 } from 'lucide-react-native';
import type { PlaceSuggestion, RouteGeometry, RouteResult } from '../types/fare';

interface FareMapViewProps {
  pickup: PlaceSuggestion | null;
  destination: PlaceSuggestion | null;
  gpsLocation: { lat: number; lng: number; accuracy: number } | null;
  routeData: RouteResult | null;
  routeLoading: boolean;
  selectedRouteIndex: number;
  isSatellite: boolean;
  onSelectRouteIndex: (idx: number) => void;
  onToggleLayer: () => void;
  onAdjustPickup: (lat: number, lng: number) => void;
  onAdjustDestination: (lat: number, lng: number) => void;
}

function geoJsonToCoords(
  geometry?: RouteGeometry | null,
  polyline?: [number, number][],
): Array<{ latitude: number; longitude: number }> {
  if (geometry && geometry.type === 'LineString' && geometry.coordinates.length >= 2) {
    return geometry.coordinates.map(([longitude, latitude]) => ({ latitude, longitude }));
  }
  if (polyline && polyline.length >= 2) {
    return polyline.map(([latitude, longitude]) => ({ latitude, longitude }));
  }
  return [];
}

export function FareMapView({
  pickup,
  destination,
  gpsLocation,
  routeData,
  routeLoading,
  selectedRouteIndex,
  isSatellite,
  onSelectRouteIndex,
  onToggleLayer,
  onAdjustPickup,
  onAdjustDestination,
}: FareMapViewProps) {
  const mapRef = useRef<MapView | null>(null);

  const initialRegion = {
    latitude: pickup?.lat ?? 19.1197,
    longitude: pickup?.lng ?? 72.9051,
    latitudeDelta: 0.045,
    longitudeDelta: 0.045,
  };

  const allRouteCoords = useMemo(() => {
    if (!routeData?.routing_available) return [];
    const primary = geoJsonToCoords(routeData.geometry, routeData.polyline);
    const alts = (routeData.alternatives || []).map((a) => geoJsonToCoords(a.geometry, a.polyline));
    return [primary, ...alts].filter((arr) => arr.length >= 2);
  }, [routeData]);

  const safeIdx = selectedRouteIndex < allRouteCoords.length ? selectedRouteIndex : 0;
  const activeRouteCoords = allRouteCoords[safeIdx] ?? [];

  const handleFitRoute = () => {
    if (!mapRef.current) return;
    const fitPoints: Array<{ latitude: number; longitude: number }> = [...activeRouteCoords];
    if (pickup) fitPoints.push({ latitude: pickup.lat, longitude: pickup.lng });
    if (destination) fitPoints.push({ latitude: destination.lat, longitude: destination.lng });

    if (fitPoints.length >= 2) {
      mapRef.current.fitToCoordinates(fitPoints, {
        edgePadding: { top: 240, right: 48, bottom: 190, left: 48 },
        animated: true,
      });
    } else if (pickup) {
      mapRef.current.animateToRegion(
        { latitude: pickup.lat, longitude: pickup.lng, latitudeDelta: 0.025, longitudeDelta: 0.025 },
        450,
      );
    }
  };

  useEffect(() => {
    handleFitRoute();
  }, [pickup, destination, activeRouteCoords]);

  const altCount = Math.max(0, allRouteCoords.length - 1);

  return (
    <View style={StyleSheet.absoluteFillObject}>
      <MapView
        ref={mapRef}
        style={StyleSheet.absoluteFillObject}
        initialRegion={initialRegion}
        mapType={isSatellite ? 'hybrid' : 'standard'}
        showsUserLocation={false}
        showsCompass={false}
      >
        {gpsLocation && (
          <>
            <Circle
              center={{ latitude: gpsLocation.lat, longitude: gpsLocation.lng }}
              radius={Math.max(15, gpsLocation.accuracy)}
              strokeColor="rgba(37,99,235,0.65)"
              fillColor="rgba(59,130,246,0.16)"
            />
            <Marker
              coordinate={{ latitude: gpsLocation.lat, longitude: gpsLocation.lng }}
              title="Current GPS Location"
              pinColor="#2563EB"
            />
          </>
        )}

        {pickup && (
          <Marker
            coordinate={{ latitude: pickup.lat, longitude: pickup.lng }}
            draggable
            title="Pickup"
            description={pickup.name}
            pinColor="#16A34A"
            onDragEnd={(e) => {
              const { latitude, longitude } = e.nativeEvent.coordinate;
              onAdjustPickup(latitude, longitude);
            }}
          />
        )}

        {destination && (
          <Marker
            coordinate={{ latitude: destination.lat, longitude: destination.lng }}
            draggable
            title="Destination"
            description={destination.name}
            pinColor="#EF4444"
            onDragEnd={(e) => {
              const { latitude, longitude } = e.nativeEvent.coordinate;
              onAdjustDestination(latitude, longitude);
            }}
          />
        )}

        {/* Alternative road routes rendered underneath active road route */}
        {allRouteCoords.map((coords, idx) =>
          idx === safeIdx ? null : (
            <Polyline
              key={`alt-route-${idx}`}
              coordinates={coords}
              strokeColor="#64748B"
              strokeWidth={4}
              lineDashPattern={[6, 6]}
              tappable
              onPress={() => onSelectRouteIndex(idx)}
            />
          ),
        )}

        {/* Active OSRM/Directions GeoJSON road route (NEVER a straight-line fallback) */}
        {activeRouteCoords.length >= 2 && (
          <Polyline coordinates={activeRouteCoords} strokeColor="#16A34A" strokeWidth={4.5} />
        )}
      </MapView>

      {pickup && destination && routeLoading && (
        <View style={styles.statusChip}>
          <Text style={styles.statusChipText}>Finding road route…</Text>
        </View>
      )}

      {pickup && destination && !routeLoading && routeData && !routeData.routing_available && (
        <View style={[styles.statusChip, styles.statusChipWarn]}>
          <Text style={styles.statusChipText}>Road routing unavailable</Text>
        </View>
      )}

      {pickup && destination && !routeLoading && altCount > 0 && (
        <TouchableOpacity
          style={styles.statusChip}
          onPress={() => onSelectRouteIndex((safeIdx + 1) % allRouteCoords.length)}
        >
          <Text style={styles.statusChipText}>
            {safeIdx === 0 ? 'Primary road route' : `Alt route ${safeIdx}`} · Switch ({allRouteCoords.length})
          </Text>
        </TouchableOpacity>
      )}

      <View style={styles.controls}>
        <TouchableOpacity style={styles.controlBtn} onPress={handleFitRoute} activeOpacity={0.85}>
          <Maximize2 size={18} color="#171717" />
        </TouchableOpacity>
        <TouchableOpacity style={styles.controlBtn} onPress={onToggleLayer} activeOpacity={0.85}>
          <Layers size={18} color="#171717" />
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  controls: {
    position: 'absolute',
    right: 14,
    top: '46%',
    gap: 10,
  },
  controlBtn: {
    width: 42,
    height: 42,
    borderRadius: 21,
    backgroundColor: 'rgba(255,255,255,0.94)',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.18,
    shadowRadius: 8,
    elevation: 5,
  },
  statusChip: {
    position: 'absolute',
    right: 14,
    bottom: 92,
    backgroundColor: 'rgba(17,24,39,0.82)',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 99,
  },
  statusChipWarn: {
    backgroundColor: 'rgba(120,53,15,0.92)',
  },
  statusChipText: {
    color: '#FFFFFF',
    fontSize: 11,
    fontWeight: '700',
  },
});
