# Knowledge Assistant – Design System

## 1. Project Overview

### Application
Knowledge Assistant – A multi-user, multi-purpose AI knowledge-management and conversational assistant for individuals and organisations. Users create workspaces, upload information and receive answers grounded in authorized sources.

### Purpose of This Document
This document defines the visual design system, UI components, page layouts, interaction patterns and responsive behaviour of the application.

Codex must use this document as the primary design reference whenever creating or modifying frontend components.

### Design Goals

- Clean, modern and professional interface.
- Simple navigation and intuitive user experience.
- Consistent visual appearance across all pages.
- Responsive design for desktop, tablet and mobile.
- Easy-to-read AI responses and document references.
- Minimal visual clutter.
- Reusable UI components.
- Accessible controls and readable typography.

---

## 2. Design Philosophy

### Overall Visual Direction

Use a warm, editorial-inspired interface with:

- Warm cream backgrounds.
- Dark charcoal typography.
- Muted coral as the primary brand accent.
- Subtle borders and carefully structured cards.
- Elegant serif headings combined with modern sans-serif body text.
- Minimal shadows and restrained animations.

The design should feel like a professional knowledge-management product rather than a generic chatbot template.

### Implementation reference

Use [the HTML shell](frontend/index.html), [shared styles](frontend/assets/css/style.css) and [interaction code](frontend/assets/js/app.js) together. Keep the application's visual identity independent. The sections below describe implemented screens and design targets. A target is not a claim of tested accessibility or browser support.

### User Experience Principles

1. Keep navigation predictable.
2. Make important actions easy to discover.
3. Avoid unnecessary visual elements.
4. Display clear loading and processing states.
5. Provide useful feedback after user actions.
6. Keep important information visible.
7. Maintain consistent spacing, typography and colours.

---

## 3. Color System

Use CSS variables for all colours. Avoid repeating raw colour values throughout the stylesheets.

### Primary Colours

| Token | Colour | Usage |
|---|---|---|
| Primary | #CC785C | Brand accent |
| Primary Hover | #A9583E | Hover and active accent |
| Primary Button | #A9583E | Main CTA background |
| Primary Light | #F5E5DE | Selected states and subtle highlights |
| Primary Disabled | #E6DFD8 | Disabled elements |

Use white or another sufficiently contrasting text colour on primary buttons. Do not use low-contrast combinations.

### Background Colours

| Token | Colour | Usage |
|---|---|---|
| Main Background | #FAF9F5 | Main application background |
| Soft Background | #F5F0E8 | Secondary sections |
| Card Background | #EFE9DE | Highlighted content cards |
| Strong Cream | #E8E0D2 | Selected containers |
| Dark Surface | #181715 | Dark panels |
| Dark Elevated | #252320 | Elevated dark components |

### Text Colours

| Token | Colour | Usage |
|---|---|---|
| Primary Text | #141413 | Main headings |
| Strong Text | #252523 | Important content |
| Body Text | #3D3D3A | Regular paragraphs |
| Muted Text | #6C6A64 | Secondary information |
| Soft Text | #8E8B82 | Captions and timestamps |
| Text on Dark | #FAF9F5 | Text on dark surfaces |

### Semantic colour targets

| Token | Colour | Usage |
|---|---|---|
| Success | #5DB872 | Completed and successful states |
| Warning | #D4A017 | Warnings and pending actions |
| Error | #C64545 | Errors and destructive actions |
| Info | #5DB8A6 | Informational indicators |

### CSS Variables

```css
:root {
    --color-primary: #CC785C;
    --color-primary-hover: #A9583E;
    --color-primary-button: #A9583E;
    --color-primary-light: #F5E5DE;

    --color-background: #FAF9F5;
    --color-background-soft: #F5F0E8;
    --color-card: #EFE9DE;
    --color-cream-strong: #E8E0D2;

    --color-dark: #181715;
    --color-dark-elevated: #252320;

    --color-text-primary: #141413;
    --color-text-strong: #252523;
    --color-text-body: #3D3D3A;
    --color-text-muted: #6C6A64;
    --color-text-soft: #8E8B82;
    --color-text-on-dark: #FAF9F5;

    --color-border: #E6DFD8;
    --color-border-soft: #EBE6DF;

    --color-info: #5DB8A6;
}
```

