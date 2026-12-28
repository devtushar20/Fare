import {
  ActivityIndicator,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { ArrowRight, ArrowUpDown, Crosshair, MapPin, Search, X } from 'lucide-react-native';
import type { PlaceSuggestion } from '../types/fare';

interface OnePageSearchCardProps {
  pickupText: string;
  destText: string;
  activeField: 'pickup' | 'dest' | null;
  suggestions: PlaceSuggestion[];
  gpsLoading: boolean;
  gpsStatus: string | null;
  canCompare: boolean;
  comparing: boolean;
  routeBadge: string | null;
  onFocusField: (field: 'pickup' | 'dest') => void;
  onChangeText: (field: 'pickup' | 'dest', val: string) => void;
  onClearField: (field: 'pickup' | 'dest') => void;
  onSelectSuggestion: (field: 'pickup' | 'dest', place: PlaceSuggestion) => void;
  onSwap: () => void;
  onDetectGps: () => void;
  onCompare: () => void;
}

export function OnePageSearchCard({
  pickupText,
  destText,
  activeField,
  suggestions,
  gpsLoading,
  gpsStatus,
  canCompare,
  comparing,
  routeBadge,
  onFocusField,
  onChangeText,
  onClearField,
  onSelectSuggestion,
  onSwap,
  onDetectGps,
  onCompare,
}: OnePageSearchCardProps) {
  const renderDropdown = (field: 'pickup' | 'dest') => {
    if (activeField !== field) return null;
    return (
      <ScrollView style={styles.dropdown} keyboardShouldPersistTaps="handled" nestedScrollEnabled>
        {suggestions.length === 0 ? (
          <Text style={styles.emptySuggestion}>No matching locations found</Text>
        ) : (
          suggestions.map((loc) => (
            <TouchableOpacity
              key={`${loc.id}-${loc.lat}`}
              style={styles.suggestionRow}
              onPress={() => onSelectSuggestion(field, loc)}
            >
              <View style={styles.suggestionIcon}>
                <MapPin size={14} color="#15803D" />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.suggestionName} numberOfLines={1}>
                  {loc.name}
                </Text>
                <Text style={styles.suggestionArea} numberOfLines={1}>
                  {loc.area}
                </Text>
              </View>
              <Text style={styles.suggestionTag}>
                {loc.match_type === 'exact'
                  ? 'EXACT'
                  : `NEARBY${typeof loc.distance_km === 'number' ? ` · ${loc.distance_km}km` : ''}`}
              </Text>
            </TouchableOpacity>
          ))
        )}
      </ScrollView>
    );
  };

  return (
    <View style={styles.card}>
      <View style={styles.headerRow}>
        <View style={styles.brandGroup}>
          <View style={styles.brandBadge}>
            <Text style={styles.brandBadgeText}>F</Text>
          </View>
          <Text style={styles.brandTitle}>FARE</Text>
          <Text style={styles.brandCity}>· Mumbai</Text>
        </View>
        {routeBadge && (
          <View style={styles.routeBadge}>
            <Text style={styles.routeBadgeText}>{routeBadge}</Text>
          </View>
        )}
      </View>

      {/* Pickup Field */}
      <View>
        <View style={styles.inputBox}>
          <View style={styles.pickupDot} />
          <Search size={15} color="#737373" />
          <TextInput
            style={styles.input}
            placeholder="Pickup location"
            placeholderTextColor="#737373"
            value={pickupText}
            onFocus={() => onFocusField('pickup')}
            onChangeText={(txt) => onChangeText('pickup', txt)}
          />
          {pickupText.length > 0 && (
            <TouchableOpacity onPress={() => onClearField('pickup')} style={styles.iconBtn}>
              <X size={14} color="#737373" />
            </TouchableOpacity>
          )}
          <TouchableOpacity onPress={onDetectGps} style={styles.gpsBtn} disabled={gpsLoading}>
            {gpsLoading ? (
              <ActivityIndicator size="small" color="#16A34A" />
            ) : (
              <Crosshair size={15} color="#16A34A" />
            )}
          </TouchableOpacity>
        </View>
        {renderDropdown('pickup')}
      </View>

      {/* Swap */}
      <View style={styles.swapRow}>
        <TouchableOpacity style={styles.swapBtn} onPress={onSwap}>
          <ArrowUpDown size={14} color="#171717" />
        </TouchableOpacity>
      </View>

      {/* Destination Field */}
      <View>
        <View style={styles.inputBox}>
          <View style={styles.destSquare} />
          <Search size={15} color="#737373" />
          <TextInput
            style={styles.input}
            placeholder="Where are you going?"
            placeholderTextColor="#737373"
            value={destText}
            onFocus={() => onFocusField('dest')}
            onChangeText={(txt) => onChangeText('dest', txt)}
          />
          {destText.length > 0 && (
            <TouchableOpacity onPress={() => onClearField('dest')} style={styles.iconBtn}>
              <X size={14} color="#737373" />
            </TouchableOpacity>
          )}
        </View>
        {renderDropdown('dest')}
      </View>

      {gpsStatus && (
        <View style={styles.gpsBanner}>
          <Text style={styles.gpsBannerText} numberOfLines={1}>
            {gpsStatus}
          </Text>
        </View>
      )}

      <TouchableOpacity
        disabled={!canCompare || comparing}
        onPress={onCompare}
        style={[styles.ctaBtn, canCompare ? styles.ctaBtnActive : styles.ctaBtnDisabled]}
      >
        {comparing ? (
          <ActivityIndicator size="small" color="#FFFFFF" />
        ) : (
          <>
            <Text style={[styles.ctaText, !canCompare && styles.ctaTextDisabled]}>Compare Rides</Text>
            <ArrowRight size={16} color={canCompare ? '#FFFFFF' : '#737373'} />
          </>
        )}
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    padding: 14,
    borderWidth: 1,
    borderColor: '#E5E7EB',
    shadowColor: '#000',
    shadowOpacity: 0.18,
    shadowRadius: 16,
    elevation: 8,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 10,
  },
  brandGroup: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  brandBadge: {
    width: 26,
    height: 26,
    borderRadius: 13,
    backgroundColor: '#16A34A',
    alignItems: 'center',
    justifyContent: 'center',
  },
  brandBadgeText: { color: '#FFF', fontWeight: '800', fontSize: 13 },
  brandTitle: { fontWeight: '800', fontSize: 15, color: '#171717' },
  brandCity: { fontSize: 11, color: '#737373', fontWeight: '500' },
  routeBadge: {
    backgroundColor: '#F5F6F5',
    borderColor: '#E5E7EB',
    borderWidth: 1,
    borderRadius: 99,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  routeBadgeText: { fontSize: 11, fontWeight: '700', color: '#171717' },
  inputBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: '#F5F6F5',
    borderRadius: 16,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  pickupDot: { width: 9, height: 9, borderRadius: 5, backgroundColor: '#16A34A' },
  destSquare: { width: 9, height: 9, borderRadius: 2, backgroundColor: '#171717' },
  input: { flex: 1, fontSize: 13.5, fontWeight: '500', color: '#171717', paddingVertical: 2 },
  iconBtn: { padding: 4 },
  gpsBtn: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#E5E7EB',
    alignItems: 'center',
    justifyContent: 'center',
  },
  swapRow: { alignItems: 'flex-end', paddingRight: 42, height: 10, zIndex: 5, justifyContent: 'center' },
  swapBtn: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#E5E7EB',
    alignItems: 'center',
    justifyContent: 'center',
  },
  dropdown: {
    maxHeight: 190,
    marginTop: 6,
    marginBottom: 6,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#E5E7EB',
    backgroundColor: '#FFFFFF',
  },
  emptySuggestion: { padding: 14, textAlign: 'center', color: '#737373', fontSize: 12 },
  suggestionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderBottomWidth: 1,
    borderBottomColor: '#F3F4F6',
  },
  suggestionIcon: {
    width: 28,
    height: 28,
    borderRadius: 10,
    backgroundColor: '#DCFCE7',
    alignItems: 'center',
    justifyContent: 'center',
  },
  suggestionName: { fontSize: 13, fontWeight: '700', color: '#171717' },
  suggestionArea: { fontSize: 11, color: '#737373' },
  suggestionTag: { fontSize: 9, fontWeight: '700', color: '#15803D', backgroundColor: '#DCFCE7', paddingHorizontal: 6, paddingVertical: 2, borderRadius: 6 },
  gpsBanner: {
    marginTop: 8,
    backgroundColor: '#DCFCE7',
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  gpsBannerText: { fontSize: 11, fontWeight: '600', color: '#15803D' },
  ctaBtn: {
    marginTop: 10,
    borderRadius: 16,
    paddingVertical: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  ctaBtnActive: { backgroundColor: '#16A34A' },
  ctaBtnDisabled: { backgroundColor: '#E5E7EB' },
  ctaText: { color: '#FFFFFF', fontWeight: '700', fontSize: 13.5 },
  ctaTextDisabled: { color: '#737373' },
});
