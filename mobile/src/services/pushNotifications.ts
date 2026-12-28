import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';
import { registerDeviceToken } from '../api/client';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
    shouldShowBanner: true,
    shouldShowList: true,
  }),
});

export async function registerForFareAlertsPush(): Promise<string | null> {
  try {
    const existing = await Notifications.getPermissionsAsync();
    let finalStatus = existing.status;
    if (finalStatus !== 'granted') {
      const asked = await Notifications.requestPermissionsAsync();
      finalStatus = asked.status;
    }
    if (finalStatus !== 'granted') {
      return null;
    }

    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync('fare-alerts', {
        name: 'Fare Alerts',
        importance: Notifications.AndroidImportance.HIGH,
      });
    }

    const tokenResp = await Notifications.getDevicePushTokenAsync();
    const token = String(tokenResp.data || '');
    if (token) {
      await registerDeviceToken(token).catch(() => {});
    }
    return token || null;
  } catch {
    return null;
  }
}
