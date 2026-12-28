import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Layers, Maximize2, Minus, Plus } from 'lucide-react';
import type { PlaceSuggestion } from '../types/fare';

interface FareMapProps {
  pickup: PlaceSuggestion | null;
  destination: PlaceSuggestion | null;
  gpsLocation: { lat: number; lng: number; accuracy: number } | null;
  routePolyline: [number, number][];
  isSatellite: boolean;
  mapPickTarget: 'pickup' | 'dest' | null;
  onToggleLayer: () => void;
  onSetSatellite: (sat: boolean) => void;
  onMapPickTargetChange: (target: 'pickup' | 'dest' | null) => void;
  onPickupDrag: (lat: number, lng: number) => void;
  onDestDrag: (lat: number, lng: number) => void;
  onNotify: (msg: string) => void;
}

export function FareMap({
  pickup,
  destination,
  gpsLocation,
  routePolyline,
  isSatellite,
  mapPickTarget,
  onToggleLayer,
  onSetSatellite,
  onMapPickTargetChange,
  onPickupDrag,
  onDestDrag,
  onNotify,
}: FareMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const satLayerRef = useRef<L.TileLayer | null>(null);
  const osmLayerRef = useRef<L.TileLayer | null>(null);
  const routeGroupRef = useRef<L.LayerGroup | null>(null);
  const gpsGroupRef = useRef<L.LayerGroup | null>(null);
  const markerGroupRef = useRef<L.LayerGroup | null>(null);

  const pickTargetRef = useRef(mapPickTarget);
  pickTargetRef.current = mapPickTarget;
  const onPickupDragRef = useRef(onPickupDrag);
  onPickupDragRef.current = onPickupDrag;
  const onDestDragRef = useRef(onDestDrag);
  onDestDragRef.current = onDestDrag;
  const onPickChangeRef = useRef(onMapPickTargetChange);
  onPickChangeRef.current = onMapPickTargetChange;

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [19.1197, 72.9051],
      zoom: 14,
      zoomControl: false,
      attributionControl: true,
    });

    const satLayer = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      { attribution: 'Tiles &copy; Esri', maxZoom: 19 },
    );

    const osmLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    });

    let satErrors = 0;
    satLayer.on('tileerror', () => {
      satErrors += 1;
      if (satErrors >= 3) {
        if (map.hasLayer(satLayer)) {
          map.removeLayer(satLayer);
          osmLayer.addTo(map);
          onSetSatellite(false);
          onNotify('Switched to OpenStreetMap fallback');
        }
      }
    });

    satLayer.addTo(map);
    const routeGroup = L.layerGroup().addTo(map);
    const gpsGroup = L.layerGroup().addTo(map);
    const markerGroup = L.layerGroup().addTo(map);

    map.on('click', (ev: L.LeafletMouseEvent) => {
      const mode = pickTargetRef.current;
      if (!mode) return;
      if (mode === 'pickup') {
        onPickupDragRef.current(ev.latlng.lat, ev.latlng.lng);
      } else {
        onDestDragRef.current(ev.latlng.lat, ev.latlng.lng);
      }
      onPickChangeRef.current(null);
    });

    mapRef.current = map;
    satLayerRef.current = satLayer;
    osmLayerRef.current = osmLayer;
    routeGroupRef.current = routeGroup;
    gpsGroupRef.current = gpsGroup;
    markerGroupRef.current = markerGroup;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const sat = satLayerRef.current;
    const osm = osmLayerRef.current;
    if (!map || !sat || !osm) return;

    if (isSatellite) {
      if (map.hasLayer(osm)) map.removeLayer(osm);
      if (!map.hasLayer(sat)) sat.addTo(map);
    } else {
      if (map.hasLayer(sat)) map.removeLayer(sat);
      if (!map.hasLayer(osm)) osm.addTo(map);
    }
  }, [isSatellite]);

  // Distinct live GPS blue dot + accuracy ring
  useEffect(() => {
    const gpsGroup = gpsGroupRef.current;
    if (!gpsGroup) return;
    gpsGroup.clearLayers();
    if (!gpsLocation) return;

    if (Number.isFinite(gpsLocation.accuracy) && gpsLocation.accuracy > 0) {
      L.circle([gpsLocation.lat, gpsLocation.lng], {
        radius: gpsLocation.accuracy,
        color: '#2563EB',
        weight: 1.5,
        opacity: 0.65,
        fillColor: '#3B82F6',
        fillOpacity: 0.14,
      }).addTo(gpsGroup);
    }

    const gpsDot = L.divIcon({
      html: `<div class="w-3.5 h-3.5 rounded-full bg-blue-600 border-2 border-white shadow-md"></div>`,
      className: '',
      iconSize: [14, 14],
      iconAnchor: [7, 7],
    });
    L.marker([gpsLocation.lat, gpsLocation.lng], { icon: gpsDot, interactive: false }).addTo(gpsGroup);
  }, [gpsLocation]);

  // Pickup, destination markers & road polyline
  useEffect(() => {
    const map = mapRef.current;
    const routeGroup = routeGroupRef.current;
    const markerGroup = markerGroupRef.current;
    if (!map || !routeGroup || !markerGroup) return;

    routeGroup.clearLayers();
    markerGroup.clearLayers();

    if (pickup) {
      const pickupIcon = L.divIcon({
        html: `
          <div class="drag-pin flex flex-col items-center">
            <div class="bg-white text-ink px-2.5 py-0.5 rounded-full shadow-float border border-line text-[10px] font-bold whitespace-nowrap mb-1">Pickup</div>
            <div class="w-4 h-4 rounded-full bg-brand border-2 border-white pickup-pulse shadow-md"></div>
          </div>`,
        className: '',
        iconSize: [74, 42],
        iconAnchor: [37, 34],
      });

      const pMarker = L.marker([pickup.lat, pickup.lng], { icon: pickupIcon, draggable: true }).addTo(markerGroup);
      pMarker.on('dragend', (ev) => {
        const ll = (ev.target as L.Marker).getLatLng();
        onPickupDragRef.current(ll.lat, ll.lng);
      });
    }

    if (destination) {
      const destIcon = L.divIcon({
        html: `
          <div class="drag-pin flex flex-col items-center">
            <div class="bg-ink text-white px-2.5 py-0.5 rounded-full shadow-float text-[10px] font-bold whitespace-nowrap mb-1">Destination</div>
            <div class="w-4 h-4 rounded-[4px] bg-red-500 border-2 border-white shadow-md"></div>
          </div>`,
        className: '',
        iconSize: [90, 42],
        iconAnchor: [45, 34],
      });

      const dMarker = L.marker([destination.lat, destination.lng], { icon: destIcon, draggable: true }).addTo(
        markerGroup,
      );
      dMarker.on('dragend', (ev) => {
        const ll = (ev.target as L.Marker).getLatLng();
        onDestDragRef.current(ll.lat, ll.lng);
      });
    }

    if (pickup && destination) {
      const pts: [number, number][] =
        routePolyline.length >= 2
          ? routePolyline
          : [
              [pickup.lat, pickup.lng],
              [destination.lat, destination.lng],
            ];
      L.polyline(pts, { color: '#16A34A', weight: 9, opacity: 0.22, lineCap: 'round' }).addTo(routeGroup);
      L.polyline(pts, { color: '#16A34A', weight: 4.5, opacity: 0.96, lineCap: 'round' }).addTo(routeGroup);

      const bounds = L.latLngBounds(pts);
      map.fitBounds(bounds, {
        paddingTopLeft: [40, 240],
        paddingBottomRight: [40, 140],
        maxZoom: 15,
      });
    } else if (pickup) {
      map.panTo([pickup.lat, pickup.lng]);
    }
  }, [pickup, destination, routePolyline]);

  const handleFitRoute = () => {
    const map = mapRef.current;
    if (!map) return;
    if (pickup && destination) {
      const bounds = L.latLngBounds([pickup.lat, pickup.lng], [destination.lat, destination.lng]);
      map.fitBounds(bounds, { paddingTopLeft: [40, 240], paddingBottomRight: [40, 140], maxZoom: 15 });
    } else if (pickup) {
      map.flyTo([pickup.lat, pickup.lng], 15, { duration: 0.6 });
    }
  };

  return (
    <>
      <div
        ref={containerRef}
        className={`fixed inset-0 w-full h-full z-[1] bg-slate-900 ${mapPickTarget ? 'cursor-crosshair' : ''}`}
      />

      {mapPickTarget && (
        <div className="fixed top-4 left-1/2 -translate-x-1/2 z-40 glass-dark text-white text-xs font-semibold px-4 py-2 rounded-full shadow-float flex items-center gap-3">
          <span>Tap anywhere on map to set {mapPickTarget === 'pickup' ? 'Pickup' : 'Destination'}</span>
          <button
            type="button"
            onClick={() => onMapPickTargetChange(null)}
            className="text-brand-soft underline font-bold"
          >
            Cancel
          </button>
        </div>
      )}

      {/* Right Floating Map Controls */}
      <div className="fixed right-3 sm:right-5 top-1/2 -translate-y-1/2 z-20 flex flex-col gap-2 pointer-events-auto">
        <button
          type="button"
          onClick={handleFitRoute}
          title="Fit Route"
          className="w-10 h-10 rounded-full glass-light text-ink flex items-center justify-center shadow-float hover:bg-white transition press"
        >
          <Maximize2 className="w-4 h-4" />
        </button>

        <div className="rounded-full glass-light text-ink flex flex-col shadow-float overflow-hidden">
          <button
            type="button"
            onClick={() => mapRef.current?.zoomIn()}
            title="Zoom In"
            className="w-10 h-9 flex items-center justify-center hover:bg-subtle transition press border-b border-line"
          >
            <Plus className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => mapRef.current?.zoomOut()}
            title="Zoom Out"
            className="w-10 h-9 flex items-center justify-center hover:bg-subtle transition press"
          >
            <Minus className="w-4 h-4" />
          </button>
        </div>

        <button
          type="button"
          onClick={onToggleLayer}
          title="Toggle Satellite / Street Map"
          className="w-10 h-10 rounded-full glass-light text-ink flex items-center justify-center shadow-float hover:bg-white transition press"
        >
          <Layers className="w-[18px] h-[18px]" />
        </button>
      </div>
    </>
  );
}
