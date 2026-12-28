# FARE — Mobile Screen Space Optimization & Responsive UI Fix Report

**Date:** 2026-12-28  
**Verified Build:** `web/` (`tsc -b && vite build` -> `dist/assets/index-CVjXpj8E.js` `389.64 kB`, `index-DRVUDfj3.css` `42.71 kB`)

---

## 1. Root Causes Identified (Measured Before Fixes)

1. **Map Controls Overlap on Compact Mobile (`320x568`):**
   - Right floating map controls used static `top-1/2 -translate-y-1/2`, placing their top at `y=199px` while the Search Card bottom sat at `y=239px` (`controlsOverlapHeader: true` — Fit Route button clipped behind the Search Card).
2. **Mobile Landscape (`667x375`) Collision & Hidden Pickup Pin:**
   - Because `667px >= 640px` (`sm:`), desktop `sm:` card padding (`231px` height) applied on mobile landscape, leaving only `60px` vertical clearance above BottomNav (`y=243..303`), completely hiding the `Pickup` pin behind the Search Card (`before_home_landscape_667x375.png`).
3. **Hardcoded `fitBounds` Padding Breaking Short Viewports & Single-Pin Centering:**
   - `FareMap.tsx` hardcoded `paddingTopLeft: [40, 240], paddingBottomRight: [40, 140]` (`380px` vertical padding), ignoring actual header/nav heights and causing over-padding on viewports `< 420px` (landscape or keyboard open). Single-pin `panTo` ignored top/bottom overlay occlusion.
4. **Top Search Card Vertical Bloat & Viewport Height (`100vh` vs `100dvh`):**
   - `html, body, #root` used `height: 100%` without `100dvh` or `interactive-widget=resizes-content`; mobile Search Card consumed `227px` (`top=12, bottom=239`), plus `CompareSheet.tsx` / `HistorySheet.tsx` / `SavedSheet.tsx` used `vh` instead of `dvh` and wrapped `"OSRM road route"` onto two lines at `390px`.
5. **Keyboard-Open Collision with Bottom Navigation (`390x440`):**
   - When typing into Destination with the virtual keyboard shrinking the viewport (`390x440`), fixed `BottomNav` overlapped the `Compare Rides` CTA at the bottom of the expanded Search Card, and `.dropdown-scroll` used static `max-height: 230px`.
6. **Console `404` on `/favicon.ico`:**
   - Missing favicon caused a `404` resource error in headless Chromium on initial load.

---

## 2. Files Modified

