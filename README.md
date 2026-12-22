# Campus Meal Pass — Swiggy Concept Prototype

A zero-dependency, interactive single-file concept prototype illustrating a flexible campus tiffin & meal pass experience. It pairs a mobile **Student app** flow with a live-synced **Kitchen view** partner console.

> **Concept disclaimer:** All prices, menus, rider details, QR codes, and kitchen counts are sample demo data stored locally in the browser (`localStorage`). No real backend, OTP SMS, or payment processing is connected.

## Quick Start

1. **Open the prototype:** Double-click [`index.html`](./index.html) in any modern browser (Chrome, Edge, Safari, Firefox). No build step or server is required.
2. **Run automated checks:**
   ```bash
   node verify_app.js
   ```

## Features

### Student App (Mobile Frame)
- **Onboarding & Verification:** Indian mobile number validation (`+91`, starts with `6–9`), 4-digit OTP flow with auto-advance, backspace navigation, 4-digit paste support, and `Enter`-key submit across every step.
- **Student Discount Verification:** Validates `.edu`, `.edu.in`, and `.ac.in` campus emails to unlock an extra **10% student discount** (or skip for regular pricing).
- **Plan Builder:**
  - Duration: **1 week** (`0% off`), **15 days** (`5% off`), **1 month** (`10% off`)
  - Daily meals: toggle **Breakfast** (`₹50`), **Lunch** (`₹80`), **Dinner** (`₹80`) (at least 1 required)
  - Diet: **Veg** or **Non-veg** (`+₹20` per meal)
  - Delivery point: **Hostel Block A**, **Hostel Block B**, or **Main gate**
  - Collapsible **Weekly lunch menu** preview that adapts automatically to Veg / Non-veg
- **My Meal Pass:**
  - Deterministic **Pass ID** (`CMP-2026-XXXX`), Pickup PIN, and toggleable demo **QR pass** (inline SVG)
  - **Tomorrow's lunch** controls: **Confirm** / **Skip (cut-off 9 PM)** with instant meal credits and real-time kitchen sync
  - **Pause / Resume** meal pass toggle
  - **5-star meal rating** synced straight to the Kitchen view
  - Expandable **Meal credit ledger** & **Weekly lunch menu**

### Kitchen View (Annapurna Campus Kitchen)
- **Live Demand Forecast:** Confirmed vs. skipped lunches, Veg / Non-veg split bar, and dynamic **Suggested lunch prep** (`ceil(confirmed × 1.05)`).
- **Meal-Time Breakdown:** Bar chart cards for Breakfast (`88`), Lunch (live-synced), and Dinner (`120`).
- **Delivery Batches by Location:** Total, **Veg**, and **Non-veg** crate counts per drop point (`Hostel Block A`, `Hostel Block B`, `Main gate`), highlighting the student's selected hostel.
- **Live Student Sync Activity:** Streams real-time actions from the Student app tab, paired with an **Updated** indicator badge on the Kitchen tab when viewed from the Student app.
- **Latest Student Rating & Export CSV:** Shows the latest meal rating and exports tomorrow's dispatch summary as `campus-kitchen-dispatch.csv`.

### General Polish
- **Light & Dark Themes** with WCAG AA contrast and `tabular-nums` alignment
- **Local Persistence** via `localStorage` (`campus_meal_pass_v1`), cleared cleanly by **Reset**
- **Keyboard & Accessibility** support (`aria-pressed`, `role="switch"`, `aria-checked`, `aria-live`, `prefers-reduced-motion`)
- **Offline-safe:** Inline SVG icon/favicon and deterministic QR matrix (Google Fonts `Inter` degrades gracefully to system UI fonts offline)

## Pricing Formula

1. `dailyRate = sum(selected meal base prices) + (nonveg ? selectedMealCount × ₹20 : 0)`
2. `grossTotal = dailyRate × days`
3. `afterDuration = grossTotal - round(grossTotal × durationDiscountRate)`
4. `finalTotal = afterDuration - (isStudentVerified ? round(afterDuration × 0.10) : 0)`

| Scenario (Lunch + Dinner) | Gross | After Discounts |
| --- | ---: | ---: |
| 1 week · Veg · Verified | ₹1,120 | **₹1,008** |
| 15 days · Veg · Unverified | ₹2,400 | **₹2,280** |
| 15 days · Veg · Verified | ₹2,400 | **₹2,052** |
| 1 month · Veg · Verified | ₹4,800 | **₹3,888** |
| 1 month · Non-veg · Verified | ₹6,000 | **₹4,860** |

## Baseline Kitchen Data

| Location | Total | Veg | Non-veg | Dispatch |
| --- | ---: | ---: | ---: | --- |
| Hostel Block A | 48 | 32 | 16 | 12:15 PM · Ravi Kumar |
| Hostel Block B | 52 | 35 | 17 | 12:25 PM · Suresh M. |
| Main gate | 42 | 29 | 13 | 12:35 PM · Vikram R. |
| **Total Confirmed** | **142** | **96** | **46** | **Prep: 150** (incl. 5% buffer) |

## Project Structure

```text
campus-meal-pass/
├── index.html       # Standalone single-file prototype (HTML, CSS, JS)
├── verify_app.js    # Zero-dependency Node.js assertion suite (14 test groups)
└── README.md        # Documentation and pricing/baseline reference
```
