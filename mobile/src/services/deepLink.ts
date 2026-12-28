import * as Linking from 'expo-linking';
import { Alert, Platform } from 'react-native';
import { trackReferral } from '../api/client';
import type { RideQuote } from '../types/fare';

export async function launchProviderHandoff(quote: RideQuote): Promise<'app' | 'web' | 'store' | 'cancelled'> {
  const dl = quote.booking_deep_link;
  try {
    await trackReferral({
      provider_id: quote.provider_id,
      category: quote.ride_category,
      ride_name: quote.ride_name,
      quoted_fare: quote.fare,
      quote_type: quote.quote_type,
    });
  } catch {
    // Non-blocking attribution tracking
  }

  try {
    const canOpenNative = await Linking.canOpenURL(dl.app_uri);
    if (canOpenNative) {
      await Linking.openURL(dl.app_uri);
      return 'app';
    }
  } catch {
    // Fall through to universal/web/store fallback
  }

  const storeUrl = Platform.OS === 'ios' ? dl.ios_store_url : dl.android_store_url;
  const fallbackUrl = dl.universal_link || dl.web_fallback;

  return new Promise((resolve) => {
    Alert.alert(
      `${quote.provider_name} app not detected`,
      `Would you like to open ${quote.provider_name} on the web or install it from the app store?`,
      [
        {
          text: 'Open Web',
          onPress: () => {
            void Linking.openURL(fallbackUrl);
            resolve('web');
          },
        },
        {
          text: Platform.OS === 'ios' ? 'App Store' : 'Play Store',
          onPress: () => {
            void Linking.openURL(storeUrl);
            resolve('store');
          },
        },
        { text: 'Cancel', style: 'cancel', onPress: () => resolve('cancelled') },
      ],
    );
  });
}
