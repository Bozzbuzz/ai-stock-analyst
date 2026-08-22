# Design Handoff Package — AI Advisor Module (`/advisor`)

**Versi**: 14.1  
**Tanggal**: 2026-08-23  
**Modul**: AI Portfolio Advisor (`templates/advisor_dashboard.html`)  
**Tujuan**: Panduan komponen, tokens visual, dan keputusan UX untuk tim design profesional.

---

## 1. Inventori Komponen UI (`/advisor`)

| Komponen | Selector / Element | Deskripsi & Behavior | State Saat Ini |
|---|---|---|---|
| **Header Badge** | `.badge.bg-primary.bg-opacity-25` | Indikator versi modul (`AI Advisor v14.1`) & status koneksi portofolio | Default static |
| **Account Selector** | `#account-filter` | Dropdown alokasi multi-akun (Agregat vs Spesifik institusi) | Interactive (`onchange`) |
| **Macro Context Banner** | `#macro-banner-card` | Banner 3 indikator makroekonomi (BI-Rate, Inflasi YoY, USD/IDR) + Disclaimer | Skeleton → Live API |
| **Global Error Alert** | `#stat-cards-error` | Banner error global dengan tombol **Coba Lagi** jika API `/analyze` gagal | Dynamic Toggle (`d-none`) |
| **5 Stat Cards Highlights** | `.col-6.col-md-2-4` | Cards: Total Portfolio Value, Fair Value Upside, Risk VaR 95%, TWR/XIRR Returns, Technical Health | Shimmer Skeleton → Realtime Data |
| **Strategic Recommendation Cards** | `#recommendations-container` | Kartu sinyal BUY (Accumulate), HOLD, dan SELL / TRIM dengan confidence score | Shimmer Skeleton → Signal List / Empty State |
| **Rebalancing CTA** | `.btn-outline-success` / `.btn-outline-danger` | Button aksi menuju modal Rebalancing Simulator (`/portfolio#target-allocation-modal`) | Direct Link |
| **Advisor Chat Agent Box** | `#chat-messages` | Chat container 600px overflow-y auto dengan markdown rendering & scroll lock | Session Storage Persist |
| **Chat Typing Indicator** | `.typing-dots` | Animasi 3 titik berkedip saat LLM sedang memproses respon chat | Dynamic Toggle |
| **Quota Badge** | `#chat-rate-limit` | Header badge kuota query jam-an (`remaining/max queries/hr`) | Dynamic color (Green / Amber) |

---

## 2. Token Visual & Design Reference

```css
/* Color System Tokens (Dark Glassmorphism Baseline) */
--bg-main: #0b1220;
--card-bg: rgba(17, 24, 39, 0.6);
--card-border: rgba(255, 255, 255, 0.08);
--card-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);

/* Status & Signal Colors */
--signal-buy-bg: rgba(25, 135, 84, 0.1);
--signal-buy-border: #198754;
--signal-hold-bg: rgba(13, 202, 240, 0.1);
--signal-hold-border: #0dcaf0;
--signal-sell-bg: rgba(220, 53, 69, 0.1);
--signal-sell-border: #dc3545;

/* Typography */
Font-Family: 'Plus Jakarta Sans', 'Outfit', sans-serif;
```

---

## 3. Scope UX yang SUDAH Diperbaiki (Engineering Level)

1. **Skeleton / Shimmer Loading**: Seluruh 5 stat cards, macro indicators, dan recommendation board kini memiliki skeleton loading state (`.skeleton-shimmer`) saat menunggu respon API — mencegah angka `Rp 0` atau `0/100` membingungkan user.
2. **Typing Indicator**: Chat agent memiliki animasi titik berkedip (*Advisor sedang menganalisis...*) dan input form ter-disable saat proses berlangsung.
3. **Markdown Rendering**: Balasan agent ter-format rapi (bold, italic, inline code, list item dengan bullet icon, line break) via `formatAdvisorMarkdown()`.
4. **Session Storage Persistence**: Percakapan chat tersimpan di `sessionStorage` per akun. User tidak kehilangan konteks percakapan saat reload halaman, dan terdapat tombol **Clear Chat History**.
5. **Hierarchy Visual Rekomendasi**: Sinyal BUY (Confidence tinggi) dan SELL (Urgent/High Risk) diberi aksen border & glow terpisah + CTA langsung ke simulator rebalancing.
6. **Error State & Empty State**: Hadir pesan visual transparan + tombol retry jika API mengalami gangguan atau jika akun tidak memiliki holdings.

---

## 4. Keputusan Visual & UX Terbuka untuk Tim Design Profesional

> [!NOTE]  
> Poin-poin di bawah ini sengaja ditahan oleh engineering agar dapat diputuskan sepenuhnya oleh **Tim Design Profesional**:

1. **Redesign Layout Chat Box vs Recommendation Board**:
   - Apakah kolom 7:5 (Desktop) sudah optimal atau lebih baik disajikan dalam tabbed layout / floating widget?
2. **Micro-interactions & Animations**:
   - Transisi kartu rekomendasi saat disaring per akun (fade-in / slide-up animation).
3. **Grafik / Gauge Visualisasi Confidence**:
   - Mengganti teks `Confidence 85%` dengan SVG Donut / Gauge meter visual yang lebih impresif.
4. **Dark / Light Mode Fine-Tuning**:
   - Penyesuaian tema terang (Light theme contrast adjustment) untuk elemen glassmorphism chat agent.