| File | Purpose of Changes |
|---|---|
| [index.html](file:///c:/Users/Aakash/Desktop/Fare/web/index.html) | Added `interactive-widget=resizes-content` + `viewport-fit=cover` and inline FARE SVG favicon (fixes `404`). |
| [index.css](file:///c:/Users/Aakash/Desktop/Fare/web/src/index.css) | Added `100vh` fallback + `100dvh` full-viewport rules, `overscroll-behavior: none`, `touch-action: manipulation`, tighter mobile `.safe-top`/`.safe-bottom`, `clamp(96px, calc(100dvh - 205px), 220px)` `.dropdown-scroll`, and `@media (max-height: 480px) and (orientation: landscape)` compact rules. |
| [App.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/App.tsx) | Switched root container to `h-[100dvh]`, added `ResizeObserver` + `visualViewport` listener measuring rendered `.fare-search-card` and `nav .glass-light` bounds into `safePadding`, hid mobile `BottomNav` while `activeField !== null` (keyboard/search focus), and aligned bottom sheets cleanly (`bottom-[66px] sm:bottom-[80px]`). |
| [FareMap.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/FareMap.tsx) | Added `ResizeObserver` + `visualViewport` calling `map.invalidateSize({ animate: false })`, positioned right map controls dynamically in the exact unobstructed vertical middle band (`controlsTopPx`), added dynamic `computeFitPadding()` + `centerSinglePointInVisibleArea()` optical centering, and aligned status chips above `BottomNav`. |
| [SearchHeader.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/SearchHeader.tsx) | Compact mobile spacing (`p-2.5 sm:p-4`, `py-2 sm:py-2.5` inputs, `py-2.5 sm:py-3` CTA, `sm:max-w-[360px] md:max-w-[420px]`), reducing mobile header height from `227px` to `195px` while preserving every control and desktop proportions. |
| [BottomNav.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/BottomNav.tsx) | Added `hideOnMobile` during active search input (`hidden sm:block`), tightened mobile pill padding (`px-2.5 min-[360px]:px-3.5 sm:px-4`) and compact vertical spacing (`py-1 sm:py-1.5`). |
| [CompareSheet.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/CompareSheet.tsx), [HistorySheet.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/HistorySheet.tsx), [SavedSheet.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/SavedSheet.tsx) | Switched heights/max-heights from `vh` to `dvh` (`calc(100dvh - 108px)`) and condensed route subtitle (`OSRM road`) to stay single-line on mobile. |

---

## 3. Before-and-After Visual Comparisons

| Scenario | Before | After |
|---|---|---|
| **Mobile `320x568` (Fit Route overlaps Search Card before -> fixed after)** | ![Before 320x568](screenshots/before_home_320x568.png) | ![After 320x568](screenshots/after_home_320x568.png) |
| **Mobile `390x844` Home (Compact Search Card + Optical Map Center)** | ![Before 390x844](screenshots/before_home_390x844.png) | ![After 390x844](screenshots/after_home_390x844.png) |
| **Mobile `390x844` Route & Compare Sheet** | ![Before Route 390x844](screenshots/before_route_390x844.png) | ![After Route 390x844](screenshots/after_route_390x844.png) |
| **Mobile `390x844` Compare View** | ![Before Compare 390x844](screenshots/before_compare_390x844.png) | ![After Compare 390x844](screenshots/after_compare_390x844.png) |
| **Mobile Landscape `667x375` (Pickup hidden before -> fully visible right canvas after)** | ![Before Landscape](screenshots/before_home_landscape_667x375.png) | ![After Landscape](screenshots/after_home_landscape_667x375.png) |
| **Keyboard Open `390x440` (Search + Dropdown + CTA cleanly clear without BottomNav collision)** | — | ![After Keyboard 390x440](screenshots/after_keyboard_390x440.png) |
| **Desktop `1280x800` (Approved desktop layout preserved)** | ![Before Desktop](screenshots/before_home_desktop_1280x800.png) | ![After Desktop](screenshots/after_home_desktop_1280x800.png) |

---

## 4. Multi-Viewport Test Results (Playwright Headless Chrome)

All 10 viewports recorded **0 console errors**, **0 uncaught page errors**, **`horizontalOverflow: false`**, **`controlsOverlapHeader: false`**, **`controlsOverlapNav: false`**, and **`pickupHiddenByHeader: false`**:

| Viewport / Scenario | Header (`px`) | Bottom Nav (`top..bottom`) | Map Controls (`top..bottom`) | Pickup Marker (`y`) | Dropdown Clipped | Result |
|---|---|---|---|---|---|---|
| `320x568` (Small Mobile) | `8..203` (`h=195`) | `510..560` (`h=51`) | `270..420` (`h=150`) | `321..363` (visible) | `false` (`220px`) | **PASS** |
| `360x640` (Addr Bar Expanded) | `8..203` (`h=195`) | `582..632` (`h=51`) | `306..456` (`h=150`) | `357..399` (visible) | — | **PASS** |
| `360x740` (Addr Bar Collapsed) | `8..203` (`h=195`) | `682..732` (`h=51`) | `356..506` (`h=150`) | `407..449` (visible) | `false` (`220px`) | **PASS** |
| `375x667` (iPhone SE/8) | `8..203` (`h=195`) | `609..659` (`h=51`) | `319..469` (`h=150`) | `370..412` (visible) | — | **PASS** |
| `390x844` (iPhone 14/15) | `8..203` (`h=195`) | `786..836` (`h=51`) | `408..558` (`h=150`) | `459..501` (visible) | `false` (`220px`) | **PASS** |
| `430x932` (Large Mobile) | `8..203` (`h=195`) | `874..924` (`h=51`) | `452..602` (`h=150`) | `503..545` (visible) | — | **PASS** |
| `768x1024` (Tablet) | `12..243` (`h=231`) | `952..1012` (`h=60`) | `394..564` (`h=170`) | `442..484` (visible) | `false` (`220px`) | **PASS** |
| `1280x800` (Desktop) | `12..243` (`h=231`) | `728..788` (`h=60`) | `282..452` (`h=170`) | `330..372` (visible) | `false` (`220px`) | **PASS** |
| `667x375` (Mobile Landscape) | `12..189` (`h=177`) | `303..363` (`h=60`) | `86..224` (`h=138`) | `118..160` (visible) | — | **PASS** |
| `390x440` (Keyboard Open + Search) | `8..203` (`h=195`) | Auto-hidden during focus | `222..356` (`h=134`) | `257..299` (visible) | `false` (`220px`) | **PASS** |

- **TypeScript + Vite Production Build:** `npm run build` (`tsc -b && vite build`) exited with `0` (`5.98s`).

---

## 5. Remaining Limitations
- All viewport, landscape, address-bar, and virtual-keyboard tests above were verified in **headless desktop Chromium via Playwright** (`hasTouch: true, isMobile: true`). Real-hardware verification on physical **Android Chrome** (system navigation bar + `interactive-widget` behavior) and **iOS Safari** (WebKit `env(safe-area-inset-bottom)` home indicator + visualViewport keyboard resize) should be performed during device QA.
