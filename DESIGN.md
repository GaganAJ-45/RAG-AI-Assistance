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

### Design Inspiration

Use the uploaded Claude design reference as inspiration for:

- Warm colour combinations.
- Typography hierarchy.
- Generous spacing.
- Card design.
- Subtle visual contrast.
- Clean interface composition.

Do not copy the Claude logo, Anthropic branding, proprietary marks or website layouts.

Create an independent visual identity for Knowledge Assistant.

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

### Semantic Colours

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

    --color-success: #5DB872;
    --color-warning: #D4A017;
    --color-error: #C64545;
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

### Typography Hierarchy

| Element | Size | Weight |
|---|---:|---:|
| Main Page Heading | 36px | 500 |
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

## 6. Application Navigation

### Sidebar Structure

The sidebar should contain the following sections.

**Brand Area**
- Application logo or simple custom icon.
- Application name: Knowledge Assistant.

**Main Navigation**

1. Dashboard
2. Workspaces
3. New Chat
4. Chat History
5. Documents
6. Search

**Administration**

1. User Management
2. System Overview
3. Activity Monitoring

**Bottom Section**

1. Settings
2. Help
3. User Profile
4. Logout

Display administrative navigation only to users with appropriate permissions.

### Navigation Behaviour

- Highlight the currently active page.
- Use consistent icons.
- Show tooltips when the sidebar is collapsed.
- Support mobile navigation through a drawer.
- Keep logout accessible from the profile menu.

Use a consistent outline icon library such as Lucide Icons.

Do not use emojis as substitutes for application icons.

---

## 7. Page Designs

### 7.0 Workspace Management

Workspaces are user-created knowledge bases and the primary navigation context. The page should provide:

- Workspace cards or a list showing name, description, document count and recent activity.
- Create, rename, view details and delete actions, with confirmation before deletion.
- A workspace detail view containing documents, conversations, search and access management.
- Clear owner/editor/viewer membership indicators and an invitation or access-control entry point when implemented.
- Empty and loading states that explain how to create a first workspace.

Never imply that a workspace is tied to a profession, company or fixed category. Keep workspace identifiers visible in relevant document, search and conversation contexts.

### 7.1 Login Page

Create a clean and professional login page.

**Layout:**

- Centred login card.
- Application logo and name.
- Welcome heading.
- Email input.
- Password input.
- Show/hide password control.
- Remember me option.
- Login button.
- Registration link, where registration is enabled.

**Visual Style:**

- Warm cream background.
- White or light cream card.
- Subtle border.
- Coral primary button.
- Clear validation messages.

### 7.2 Registration Page

Include:

- Full name.
- Email address.
- Password.
- Confirm password.
- Registration button.
- Link to login.

Display clear validation messages for invalid input.

### 7.3 Main Chat Interface

This is the most important page of the application.

**Layout:**

The page should have three possible areas:

1. Left sidebar – Navigation and conversations.
2. Centre – Chat workspace.
3. Right contextual panel – Sources and document references, when needed.

The right panel should be optional and must not make the chat workspace unnecessarily narrow.

**Empty Chat State:**

When a new conversation starts:

- Show a welcome heading.
- Display a brief description of the assistant.
- Show suggested question cards.
- Place the message composer near the bottom.
- Keep the interface clean and uncluttered.

Example welcome text:

"How can I help you today?"

"Ask questions about the information in your selected workspace."

Suggested questions:

- Explain the key ideas in this workspace.
- Compare the information in these documents.
- Summarise the latest uploaded material.
- What does the selected source say about this topic?

**Chat Composer:**

Include:

- Multiline message input.
- Send button.
- Enter to send.
- Shift + Enter for a new line.
- Optional document selector.
- Attachment or document-selection control, if supported by the implemented workflow.

The send button should be disabled when the input is empty or a request is being submitted.

**Message Display:**

User messages:
- Right-aligned or visually separated from assistant responses.
- Clear message background.
- Rounded corners.

Assistant messages:
- Left-aligned.
- Clear, readable response typography.
- Support Markdown.
- Support headings, lists, tables and code blocks.
- Display source references.
- Provide message actions.

**Assistant Message Actions:**

