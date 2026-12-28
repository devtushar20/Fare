# FARE — Mobile Screen Space Optimization & Responsive UI Fix Report

**Date:** 2026-12-28  
**Verified Builds:**
- `web/`: `tsc --noEmit` + `tsc -b && vite build` -> `dist/assets/index-DsMYdH3X.js` (`389.60 kB`), `index-CtFyMjXz.css` (`42.54 kB`) (`8.75s`)
- `mobile/`: `npm run typecheck` (`tsc --noEmit`, exited `0`)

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
7. **Uneven Bottom Navigation Tab Spacing:**
   - `BottomNav.tsx` used variable-width flex items inside a narrow pill with `8px` bottom padding, creating asymmetrical spacing between `Home`, `Compare`, `History`, and `Saved` pills and tight bottom breathing room (`media_1798445056018_df782739.jpg`).

---

## 2. Files Modified

| File | Purpose of Changes |
|---|---|
| [index.html](file:///c:/Users/Aakash/Desktop/Fare/web/index.html) | Added `interactive-widget=resizes-content` + `viewport-fit=cover` and inline FARE SVG favicon (fixes `404`). |
| [index.css](file:///c:/Users/Aakash/Desktop/Fare/web/src/index.css) | Added `100vh` fallback + `100dvh` full-viewport rules, `overscroll-behavior: none`, `touch-action: manipulation`, `.safe-top` / `.safe-bottom` (`max(12px, env(safe-area-inset-bottom))`), `clamp(96px, calc(100dvh - 205px), 220px)` `.dropdown-scroll`, and `@media (max-height: 480px) and (orientation: landscape)` compact rules. |
| [App.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/App.tsx) | Switched root container to `h-[100dvh]`, added `ResizeObserver` + `visualViewport` listener measuring rendered `.fare-search-card` and `nav .glass-light` bounds into `safePadding`, hid mobile `BottomNav` while `activeField !== null` (keyboard/search focus), and positioned bottom sheets at `bottom-[82px] sm:bottom-[84px]` so sheets never overlap `BottomNav`. |
| [FareMap.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/FareMap.tsx) | Added `ResizeObserver` + `visualViewport` calling `map.invalidateSize({ animate: false })`, positioned right map controls dynamically in the exact unobstructed vertical middle band (`controlsTopPx`), added dynamic `computeFitPadding()` + `centerSinglePointInVisibleArea()` optical centering, and aligned status chips above `BottomNav`. |
| [SearchHeader.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/SearchHeader.tsx) | Compact mobile spacing (`p-2.5 sm:p-4`, `py-2 sm:py-2.5` inputs, `py-2.5 sm:py-3` CTA, `sm:max-w-[360px] md:max-w-[420px]`), reducing mobile header height from `227px` to `195px` while preserving every control and desktop proportions. |
| [BottomNav.tsx](file:///c:/Users/Aakash/Desktop/Fare/web/src/components/BottomNav.tsx) | Switched inner pill container to a symmetrical 4-column CSS grid (`p-1.5 shadow-nav grid grid-cols-4 gap-1 w-full max-w-[304px] sm:max-w-[336px]`), uniform `py-2 px-1` tab cells, and `hideOnMobile` during active search input (`hidden sm:block`). |
| [App.tsx (Mobile)](file:///c:/Users/Aakash/Desktop/Fare/mobile/App.tsx) | Updated Expo `styles.navPill` (`width: '100%', maxWidth: 320`) and `styles.navItem` (`flex: 1, alignItems: 'center', justifyContent: 'center', paddingVertical: 8, borderRadius: 99, gap: 3`) for equal-width symmetrical tab spacing across Android and iOS. |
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

All 10 viewports recorded **0 console errors**, **0 uncaught page errors**, **`horizontalOverflow: false`**, **`controlsOverlapHeader: false`**, **`controlsOverlapNav: false`**, **`pickupHiddenByHeader: false`**, and **`overlapsBottomNav: false`** (`CompareSheet` verified across mobile, tablet, and desktop):

| Viewport / Scenario | Header (`px`) | Bottom Nav (`top..bottom`) | Map Controls (`top..bottom`) | Pickup Marker (`y`) | Compare Sheet (`overlapsBottomNav`) | Result |
|---|---|---|---|---|---|---|
| `320x568` (Small Mobile) | `8..203` (`h=195`) | `495..556` (`h=61`) | `263..413` (`h=150`) | `315..357` (visible) | `145..486` (`false`) | **PASS** |
| `360x640` (Addr Bar Expanded) | `8..203` (`h=195`) | `567..628` (`h=61`) | `299..449` (`h=150`) | `351..393` (visible) | — | **PASS** |
| `360x740` (Addr Bar Collapsed) | `8..203` (`h=195`) | `667..728` (`h=61`) | `349..499` (`h=150`) | `401..443` (visible) | `214..658` (`false`) | **PASS** |
| `375x667` (iPhone SE/8) | `8..203` (`h=195`) | `594..655` (`h=61`) | `313..463` (`h=150`) | `364..406` (visible) | — | **PASS** |
| `390x844` (iPhone 14/15) | `8..203` (`h=195`) | `771..832` (`h=61`) | `401..551` (`h=150`) | `453..495` (visible) | `256..762` (`false`) | **PASS** |
| `430x932` (Large Mobile) | `8..203` (`h=195`) | `859..920` (`h=61`) | `445..595` (`h=150`) | `497..539` (visible) | — | **PASS** |
| `768x1024` (Tablet) | `12..243` (`h=231`) | `950..1012` (`h=62`) | `393..563` (`h=170`) | `441..483` (visible) | `326..940` (`false`) | **PASS** |
| `1280x800` (Desktop) | `12..243` (`h=231`) | `726..788` (`h=62`) | `281..451` (`h=170`) | `329..371` (visible) | `236..716` (`false`) | **PASS** |
| `667x375` (Mobile Landscape) | `12..189` (`h=177`) | `301..363` (`h=62`) | `85..223` (`h=138`) | `117..159` (visible) | — | **PASS** |
| `390x440` (Keyboard Open + Search) | `8..203` (`h=195`) | Auto-hidden during focus | `215..349` (`h=134`) | `251..293` (visible) | — | **PASS** |

- **TypeScript + Vite Production Build (`web/`):** `npm run typecheck` + `npm run build` (`tsc -b && vite build`) exited with `0` (`8.75s`).
- **TypeScript Check (`mobile/`):** `npm run typecheck` (`tsc --noEmit`) exited with `0`.

---

## 5. Remaining Limitations
- All viewport, landscape, address-bar, and virtual-keyboard tests above were verified in **headless desktop Chromium via Playwright** (`hasTouch: true, isMobile: true`). Real-hardware verification on physical **Android Chrome** (system navigation bar + `interactive-widget` behavior) and **iOS Safari** (WebKit `env(safe-area-inset-bottom)` home indicator + visualViewport keyboard resize) should be performed during device QA.
