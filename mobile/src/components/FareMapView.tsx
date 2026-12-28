import { useRef } from 'react';
import { StyleSheet, TouchableOpacity, View } from 'react-native';
import MapView, { Circle, Marker, Polyline } from 'react-native-maps';
import { Layers, Maximize2 } from 'lucide-react-native';
import type { PlaceSuggestion } from '../types/fare';

interface FareMapViewProps {
  pickup: PlaceSuggestion | null;
  destination: PlaceSuggestion | null;
  gpsLocation: { lat: number; lng: number; accuracy: number } | null;
  polyline: [number, number][];
  isSatellite: boolean;
  onToggleLayer: () => void;
  onAdjustPickup: (lat: number, lng: number) => void;
}

export function FareMapView({
  pickup,
  destination,
  gpsLocation,
  polyline,
  isSatellite,
  onToggleLayer,
  onAdjustPickup,
}: FareMapViewProps) {
  const mapRef = useRef<MapView | null>(null);

  const initialRegion = {
    latitude: pickup?.lat ?? 19.1197,
    longitude: pickup?.lng ?? 72.9051,
    latitudeDelta: 0.045,
    longitudeDelta: 0.045,
  };

  const routeCoords =
    polyline.length >= 2
      ? polyline.map(([latitude, longitude]) => ({ latitude, longitude }))
      : pickup && destination
        ? [
            { latitude: pickup.lat, longitude: pickup.lng },
            { latitude: destination.lat, longitude: destination.lng },
          ]
        : [];

  const handleFitRoute = () => {
    if (!mapRef.current) return;
    if (pickup && destination) {
      mapRef.current.fitToCoordinates(
        [
          { latitude: pickup.lat, longitude: pickup.lng },
          { latitude: destination.lat, longitude: destination.lng },
        ],
        { edgePadding: { top: 240, right: 48, bottom: 180, left: 48 }, animated: true },
      );
    } else if (pickup) {
      mapRef.current.animateToRegion(
        { latitude: pickup.lat, longitude: pickup.lng, latitudeDelta: 0.025, longitudeDelta: 0.025 },
        450,
      );
    }
  };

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
            title="Destination"
            description={destination.name}
            pinColor="#EF4444"
          />
        )}

        {routeCoords.length >= 2 && (
          <Polyline coordinates={routeCoords} strokeColor="#16A34A" strokeWidth={4.5} />
        )}
      </MapView>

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
});
