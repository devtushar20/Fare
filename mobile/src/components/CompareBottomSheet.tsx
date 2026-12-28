import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import type { ComparisonResponse, RideCategory, RideQuote, SortMode } from '../types/fare';

const CATS: { id: RideCategory; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'bike', label: 'Bike' },
  { id: 'auto', label: 'Auto' },
  { id: 'mini', label: 'Mini' },
  { id: 'hatchback', label: 'Hatchback' },
  { id: 'sedan', label: 'Sedan' },
  { id: 'suv', label: 'SUV' },
  { id: 'premium', label: 'Premium' },
];

interface CompareBottomSheetProps {
  comparison: ComparisonResponse | null;
  activeCategory: RideCategory;
  activeSort: SortMode;
  onSelectCategory: (c: RideCategory) => void;
  onSelectSort: (s: SortMode) => void;
  onSelectQuote: (q: RideQuote) => void;
  onEdit: () => void;
}

export function CompareBottomSheet({
  comparison,
  activeCategory,
  activeSort,
  onSelectCategory,
  onSelectSort,
  onSelectQuote,
  onEdit,
}: CompareBottomSheetProps) {
  const best = comparison?.recommendations.cheapest_comparable;

  return (
    <View style={styles.sheet}>
      <View style={styles.header}>
        <View style={{ flex: 1 }}>
          <Text style={styles.routeTitle} numberOfLines={1}>
            {comparison
              ? `${comparison.route.pickup.name} → ${comparison.route.destination.name}`
              : 'Select route'}
          </Text>
          <Text style={styles.routeMeta}>
            {comparison
              ? comparison.route.routing_available && comparison.route.distance_km !== null
                ? `${comparison.route.distance_km} km · ~${comparison.route.duration_min ?? '—'} min`
                : 'Road routing unavailable'
              : 'Tap Edit to choose locations'}
          </Text>
        </View>
        <TouchableOpacity style={styles.editBtn} onPress={onEdit}>
          <Text style={styles.editBtnText}>Edit</Text>
        </TouchableOpacity>
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.pillsRow}>
        {CATS.map((cat) => {
          const active = activeCategory === cat.id;
          return (
            <TouchableOpacity
              key={cat.id}
              onPress={() => onSelectCategory(cat.id)}
              style={[styles.catPill, active && styles.catPillActive]}
            >
              <Text style={[styles.catPillText, active && styles.catPillTextActive]}>{cat.label}</Text>
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.pillsRow}>
        {[
          { id: 'price_asc' as SortMode, label: 'Lowest price' },
          { id: 'pickup_asc' as SortMode, label: 'Fastest pickup' },
          { id: 'duration_asc' as SortMode, label: 'Shortest' },
          { id: 'provider_asc' as SortMode, label: 'Provider' },
        ].map((s) => {
          const active = activeSort === s.id;
          return (
            <TouchableOpacity
              key={s.id}
              onPress={() => onSelectSort(s.id)}
              style={[styles.sortPill, active && styles.sortPillActive]}
            >
              <Text style={[styles.sortPillText, active && styles.sortPillTextActive]}>{s.label}</Text>
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      <ScrollView style={styles.list}>
        {best && (
          <View style={styles.bestCard}>
            <View style={styles.bestTopRow}>
              <Text style={styles.bestBadge}>CHEAPEST COMPARABLE</Text>
              <Text style={styles.quoteTypeBadge}>{best.is_live ? 'LIVE' : 'ESTIMATE'}</Text>
            </View>
            <View style={styles.bestMainRow}>
              <View style={{ flex: 1 }}>
                <Text style={styles.bestName}>{best.ride_name}</Text>
                <Text style={styles.bestReason}>{best.reason}</Text>
              </View>
              <Text style={styles.bestPrice}>₹{Math.round(best.fare ?? 0)}</Text>
            </View>
          </View>
        )}

        {comparison?.quotes.map((item) => (
          <View key={item.quote_id} style={[styles.quoteRow, item.is_cheapest_in_category && styles.quoteRowBest]}>
            <View style={[styles.logoBox, { backgroundColor: item.provider_bg }]}>
              <Text style={[styles.logoText, { color: item.provider_fg }]}>{item.provider_short}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.quoteName}>{item.ride_name}</Text>
              <Text style={styles.quoteSub}>
                {item.ride_category.toUpperCase()} · {item.estimated_pickup_min ?? '—'}m ETA ·{' '}
                {item.is_live ? 'LIVE' : 'ESTIMATE'}
              </Text>
            </View>
            <View style={{ alignItems: 'flex-end', gap: 4 }}>
              <Text style={styles.quotePrice}>
                {item.fare !== null ? `₹${Math.round(item.fare)}` : 'N/A'}
              </Text>
              <TouchableOpacity
                onPress={() => onSelectQuote(item)}
                style={[styles.ctaSmall, item.is_cheapest_in_category && styles.ctaSmallBest]}
              >
                <Text style={[styles.ctaSmallText, item.is_cheapest_in_category && { color: '#FFF' }]}>
                  Continue
                </Text>
              </TouchableOpacity>
            </View>
          </View>
        ))}

        {comparison && (
          <Text style={styles.notice}>{comparison.summary.transparency_notice}</Text>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  sheet: {
    backgroundColor: '#FFFFFF',
    borderRadius: 26,
    maxHeight: 420,
    borderWidth: 1,
    borderColor: '#E5E7EB',
    overflow: 'hidden',
    padding: 14,
  },
  header: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 10 },
  routeTitle: { fontSize: 13.5, fontWeight: '700', color: '#171717' },
  routeMeta: { fontSize: 11, color: '#737373' },
  editBtn: { backgroundColor: '#171717', borderRadius: 99, paddingHorizontal: 12, paddingVertical: 6 },
  editBtnText: { color: '#FFFFFF', fontSize: 11, fontWeight: '700' },
  pillsRow: { flexGrow: 0, marginBottom: 8 },
  catPill: {
    backgroundColor: '#F5F6F5',
    borderRadius: 99,
    paddingHorizontal: 12,
    paddingVertical: 5,
    marginRight: 6,
  },
  catPillActive: { backgroundColor: '#16A34A' },
  catPillText: { fontSize: 11, fontWeight: '600', color: '#171717' },
  catPillTextActive: { color: '#FFFFFF' },
  sortPill: {
    backgroundColor: '#F5F6F5',
    borderRadius: 99,
    paddingHorizontal: 10,
    paddingVertical: 4,
    marginRight: 6,
  },
  sortPillActive: { backgroundColor: '#171717' },
  sortPillText: { fontSize: 10.5, fontWeight: '600', color: '#737373' },
  sortPillTextActive: { color: '#FFFFFF' },
  list: { maxHeight: 255 },
  bestCard: {
    backgroundColor: '#ECFDF5',
    borderColor: '#A7F3D0',
    borderWidth: 1,
    borderRadius: 16,
    padding: 12,
    marginBottom: 8,
  },
  bestTopRow: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 6 },
  bestBadge: {
    backgroundColor: '#16A34A',
    color: '#FFFFFF',
    fontSize: 9.5,
    fontWeight: '800',
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 99,
  },
  quoteTypeBadge: { fontSize: 9.5, fontWeight: '700', color: '#92400E' },
  bestMainRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  bestName: { fontSize: 14, fontWeight: '800', color: '#171717' },
  bestReason: { fontSize: 11, fontWeight: '600', color: '#15803D', marginTop: 2 },
  bestPrice: { fontSize: 20, fontWeight: '800', color: '#171717' },
  quoteRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    padding: 10,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#E5E7EB',
    marginBottom: 8,
  },
  quoteRowBest: { borderColor: '#86EFAC' },
  logoBox: { width: 36, height: 36, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  logoText: { fontWeight: '800', fontSize: 12 },
  quoteName: { fontSize: 13, fontWeight: '700', color: '#171717' },
  quoteSub: { fontSize: 10.5, color: '#737373' },
  quotePrice: { fontSize: 14.5, fontWeight: '800', color: '#171717' },
  ctaSmall: { backgroundColor: '#F5F6F5', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 99 },
  ctaSmallBest: { backgroundColor: '#16A34A' },
  ctaSmallText: { fontSize: 10.5, fontWeight: '700', color: '#171717' },
  notice: { fontSize: 10, color: '#737373', textAlign: 'center', marginTop: 4, marginBottom: 8 },
});