- Copy response.
- Regenerate response.
- Helpful feedback.
- Not helpful feedback.

Do not display irrelevant controls on every small content element.

### 7.4 Source References

Source citations are an important feature of this RAG application.

Display sources below the assistant's response.

Each source item should show:

- Document name.
- Page number, when available.
- Relevant source excerpt, when available.
- A way to inspect the reference.

Example:

Sources

- Research_Notes.pdf — Page 12
- Project_Requirements.docx — Section: Scope

Use a subtle card or expandable reference panel.

Source references must be visually distinct from the generated answer.

Do not display fabricated citations. Only show references returned by the backend.

### 7.5 Chat History

Display previous conversations in the sidebar or a dedicated history page.

Features:

- Conversation title.
- Last updated time.
- Search conversations.
- Rename conversation.
- Delete conversation.
- Start a new conversation.

Use a compact, readable list layout.

### 7.6 Document Management Page

Create a dedicated page to manage documents in the currently selected workspace.

**Page Header:**
- Heading: Documents.
- Short description.
- Upload Documents button.

**Upload Area:**

Provide a drag-and-drop area.

Supported file formats:

- PDF
- DOCX
- TXT

Display:
- Supported formats.
- Maximum upload size configured by the backend.
- Upload progress.
- Validation errors.

**Document List:**

Show the following information:

| Column | Description |
|---|---|
| Document | File name and icon |
| Type | PDF, DOCX or TXT |
| Workspace | Workspace name |
| Uploaded By | User name |
| Upload Date | Date and time |
| Processing Status | Current status |
| Actions | View, reprocess or delete |

**Processing Status:**

Use badges for:

- Uploaded
- Processing
- Completed
- Failed

Use consistent semantic colours.

**Document Actions:**

- View details.
- Reprocess document.
- Delete document.
- Search documents.
- Filter by type and status.
- Keep all document actions scoped to a workspace the current user is authorized to access.

Display a confirmation dialog before destructive actions.

### 7.7 General Dashboard

Create a general-purpose dashboard for every authenticated user. Show workspace count, document count, recent conversations, recent uploads, processing status and recent activity. Do not assume the user is an employee or display company-only statistics.

### 7.8 Admin Dashboard

The admin dashboard should provide a quick overview of application activity.

**Statistics Cards:**

- Total Users.
- Total Documents.
- Total Conversations.
- Successfully Processed Documents.
- Failed Document Processing Jobs.

**Additional Sections:**

- Recent uploads.
- Recently registered users.
- Recent system activity.
- Document processing statistics.

Use simple charts and tables only where they improve understanding.

Avoid unnecessary decorative dashboards.

### 7.9 User Management

Admin-only page.

Display:

- User name.
- Email.
- Role.
- Account status.
- Registration date.
- Available actions.

Actions:

- View user details.
- Change role.
- Activate or deactivate an account.
- Delete user, subject to application rules.

Use confirmation dialogs for destructive actions.

### 7.10 Settings Page

Organise settings into clear sections.

Possible sections:

- User profile.
- Account settings.
- Password change.
- Appearance.
- Chat preferences.

Only show settings that the application actually implements.

---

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
- No admin activity.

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

| Device | Width |
|---|---|
| Mobile | Below 768px |
| Tablet | 768px–1024px |
| Desktop | Above 1024px |

### Desktop

- Full sidebar.
- Main chat workspace.
- Optional right-side source panel.
- Multi-column dashboard cards.
- Full document table.

### Tablet

- Collapsible sidebar.
- Reduced spacing.
- Two-column dashboard cards.
- Adapted document table.

### Mobile

- Sidebar becomes a slide-out navigation drawer.
- Main chat occupies the available screen.
- Message composer remains easily accessible.
- Document tables become stacked cards or horizontally scrollable containers.
- Dashboard statistics become a single-column layout.
- Source panel becomes an expandable section or drawer.
- Buttons and input controls must remain touch-friendly.

Do not simply shrink the desktop interface. Rearrange components appropriately for mobile.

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

The frontend must use real backend responses once the API is integrated.

During initial UI development, temporary mock data may be used, but it must be clearly separated from production API integration.

Do not permanently hardcode sample users, conversations, documents or dashboard statistics.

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