---

## 4. Typography

Use a combination of serif display typography and modern sans-serif interface typography.

### Font Families

**Headings:**
- Primary: Cormorant Garamond.
- Fallback: Georgia, serif.

**Body and UI:**
- Primary: Inter.
- Fallback: Arial, sans-serif.

**Code:**
- Primary: JetBrains Mono.
- Fallback: monospace.

Use Google Fonts or locally available open-source fonts.

### Typography targets

| Element | Size | Weight |
|---|---:|---:|
| Main Page Heading | 40–58px on desktop | 500 |
| Section Heading | 28px | 500 |
| Card Heading | 20px | 600 |
| Subheading | 16px | 600 |
| Body Large | 16px | 400 |
| Body Regular | 14px | 400 |
| Caption | 12px | 400 |
| Button | 14px | 500 |
| Code | 14px | 400 |

### Typography Rules

- Use Cormorant Garamond for prominent page headings.
- Use Inter for navigation, body text, buttons and forms.
- Use JetBrains Mono for code snippets.
- Keep paragraphs easy to scan.
- Maintain consistent line heights.
- Avoid excessive bold text.
- Do not use serif typography for every small interface element.

---

## 5. Layout and Spacing

### Application Layout

The authenticated application should use a dashboard-style layout.

The main application consists of:

1. Left navigation sidebar.
2. Main content area.
3. Optional contextual panels.
4. Responsive navigation for smaller screens.

### Sidebar

Desktop sidebar:

- Width: approximately 260px.
- Fixed or sticky positioning.
- Full viewport height.
- Cream background.
- Subtle right border.
- Scrollable navigation area when necessary.

The sidebar must support collapsing into an icon-only layout.

### Main Content Area

- Occupy the remaining available screen width.
- Use consistent internal padding.
- Avoid unnecessary horizontal scrolling.
- Keep the chat workspace centred.
- Use a sensible maximum width for long-form content.

### Spacing Scale

Use a 4px spacing system.

| Token | Value |
|---|---:|
| xxs | 4px |
| xs | 8px |
| sm | 12px |
| md | 16px |
| lg | 24px |
| xl | 32px |
| xxl | 48px |

### Border Radius

| Element | Radius |
|---|---:|
| Small badges | 4px |
| Dropdowns | 6px |
| Inputs | 8px |
| Buttons | 8px |
| Cards | 12px |
| Large containers | 16px |
| Pills | 9999px |

### Borders and Shadows

- Use subtle one-pixel borders.
- Avoid heavy shadows.
- Use shadows only for dropdowns, popovers and elevated overlays.
- Prefer background contrast over excessive shadows.

---

## 6. Navigation and workspace context

The header contains the application mark, name and collapse control. The 258px sidebar collapses to a 78px icon rail on desktop. Hide the workspace conversation list when collapsed. Keep icon labels available to assistive technology. Navigation scrolls independently of the account controls.

| Area | Items in display order |
| --- | --- |
| Main | Dashboard, New Chat, Chat History |
| Knowledge | Workspaces, Documents, Search |
| This workspace | Recent conversations and a new chat action when in context |
| Account | Settings, Help, account details and logout |
| Workspace tabs | Overview, Documents, Search, Members, Chat history |

Highlight the active route or tab using the coral accent and a second visual cue. Workspace names come from the API. Never assume that a displayed workspace grants permission to read a private conversation. Administration screens and password changes are future work.

## 7. Screens and interactions

### Sign in and registration

Use a centered form with visible labels, password visibility controls, field feedback and a disabled submit action while waiting. After successful registration, return the user to login. Clear submitted passwords after success. On logout, discard the current view and in-memory data. If logout cannot be confirmed, tell the user to retry.

### Dashboard and workspaces

Use a dark welcome area, compact statistics and a grid of workspace cards alongside a timeline limited to four events. Each workspace card includes its name, description, current role and member count. Keep workspace creation available in the empty state.

