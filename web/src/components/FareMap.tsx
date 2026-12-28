import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { AlertTriangle, Layers, Loader2, Maximize2, Minus, Plus } from 'lucide-react';
import type { PlaceSuggestion, RouteGeometry, RouteResult } from '../types/fare';

export interface MapSafePadding {
  top: number;
  bottom: number;
  leftPanelWidth: number;
}

interface FareMapProps {
  pickup: PlaceSuggestion | null;
  destination: PlaceSuggestion | null;
  gpsLocation: { lat: number; lng: number; accuracy: number } | null;
  routeData: RouteResult | null;
  routeLoading: boolean;
  selectedRouteIndex: number;
  isSatellite: boolean;
  mapPickTarget: 'pickup' | 'dest' | null;
  safePadding: MapSafePadding;
  onSelectRouteIndex: (idx: number) => void;
  onToggleLayer: () => void;
  onSetSatellite: (sat: boolean) => void;
  onMapPickTargetChange: (target: 'pickup' | 'dest' | null) => void;
  onPickupDrag: (lat: number, lng: number) => void;
  onDestDrag: (lat: number, lng: number) => void;
  onNotify: (msg: string) => void;
}

function toGeoJsonLineString(
  geometry?: RouteGeometry | null,
  polyline?: [number, number][],
): RouteGeometry | null {
  if (geometry && geometry.type === 'LineString' && geometry.coordinates.length >= 2) {
    return geometry;
  }
  if (polyline && polyline.length >= 2) {
    return {
      type: 'LineString',
      coordinates: polyline.map(([lat, lng]) => [lng, lat]),
    };
  }
  return null;
}

