````md
# Agent.md — Social Media Intelligence Cyber Dashboard

## Design Goal
Redesign the entire Social Media Analytics dashboard into a **minimalist, premium cyber-intelligence interface**.  
The UI should feel like a modern SOC / intelligence operations dashboard — futuristic but professional, clean, and highly usable.

## 1. Overall Visual Style
- Minimalist cyber aesthetic
- Dark, sophisticated interface
- Sharp but subtle futuristic elements
- Avoid excessive neon, glow, gradients, and visual noise
- Prioritize information hierarchy and readability
- Use generous whitespace
- Consistent spacing throughout the application
- Prefer flat surfaces with subtle borders over heavy cards

## 2. Color Scheme

### Base Colors
- Background: `#080B10`
- Secondary Background: `#0D1117`
- Panel Background: `#11161D`
- Elevated Surface: `#161C24`
- Border: `#242C36`

### Text
- Primary: `#F1F5F9`
- Secondary: `#94A3B8`
- Muted: `#64748B`

### Cyber Accent Colors
- Cyan: `#00E5FF`
- Electric Blue: `#3B82F6`
- Green: `#22C55E`
- Orange: `#F59E0B`
- Red: `#EF4444`
- Purple: `#A855F7`

Use accent colors sparingly for:
- Alerts
- Important metrics
- Active states
- Charts
- Status indicators
- Data classifications

## 3. Layout & Margins

### Global
- Desktop page padding: `24–32px`
- Section spacing: `24–32px`
- Card internal padding: `18–24px`
- Grid gap: `16–20px`
- Border radius: `8–12px`
- Avoid excessive rounded/pill-shaped components

### Sidebar
- Width: `240–260px`
- Fixed vertical navigation
- Compact navigation items
- Clear active-state indicator
- Minimal icons with short labels

### Main Content
- Maximum content width: `1600px`
- Use CSS Grid for dashboard layouts
- Maintain consistent column alignment
- Allow important analytics panels to span multiple columns

## 4. Dashboard Elements

Include:

- Global overview / command center
- Platform activity
- Audience analytics
- Sentiment analysis
- Engagement metrics
- Trending topics
- Demographic intelligence
- Network / relationship mapping
- Influencer analysis
- Geographic distribution
- Real-time activity feed
- Alerts & anomalies
- Platform comparison
- Historical trends

## 5. Cards

Cards should be:
- Flat dark surfaces
- Thin `1px` borders
- Subtle elevation
- Minimal shadows
- Consistent padding
- Clear typography hierarchy

Avoid:
- Huge rounded cards
- Excessive gradients
- Glassmorphism everywhere
- Heavy shadows
- Excessive glowing borders

## 6. Charts

Charts should have a **cyber intelligence / data terminal aesthetic**.

- Dark backgrounds
- Thin grid lines
- Minimal axis labels
- Cyan / blue / green accent lines
- Red/orange only for warnings
- Smooth but subtle animations
- Tooltips should be compact and informative
- Avoid unnecessary 3D charts

Preferred:
- Line charts
- Area charts
- Bar charts
- Donut charts
- Heatmaps
- Network graphs
- Geographic maps
- Timeline visualizations

## 7. Typography

Use a modern technical font combination.

Preferred:
- `Inter`
- `Manrope`
- `Space Grotesk`

For technical/data elements:
- `JetBrains Mono`

Typography should be:
- Clean
- Compact
- High contrast
- Strong hierarchy

Avoid oversized headings.

## 8. Cyber Details

Use subtle intelligence-dashboard details:

- Tiny status indicators
- Live connection indicators
- `LIVE` labels
- Data timestamps
- System status badges
- Small monospace metadata
- Subtle grid patterns
- Thin divider lines
- Minimal scan-line effects only where appropriate
- Small notification/alert indicators

These should enhance the interface without becoming decorative clutter.

## 9. Animations

Keep animations extremely subtle.

Use:
- 150–250ms transitions
- Smooth hover states
- Chart updates
- Small pulse indicators for live data
- Sidebar transitions
- Fade/slide for panels

Avoid:
- Constant glowing animations
- Excessive particle effects
- Large transitions
- Distracting background animations

## 10. Component Rules

Every component must follow the same design system:

```text
Dark Surface
   ↓
Thin Border
   ↓
Clear Heading
   ↓
Primary Data
   ↓
Supporting Metadata
````

Maintain consistent:

* Padding
* Border radius
* Typography
* Icon sizing
* Colors
* Spacing
* Hover behavior

## 11. Overall Feel

The final dashboard should look like:

**Cyber Intelligence Platform + Bloomberg Terminal + Modern SOC Dashboard**

but significantly cleaner and more minimalist.

The interface should communicate:

**Real-Time Intelligence → Data Analysis → Audience Understanding → Network Intelligence → Actionable Insights**

Prioritize **clarity, hierarchy, density, consistency, and usability** over decorative effects.

```
```
