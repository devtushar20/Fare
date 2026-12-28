import type { ExpoConfig, ConfigContext } from 'expo/config';

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...config,
  name: 'FARE',
  slug: 'fare-mobility',
  version: '1.0.0',
  orientation: 'portrait',
  scheme: 'fare',
  userInterfaceStyle: 'light',
  splash: {
    backgroundColor: '#0b131e',
  },
  ios: {
    supportsTablet: true,
    bundleIdentifier: 'com.faremobility.app',
    usesAppleSignIn: true,
    associatedDomains: ['applinks:faremobility.in'],
    infoPlist: {
      NSLocationWhenInUseUsageDescription:
        'FARE uses your location to detect your pickup address and find nearby ride savings.',
      LSApplicationQueriesSchemes: ['uber', 'olacabs', 'rapido', 'indrive', 'nammayatri'],
    },
  },
  android: {
    package: 'com.faremobility.app',
    permissions: [
      'ACCESS_COARSE_LOCATION',
      'ACCESS_FINE_LOCATION',
      'POST_NOTIFICATIONS',
    ],
    intentFilters: [
      {
        action: 'VIEW',
        autoVerify: true,
        data: [
          {
            scheme: 'https',
            host: 'faremobility.in',
            pathPrefix: '/compare',
          },
        ],
        category: ['BROWSABLE', 'DEFAULT'],
      },
    ],
  },
  plugins: [
    [
      'expo-location',
      {
        locationWhenInUsePermission:
          'Allow FARE to detect your pickup location and calculate ride comparisons.',
      },
    ],
    'expo-notifications',
    'expo-apple-authentication',
  ],
  extra: {
    apiBaseUrl: process.env.EXPO_PUBLIC_API_BASE_URL || 'http://10.0.2.2:8000/api/v1',
  },
});
