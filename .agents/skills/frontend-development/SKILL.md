---
name: frontend-development
description: Build or modify Knowledge Assistant's HTML, CSS, and JavaScript frontend, including workspace pages, reusable UI components, responsive layouts, chat interactions, document management, and API integration. Use whenever frontend code or visual behaviour is being changed.
---

# Frontend Development Skill

## Project context

This frontend belongs to Knowledge Assistant, a multi-user, multi-purpose workspace-based knowledge assistant. It communicates only with the FastAPI backend. It must never connect directly to MySQL, ChromaDB, or Gemini.

## Required references

- Read the repository-root `DESIGN.md` before creating or changing visual UI.
- Read the root `AGENTS.md` for project-wide architecture and workflow rules.
- Inspect existing frontend files and reuse the established structure before adding new files or dependencies.

## Implementation rules

1. Use the project's selected stack: HTML, CSS, and JavaScript. Do not introduce React, Vue, TypeScript, a bundler, or another framework unless the user explicitly approves the change.
2. Keep markup, styles, and JavaScript responsibilities separated and organise files consistently with the existing project.
3. Build reusable components and shared styles for navigation, buttons, forms, cards, badges, dialogs, notifications, chat messages, source references, and document rows where appropriate.
4. Use CSS custom properties for design tokens. Follow `DESIGN.md` for colours, typography, spacing, radii, layout, responsive behaviour, and accessibility.
5. Do not copy Claude or Anthropic logos, names, proprietary assets, or exact page layouts. Use the design reference only for the documented warm editorial visual direction.
6. Implement real interactions, not decorative controls. Buttons, menus, upload controls, filters, pagination, and message actions must work or be clearly marked as not yet implemented.
7. Use the backend API for application data. Keep the API base URL configurable; do not hardcode production URLs or secrets.
8. Handle loading, empty, success, validation, authentication, network, and server-error states. Show user-friendly messages and do not expose raw stack traces.
9. Never hardcode fake users, documents, conversations, citations, or dashboard statistics as production data. Mock data may be used temporarily during isolated UI work and must be clearly separated from production API logic.
10. Render assistant Markdown safely. Do not inject untrusted HTML with `innerHTML` unless it is passed through a suitable sanitiser. Treat document content and model output as untrusted input.
11. Preserve keyboard accessibility, visible focus, semantic HTML, associated form labels, accessible names for icon-only buttons, and reduced-motion preferences.
12. Make layouts usable on mobile. Do not merely shrink desktop layouts; adapt the sidebar, source panel, tables, and composer to small screens.
13. Avoid unnecessary animations, gradients, particle effects, 3D effects, excessive shadows, emoji icons, and unrelated visual redesigns.

14. Support general-purpose dashboards, workspace lists/detail views, workspace-scoped documents and conversations without assuming an employee or company.
15. Make the active workspace clear and render owner/editor/viewer capabilities from backend responses; hiding a control is not authorization.

## Chat-specific requirements

- Keep user and assistant messages visually distinct and readable.
- Support multiline composition; Enter sends and Shift+Enter inserts a newline unless the established product behaviour says otherwise.
- Prevent duplicate submissions while a request is in progress.
- Display loading state while the assistant is responding.
- Provide message actions only when supported by the backend.
- Display citations only from source metadata returned by the backend. Never fabricate filenames, page numbers, excerpts, or references.
- Keep source references visually distinguishable from generated answer text.

## Document UI requirements

- Support the UI for PDF, DOCX, and TXT uploads, matching backend validation.
- Display upload progress and document processing status from actual API responses.
- Validate file size and extension for user feedback, but treat backend validation as authoritative.
- Confirm destructive actions such as document deletion.

## Before finishing

- Test affected pages at mobile, tablet, and desktop widths.
- Check browser console and network errors where possible.
- Verify every changed interactive control.
- Summarise files changed, API assumptions, tests performed, and any unfinished behaviour.