In workspace details, show owner, current role, membership count and creation date. Owners can edit the workspace and manage membership. Members can read shared material. Only owners and editors see document management actions. Keep **Start a chat** tied to this workspace.

### Documents

Offer file selection and drag-and-drop for PDF, DOCX and TXT. Show upload progress and individual outcomes. Keep processing and vector indexing status separate.

| Stage | Expected interaction |
| --- | --- |
| Uploaded | Show file details and offer processing to authorized users |
| Processing | Show activity and prevent duplicate processing |
| Chunked | Enable indexing when eligible |
| Indexing | Show progress while building vectors |
| Indexed | Include the document in search and chat selection |
| Failed | Explain the failure safely and offer the appropriate retry |

Support name, type and status filtering. Keep details and downloads available to authorized members. Confirm deletion. Never display private storage paths.

### Search, New Chat and sources

Make the workspace explicit. Global New Chat uses a placeholder when no workspace is selected. A workspace action carries its selection into chat. Explain when files still need indexing. Keep document selection optional. Show ranked search excerpts with source metadata and distinguish similarity from confidence.

Use a multiline composer, a busy state and a visible send action. Respect Enter-to-send preferences and keep Shift+Enter available for line breaks. Differentiate user and assistant messages. Keep copy and regenerate controls accessible. Render model and document content using text nodes and the supported inline formatting. Never insert provider HTML.

Show references alongside the answer using returned source IDs, filenames, excerpts and page numbers when present. If the answer lacks evidence, make that state visible without adding invented references.

### History, settings and help

Global history gathers the user's conversations across accessible workspaces. The workspace history tab and sidebar stay scoped to one workspace. Reopen a conversation using both workspace and conversation IDs. Renaming and deleting affect the user's private history.

Settings displays account details, security information, appearance and chat preferences. Browser storage holds preferences only. The detailed-response setting is saved locally and currently has no server-side effect. Help provides usage guidance.

## 8. Reusable Component Library

Create reusable components rather than duplicating HTML and CSS across pages.

### Buttons

Required variants:

- Primary.
- Secondary.
- Outline.
- Text.
- Icon.
- Danger.

States:

- Default.
- Hover.
- Active.
- Focus.
- Disabled.
- Loading.

### Input Fields

Required elements:

- Text input.
- Email input.
- Password input.
- Search input.
- Textarea.
- Select dropdown.

Include:
- Labels.
- Placeholder text.
- Validation messages.
- Focus indicators.
- Disabled styling.

### Cards

Required components:

- Statistics card.
- Document card.
- Conversation card.
- Suggested question card.
- Source reference card.
- User information card.

### Other Components

- Navigation sidebar.
- Top navigation.
- Chat message.
- Message composer.
- File upload area.
- Status badge.
- Dropdown menu.
- Modal dialog.
- Confirmation dialog.
- Toast notification.
- Loading indicator.
- Empty state.
- Pagination controls.
- Data table.

Use consistent component dimensions and spacing.

---

## 9. Interactive States

Every interactive component must have appropriate visual states.

### Loading

Examples:

- Chat response generation.
- Document uploading.
- Document processing.
- Dashboard data loading.

Use subtle spinners or skeleton loaders.

### Empty States

Examples:

- No conversations found.
- No documents uploaded.
- No search results.
- No recent activity.

Explain what the user can do next.

### Error States

Examples:

- Failed login.
- Invalid document format.
- Upload failure.
- Network error.
- Chat generation failure.

Display understandable messages rather than raw technical exceptions.

### Success States

Examples:

- Document uploaded.
- Document processed.
- Conversation renamed.
- Profile updated.

Use brief confirmation notifications.

---

## 10. Responsive Design

The application must work properly on desktop, tablet and mobile.

### Breakpoints

| CSS width | Behavior to preserve |
| --- | --- |
| Above 1100px | Multi-column dashboard and expanded or collapsed sidebar |
| Up to 1100px | Reduce columns and spacing as available width decreases |
| Up to 820px | Drawer navigation, backdrop and stacked content |
| Up to 560px | Compact spacing, wrapped controls and readable single-column content |

