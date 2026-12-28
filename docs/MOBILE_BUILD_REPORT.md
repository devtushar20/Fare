# FARE — Mobile Verification & Build Report (Android & iOS)

**Project:** `mobile/` (Expo SDK 52, React Native `0.76.3`, TypeScript `5.6.3`)  
**Config:** [app.config.ts](file:///c:/Users/Aakash/Desktop/Fare/mobile/app.config.ts)  
**Date:** 2026-12-28

---

## 1. Environment & Tooling Inventory
- **Host OS:** Windows (`win32`)
- **Node / npm:** `v24.14.1` / `11.11.0`
- **Expo CLI (local):** `0.22.28` (`npx expo`)
- **Android SDK Folder:** `%LOCALAPPDATA%\Android\Sdk` exists (`build-tools`, `emulator`, `platform-tools`, `platforms`), **but `ANDROID_HOME` / `ANDROID_SDK_ROOT` are unset and `adb` / `gradle` are not on `PATH`**.
- **EAS CLI:** Not installed globally (`eas: NOT FOUND`), no Expo cloud account session.
- **Apple Xcode / iOS Simulator:** Unavailable on Windows host (macOS + Xcode or EAS Build required to compile signed `.ipa` binaries).

---

## 2. Mobile Verification Matrix

| # | Test Name | Expected Result | Actual Result | Status | Evidence / Logs | Fix Applied |
|---|---|---|---|---|---|---|
| 1 | Mobile TypeScript Compilation (`npm run typecheck`) | Zero TypeScript errors across `App.tsx`, `FareMapView.tsx`, `OnePageSearchCard.tsx`, `CompareBottomSheet.tsx`, `api/client.ts`, `services/*` | `tsc --noEmit` exited with code `0` | **PASS** | `task-376` (`tsc --noEmit` clean after GeoJSON road routing edits) | Updated `FareMapView.tsx`, `App.tsx`, `CompareBottomSheet.tsx`, `types/fare.ts`, `api/client.ts` |
| 2 | Expo Public Config Validation (`npx expo config --type public`) | Valid Expo SDK 52 manifest with Android & iOS permissions, deep link schemes (`fare://`, `uber`, `olacabs`, `rapido`, `indrive`, `nammayatri`), Apple Sign-In, and plugins (`expo-location`, `expo-notifications`, `expo-apple-authentication`) | Valid JSON manifest emitted cleanly (`name: FARE`, `slug: fare-mobility`, `sdkVersion: 52.0.0`, all plugins & permissions resolved) | **PASS** | `npx expo config --type public` exited `0` | None needed |
| 3 | Android Metro JS/Hermes Bundle Export (`npx expo export --platform android`) | Metro compiles all JS/TS modules into Hermes `.hbc` production bundle without missing imports or syntax errors | Bundled `2400` modules in `88248ms` -> `_expo/static/js/android/index-ac65ccc9531fbc51f0f88b4c46e570f6.hbc` (`4.01 MB`) | **PASS** | `task-385` exited `0` | Removed straight-line route fallback before final export |
| 4 | Code-Level Verification: Location Permissions & GPS | Foreground location permission requested (`Location.requestForegroundPermissionsAsync`), high-accuracy GPS (`Location.Accuracy.High`), reverse geocoding via backend, denial fallback message | Implemented in `mobile/App.tsx` lines 149-175 + `app.config.ts` (`ACCESS_FINE_LOCATION`, `NSLocationWhenInUseUsageDescription`). Live device GPS runtime not executed | **BLOCKED (Runtime Device)** | Source verified; no booted Android emulator / iOS device attached | None |
| 5 | Code-Level Verification: Map Interactions & Road Routing | `FareMapView.tsx` renders GeoJSON `LineString` road route, clickable dashed alternatives, draggable Pickup & Destination markers, GPS blue dot/ring, full-route camera fit (`fitToCoordinates`), no straight line on failure | Implemented in `mobile/src/components/FareMapView.tsx` & `mobile/App.tsx`; live map tile rendering not tested on device | **BLOCKED (Runtime Device)** | Source + TypeScript + Metro bundle verified | Replaced `[pickup, dest]` fallback with GeoJSON road routing + `"Road routing unavailable"` state + draggable Destination pin |
| 6 | Code-Level Verification: Navigation, Safe Areas, Keyboard & Android Back Button | `SafeAreaProvider`/`SafeAreaView`, `KeyboardAvoidingView` (`behavior="padding"` on iOS), `BackHandler` closes active dropdowns first, then returns to Home tab | Implemented in `mobile/App.tsx` lines 78-92 & 254-260; interactive simulator test not run | **BLOCKED (Runtime Device)** | Source verified | Added `KeyboardAvoidingView` in `mobile/App.tsx` |
| 7 | Code-Level Verification: Quote Refresh & Deep Links | `AppState` `'active'` listener refreshes active comparison quotes on app resume; `launchProviderHandoff` checks `Linking.canOpenURL` and prompts Web / Play Store / App Store if app not installed | Implemented in `mobile/App.tsx` lines 133-140 & `mobile/src/services/deepLink.ts`; native app switching requires physical device with provider apps | **BLOCKED (Runtime Device)** | Source + Metro bundle verified | None |
| 8 | Code-Level Verification: Push Notification Registration | Requests `Notifications.requestPermissionsAsync()`, sets Android `'fare-alerts'` channel, sends token to `/api/v1/smart/devices/register` | Implemented in `mobile/src/services/pushNotifications.ts`; real FCM/APNs delivery requires Firebase/Apple keys + EAS build | **BLOCKED (Credentials & Device)** | Source verified | None |
| 9 | Native Android APK/AAB & iOS IPA Compilation | Build signed native Android APK/AAB and iOS IPA | `ANDROID_HOME` unset, `adb`/`gradle` not on `PATH`, `eas-cli` not installed/logged in, and no macOS/Xcode for iOS | **BLOCKED (Native Tooling/Mac)** | `Get-Command adb/gradle/eas` -> `NOT FOUND` | Documented exact build steps in `SETUP_AND_DEPLOYMENT.md` & `FINAL_BLOCKERS.md` |