export function FareMap({
  pickup,
  destination,
  gpsLocation,
  routeData,
  routeLoading,
  selectedRouteIndex,
  isSatellite,
  mapPickTarget,
  safePadding,
  onSelectRouteIndex,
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
  const activeRouteBoundsRef = useRef<L.LatLngBounds | null>(null);
  const gpsGroupRef = useRef<L.LayerGroup | null>(null);
  const markerGroupRef = useRef<L.LayerGroup | null>(null);
  const [mapSize, setMapSize] = useState<{ width: number; height: number }>({
    width: typeof window !== 'undefined' ? window.innerWidth : 390,
    height: typeof window !== 'undefined' ? window.innerHeight : 844,
  });

  const pickTargetRef = useRef(mapPickTarget);
  pickTargetRef.current = mapPickTarget;
  const onPickupDragRef = useRef(onPickupDrag);
  onPickupDragRef.current = onPickupDrag;
  const onDestDragRef = useRef(onDestDrag);
  onDestDragRef.current = onDestDrag;
  const onPickChangeRef = useRef(onMapPickTargetChange);
  onPickChangeRef.current = onMapPickTargetChange;
  const onSelectRouteRef = useRef(onSelectRouteIndex);
  onSelectRouteRef.current = onSelectRouteIndex;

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

    const handleResize = () => {
      if (!containerRef.current || !mapRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      setMapSize({ width: rect.width, height: rect.height });
      mapRef.current.invalidateSize({ animate: false });
    };

    const ro = new ResizeObserver(handleResize);
    ro.observe(containerRef.current);
    window.addEventListener('resize', handleResize);
    window.visualViewport?.addEventListener('resize', handleResize);

    return () => {
      ro.disconnect();
      window.removeEventListener('resize', handleResize);
      window.visualViewport?.removeEventListener('resize', handleResize);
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

  const computeFitPadding = () => {
    const w = Math.max(280, mapSize.width);
    const h = Math.max(240, mapSize.height);
    const hasLeftPanel = w >= 640 && safePadding.leftPanelWidth > 0;
    if (hasLeftPanel) {
      const leftPad = Math.min(safePadding.leftPanelWidth + 28, Math.round(w * 0.55));
      const rightPad = 68;
      const topPad = 32;
      const bottomPad = Math.min(safePadding.bottom + 20, Math.round(h * 0.28));
      return {
        paddingTopLeft: [leftPad, topPad] as [number, number],
        paddingBottomRight: [rightPad, bottomPad] as [number, number],
      };
    }
    const topPad = Math.min(safePadding.top + 18, Math.round(h * 0.45));
    const bottomPad = Math.min(safePadding.bottom + 20, Math.round(h * 0.24));
    return {
      paddingTopLeft: [28, topPad] as [number, number],
      paddingBottomRight: [56, bottomPad] as [number, number],
    };
  };

  const centerSinglePointInVisibleArea = (map: L.Map, lat: number, lng: number, zoom?: number) => {
    const targetZoom = zoom ?? map.getZoom();
    const w = Math.max(280, mapSize.width);
    const hasLeftPanel = w >= 640 && safePadding.leftPanelWidth > 0;
    const offsetX = hasLeftPanel ? safePadding.leftPanelWidth / 2 : 0;
    const offsetY = hasLeftPanel ? -safePadding.bottom / 2 : (safePadding.top - safePadding.bottom) / 2;
    const pt = map.project([lat, lng], targetZoom);
    const adjusted = map.unproject(pt.subtract([offsetX, offsetY]), targetZoom);
    map.setView(adjusted, targetZoom, { animate: true });
  };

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

  // Pickup, destination markers & real GeoJSON road geometry + clickable alternatives
  useEffect(() => {
    const map = mapRef.current;
    const routeGroup = routeGroupRef.current;
    const markerGroup = markerGroupRef.current;
    if (!map || !routeGroup || !markerGroup) return;

    routeGroup.clearLayers();
    markerGroup.clearLayers();
    activeRouteBoundsRef.current = null;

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
      const allOptions = routeData?.routing_available
        ? [
            {
              geometry: toGeoJsonLineString(routeData.geometry, routeData.polyline),
              distance_km: routeData.distance_km,
              duration_min: routeData.duration_min,
            },
            ...(routeData.alternatives || []).map((alt) => ({
              geometry: toGeoJsonLineString(alt.geometry, alt.polyline),
              distance_km: alt.distance_km,
              duration_min: alt.duration_min,
            })),
          ].filter((item) => item.geometry !== null)
        : [];

      const safeIdx = selectedRouteIndex < allOptions.length ? selectedRouteIndex : 0;
      const combinedBounds = L.latLngBounds([pickup.lat, pickup.lng], [destination.lat, destination.lng]);

      allOptions.forEach((opt, idx) => {
        if (idx === safeIdx || !opt.geometry) return;
        const altLayer = L.geoJSON(opt.geometry as GeoJSON.LineString, {
          style: {
            color: '#64748B',
            weight: 4,
            opacity: 0.72,
            dashArray: '7 7',
            lineCap: 'round',
            lineJoin: 'round',
          },
        }).addTo(routeGroup);
        altLayer.on('click', () => {
          onSelectRouteRef.current(idx);
        });
        if (altLayer.getBounds().isValid()) {
          combinedBounds.extend(altLayer.getBounds());
        }
      });

      const activeOpt = allOptions[safeIdx];
      if (activeOpt && activeOpt.geometry) {
        L.geoJSON(activeOpt.geometry as GeoJSON.LineString, {
          style: {
            color: '#16A34A',
            weight: 9,
            opacity: 0.24,
            lineCap: 'round',
            lineJoin: 'round',
          },
        }).addTo(routeGroup);

        const mainLayer = L.geoJSON(activeOpt.geometry as GeoJSON.LineString, {
          style: {
            color: '#16A34A',
            weight: 4.5,
            opacity: 0.96,
            lineCap: 'round',
            lineJoin: 'round',
          },
        }).addTo(routeGroup);

        if (mainLayer.getBounds().isValid()) {
          combinedBounds.extend(mainLayer.getBounds());
        }
      }

      activeRouteBoundsRef.current = combinedBounds;
      const pad = computeFitPadding();
      map.fitBounds(combinedBounds, {
        ...pad,
        maxZoom: 15,
      });
    } else if (pickup) {
      centerSinglePointInVisibleArea(map, pickup.lat, pickup.lng, 14);
    }
  }, [pickup, destination, routeData, selectedRouteIndex, mapSize.width, mapSize.height, safePadding.top, safePadding.bottom, safePadding.leftPanelWidth]);

  const handleFitRoute = () => {
    const map = mapRef.current;
    if (!map) return;
    if (pickup && destination) {
      const bounds =
        activeRouteBoundsRef.current && activeRouteBoundsRef.current.isValid()
          ? activeRouteBoundsRef.current
          : L.latLngBounds([pickup.lat, pickup.lng], [destination.lat, destination.lng]);
      map.fitBounds(bounds, { ...computeFitPadding(), maxZoom: 15 });
    } else if (pickup) {
      centerSinglePointInVisibleArea(map, pickup.lat, pickup.lng, 15);
    }
  };

  const altCount = routeData?.routing_available ? (routeData.alternatives || []).length : 0;

  // Center right map controls inside the exact unobstructed vertical map band
  const isCompactHeight = mapSize.height < 520;
  const controlHeight = isCompactHeight ? 136 : 168;
  const isLeftAnchoredWide = mapSize.width >= 640;
  const bandTop = isLeftAnchoredWide ? 16 : safePadding.top + 8;
  const bandBottom = Math.max(bandTop + controlHeight, mapSize.height - safePadding.bottom - 12);
  const controlsTopPx = Math.round(
    Math.max(bandTop, Math.min(bandBottom - controlHeight, (bandTop + bandBottom - controlHeight) / 2)),
  );
  const chipBottomPx = Math.max(70, safePadding.bottom + 8);

  return (
    <>
      <div
        ref={containerRef}
        className={`fixed inset-0 w-full h-full z-[1] bg-slate-900 ${mapPickTarget ? 'cursor-crosshair' : ''}`}
      />

      {mapPickTarget && (
        <div
          style={{ top: `${Math.max(12, safePadding.top + 8)}px` }}
          className="fixed left-1/2 -translate-x-1/2 z-40 glass-dark text-white text-xs font-semibold px-4 py-2 rounded-full shadow-float flex items-center gap-3 max-w-[92vw]"
        >
          <span className="truncate">Tap map for {mapPickTarget === 'pickup' ? 'Pickup' : 'Destination'}</span>
          <button
            type="button"
            onClick={() => onMapPickTargetChange(null)}
            className="text-brand-soft underline font-bold shrink-0"
          >
            Cancel
          </button>
        </div>
      )}

      {/* Honest Road Routing Status Chip */}
      {pickup && destination && routeLoading && (
        <div
          style={{ bottom: `${chipBottomPx}px` }}
          className="fixed right-3 sm:right-5 z-20 glass-dark text-white text-[11px] font-semibold px-3 py-1.5 rounded-full shadow-float flex items-center gap-1.5"
        >
          <Loader2 className="w-3.5 h-3.5 animate-spin text-brand" />
          <span>Finding road route…</span>
        </div>
      )}

      {pickup && destination && !routeLoading && routeData && !routeData.routing_available && (
        <div
          style={{ bottom: `${chipBottomPx}px` }}
          className="fixed right-3 sm:right-5 z-20 bg-amber-950/90 border border-amber-400/50 text-amber-100 text-[11px] font-semibold px-3 py-1.5 rounded-full shadow-float flex items-center gap-1.5"
        >
          <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
          <span>Road routing unavailable</span>
        </div>
      )}

      {pickup && destination && !routeLoading && altCount > 0 && (
        <div
          style={{ bottom: `${chipBottomPx}px` }}
          className="fixed right-3 sm:right-5 z-20 glass-dark text-white text-[11px] font-semibold px-3 py-1.5 rounded-full shadow-float flex items-center gap-2"
        >
          <span>
            {selectedRouteIndex === 0 ? 'Primary road route' : `Alt route ${selectedRouteIndex}`}
          </span>
          <button
            type="button"
            onClick={() => onSelectRouteIndex((selectedRouteIndex + 1) % (altCount + 1))}
            className="text-brand-soft underline font-bold"
          >
            Switch ({altCount + 1})
          </button>
        </div>
      )}

      {/* Right Floating Map Controls — dynamically positioned in clear vertical band */}
      <div
        style={{ top: `${controlsTopPx}px` }}
        className="fixed right-2.5 sm:right-5 z-20 flex flex-col gap-1.5 sm:gap-2 pointer-events-auto transition-[top] duration-150"
      >
        <button
          type="button"
          onClick={handleFitRoute}
          title="Fit Route"
          className={`${isCompactHeight ? 'w-8 h-8' : 'w-9 h-9 sm:w-10 sm:h-10'} rounded-full glass-light text-ink flex items-center justify-center shadow-float hover:bg-white transition press`}
        >
          <Maximize2 className="w-4 h-4" />
        </button>

        <div className="rounded-full glass-light text-ink flex flex-col shadow-float overflow-hidden">
          <button
            type="button"
            onClick={() => mapRef.current?.zoomIn()}
            title="Zoom In"
            className={`${isCompactHeight ? 'w-8 h-7' : 'w-9 h-8 sm:w-10 sm:h-9'} flex items-center justify-center hover:bg-subtle transition press border-b border-line`}
          >
            <Plus className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => mapRef.current?.zoomOut()}
            title="Zoom Out"
            className={`${isCompactHeight ? 'w-8 h-7' : 'w-9 h-8 sm:w-10 sm:h-9'} flex items-center justify-center hover:bg-subtle transition press`}
          >
            <Minus className="w-4 h-4" />
          </button>
        </div>

        <button
          type="button"
          onClick={onToggleLayer}
          title="Toggle Satellite / Street Map"
          className={`${isCompactHeight ? 'w-8 h-8' : 'w-9 h-9 sm:w-10 sm:h-10'} rounded-full glass-light text-ink flex items-center justify-center shadow-float hover:bg-white transition press`}
        >
          <Layers className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" />
        </button>
      </div>
    </>
  );
}