Check long filenames, workspace names, source excerpts and multiline messages at each breakpoint. Ensure the composer, dialogs, account controls and file actions remain reachable by keyboard and touch. Respect reduced-motion preferences.

---

## 11. Accessibility

Follow accessible interface practices.

Requirements:

- Maintain sufficient colour contrast.
- Use semantic HTML.
- Provide labels for form controls.
- Include descriptive accessible names for icon buttons.
- Support keyboard navigation.
- Make focus indicators visible.
- Do not rely only on colour to communicate status.
- Provide meaningful alternative text for informative images.
- Ensure dialogs have appropriate keyboard behaviour.

Use accessible colour combinations for normal text and controls.

---

## 12. Animations and Transitions

Use restrained animations.

Acceptable examples:

- Sidebar open and close.
- Dropdown appearance.
- Modal transitions.
- Message appearance.
- Loading indicators.
- Button state transitions.

Guidelines:

- Keep transitions short.
- Avoid distracting motion.
- Avoid excessive gradients and visual effects.
- Avoid particle backgrounds.
- Avoid unnecessary parallax or 3D effects.
- Respect the user's reduced-motion preference.

The application should prioritise performance and usability over animation.

---

## 13. Design Do's and Don'ts

### Do

- Use the defined colour variables.
- Maintain consistent typography.
- Use reusable components.
- Keep layouts clean.
- Give forms clear labels.
- Display meaningful loading and error states.
- Make the application mobile-friendly.
- Maintain consistent border radii.
- Use whitespace effectively.
- Keep chat responses readable.
- Clearly distinguish AI responses from source references.

### Don't

- Do not use random colours.
- Do not introduce unrelated colour themes.
- Do not use excessive shadows.
- Do not make every element a card.
- Do not overcrowd the sidebar.
- Do not use emoji icons.
- Do not use excessive animations.
- Do not create unnecessary gradients.
- Do not hardcode fake backend data into production UI.
- Do not display fake statistics or fabricated source references.
- Do not duplicate entire components across pages.

---

## 14. Frontend Implementation Guidelines

### General Rules

- Keep the design consistent across the application.
- Use reusable components wherever possible.
- Separate layout, styling and application logic.
- Keep CSS organised and maintainable.
- Use CSS variables for theme values.
- Use responsive layouts.
- Avoid unnecessary external dependencies.
- Maintain proper loading and error states.

### CSS Guidelines

Use CSS variables rather than repeating values.

Use Flexbox and CSS Grid for layouts.

Prefer reusable classes.

Avoid unnecessary `!important` declarations.

Avoid fixed widths that break responsive layouts.

### Icon Guidelines

Use a consistent outline icon library such as Lucide Icons.

All icons should have consistent sizing, stroke width and alignment.

Avoid mixing unrelated icon styles.

### Data Display

Use actual API data for all live screens. Keep synthetic fixtures in tests. Do not hardcode sample users, conversations, documents or dashboard statistics.

---

## 15. Design Acceptance Criteria

A page or component is considered complete only when:

1. It follows the defined design system.
2. It uses the correct typography and colours.
3. It works on desktop, tablet and mobile.
4. Interactive controls have proper states.
5. Loading, empty and error states are handled.
6. Spacing and alignment are consistent.
7. The component is reusable where appropriate.
8. No unnecessary visual effects are introduced.
9. Accessibility requirements are considered.
10. It integrates with the actual application functionality.

---

## 16. Instructions for Codex

Treat this document as the primary visual design specification for the entire application.

Before implementing any frontend page or component:

1. Read this DESIGN.md file.
2. Follow its colour, typography and spacing systems.
3. Reuse existing components and CSS variables.
4. Maintain visual consistency with existing pages.
5. Follow the responsive design requirements.
6. Implement the actual interaction states.
7. Avoid introducing a different design language without a clear requirement.

When implementing a new feature, do not redesign unrelated pages.

When modifying an existing component, preserve its established visual style unless the requested change requires otherwise.

If a design requirement is unclear, inspect the existing application before introducing a new pattern.

The final application must look and behave like one cohesive, professionally designed product.
