"use strict";

const AUTH_API = "/api/v1/auth";

const apiRequest = async (path, options = {}) => {
    const response = await fetch(path, {
        credentials: "same-origin",
        ...options,
        headers: {
            ...(options.headers || {}),
            "Content-Type": "application/json",
        },
    });
    let payload = null;
    try {
        payload = await response.json();
    } catch {
        payload = null;
    }
    if (!response.ok) {
        const error = new Error(payload?.detail || "Something went wrong. Please try again.");
        error.status = response.status;
        throw error;
    }
    return payload;
};

const csrfToken = () => {
    const token = document.cookie.split("; ").find((value) => value.startsWith("knowledge_assistant_csrf="));
    return token ? decodeURIComponent(token.split("=").slice(1).join("=")) : "";
};

const initializeIcons = () => {
    if (window.lucide) window.lucide.createIcons();
};

document.addEventListener("DOMContentLoaded", () => {
    const authShell = document.querySelector("#auth-shell");
    const appShell = document.querySelector("#app-shell");
    const dashboardView = document.querySelector("#dashboard");
    const workspaceDetailsView = document.querySelector("#workspace-details-view");
    const loginForm = document.querySelector("[data-login-form]");
    const registerForm = document.querySelector("[data-register-form]");
    const authTitle = document.querySelector("[data-auth-title]");
    const authSubtitle = document.querySelector("[data-auth-subtitle]");
    let activeWorkspaceId = null;
    let activeConversationId = null;
    let workspaceEditingId = null;
    let currentUser = null;
    let accessibleWorkspaces = [];
    let chatHasIndexedDocuments = false;
    const processingPollers = new Map();
    const indexingPollers = new Map();
    const chatSessions = new Map();

    const showAuth = (view = "login", message = "") => {
        authShell.hidden = false;
        appShell.hidden = true;
        if (currentUser) {
            // Drop the previous account's DOM, drafts, pollers and cached sessions.
            window.history.replaceState(null, "", window.location.pathname);
            window.location.reload();
            return;
        }
        const isRegister = view === "register";
        loginForm.hidden = isRegister;
        registerForm.hidden = !isRegister;
        authTitle.textContent = isRegister ? "Create your account" : "Welcome back";
        authSubtitle.textContent = isRegister
            ? "Start building your personal knowledge space."
            : "Sign in to continue exploring your knowledge.";
        const messageElement = document.querySelector(isRegister ? "[data-register-message]" : "[data-login-message]");
        if (messageElement) {
            messageElement.textContent = message;
            messageElement.classList.toggle("is-error", Boolean(message));
        }
        initializeIcons();
    };

    const showDashboard = (user) => {
        currentUser = user;
        authShell.hidden = true;
        appShell.hidden = false;
        document.querySelector("[data-sidebar-history]").hidden = true;
        document.querySelector("[data-user-name]").textContent = user.full_name;
        document.querySelector("[data-user-email]").textContent = `${user.email} · ${user.role}`;
        document.querySelector("[data-profile-avatar]").textContent = initials(user.full_name);
        initializeIcons();
        loadWorkspaces().then(routeFromHash);
    };

    const setFormBusy = (form, busy, label) => {
        const submit = form.querySelector("button[type='submit']");
        submit.disabled = busy;
        submit.querySelector("span").textContent = busy ? "Please wait..." : label;
    };

    const clearErrors = (form) => {
        form.querySelectorAll(".field-error").forEach((element) => {
            element.textContent = "";
        });
    };

    const setMessage = (form, message, isError = true) => {
        const element = form.querySelector(".auth-message");
        element.textContent = message;
        element.classList.toggle("is-error", isError);
    };

    const setFieldError = (form, fieldId, message) => {
        const error = form.querySelector(`[data-error-for='${fieldId}']`);
        if (error) error.textContent = message;
    };

    const validateRegistration = (form) => {
        const data = new FormData(form);
        const fullName = String(data.get("full_name") || "").trim();
        const email = String(data.get("email") || "").trim();
        const password = String(data.get("password") || "");
        const confirmation = String(data.get("confirm_password") || "");
        let valid = true;
        if (!fullName) { setFieldError(form, "register-name", "Full name is required."); valid = false; }
        if (!email || !email.includes("@")) { setFieldError(form, "register-email", "Enter a valid email address."); valid = false; }
        if (password.length < 8 || !/[a-z]/.test(password) || !/[A-Z]/.test(password) || !/\d/.test(password)) {
            setFieldError(form, "register-password", "Use 8+ characters with upper/lowercase letters and a number.");
            valid = false;
        }
        if (password !== confirmation) { setFieldError(form, "register-confirm-password", "Passwords do not match."); valid = false; }
        return { valid, fullName, email, password };
    };

    loginForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearErrors(loginForm);
        setMessage(loginForm, "", false);
        const data = new FormData(loginForm);
        const email = String(data.get("email") || "").trim();
        const password = String(data.get("password") || "");
        if (!email || !email.includes("@")) { setFieldError(loginForm, "login-email", "Enter a valid email address."); return; }
        if (!password) { setFieldError(loginForm, "login-password", "Password is required."); return; }
        setFormBusy(loginForm, true, "Sign in");
        try {
            const result = await apiRequest(`${AUTH_API}/login`, { method: "POST", body: JSON.stringify({ email, password }) });
            loginForm.reset();
            showDashboard(result.user);
        } catch (error) {
            setMessage(loginForm, error.status === 503 ? "Authentication is temporarily unavailable." : error.message);
        } finally {
            setFormBusy(loginForm, false, "Sign in");
        }
    });

    registerForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearErrors(registerForm);
        setMessage(registerForm, "", false);
        const registration = validateRegistration(registerForm);
        if (!registration.valid) return;
        setFormBusy(registerForm, true, "Create account");
        try {
            await apiRequest(`${AUTH_API}/register`, {
                method: "POST",
                body: JSON.stringify({ full_name: registration.fullName, email: registration.email, password: registration.password }),
            });
            registerForm.reset();
            loginForm.querySelector("[name='email']").value = registration.email;
            showAuth("login", "Account created. Sign in to continue.");
        } catch (error) {
            setMessage(registerForm, error.status === 409 ? "An account with that email already exists." : error.message);
        } finally {
            setFormBusy(registerForm, false, "Create account");
        }
    });

    document.querySelector("[data-show-register]")?.addEventListener("click", () => showAuth("register"));
    document.querySelector("[data-show-login]")?.addEventListener("click", () => showAuth("login"));

    document.querySelectorAll("[data-password-toggle]").forEach((toggle) => {
        toggle.addEventListener("click", () => {
            const input = document.querySelector(`#${toggle.dataset.passwordToggle}`);
            const showing = input.type === "text";
            input.type = showing ? "password" : "text";
            toggle.setAttribute("aria-label", showing ? "Show password" : "Hide password");
            toggle.innerHTML = `<i data-lucide="${showing ? "eye" : "eye-off"}" aria-hidden="true"></i>`;
            initializeIcons();
        });
    });

    const sidebar = document.querySelector("#sidebar");
    const sidebarToggle = document.querySelector("[data-sidebar-toggle]");
    const mobileMenu = document.querySelector("[data-mobile-menu]");
    const sidebarClose = document.querySelector("[data-sidebar-close]");
    const navItems = document.querySelectorAll("[data-nav-item]");

    const setSidebarState = (isOpen) => {
        sidebar?.classList.toggle("is-open", isOpen);
        mobileMenu?.setAttribute("aria-expanded", String(isOpen));
    };

    sidebarToggle?.addEventListener("click", () => {
        const collapsed = document.body.classList.toggle("sidebar-collapsed");
        sidebarToggle.setAttribute("aria-expanded", String(!collapsed));
        sidebarToggle.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
        sidebarToggle.innerHTML = `<i data-lucide="${collapsed ? "panel-left-open" : "panel-left-close"}" aria-hidden="true"></i>`;
        initializeIcons();
    });
    mobileMenu?.addEventListener("click", () => setSidebarState(true));
    sidebarClose?.addEventListener("click", () => setSidebarState(false));
    const updateActiveNavigation = (name) => {
        navItems.forEach((navItem) => navItem.classList.toggle("is-active", navItem.dataset.navItem === name));
    };

    navItems.forEach((item) => item.addEventListener("click", (event) => {
        updateActiveNavigation(item.dataset.navItem);
        if (item.dataset.navItem === "chat") {
            event.preventDefault();
            startNewChat();
        }
        if (window.innerWidth <= 820) setSidebarState(false);
    }));

    const workspaceModalBackdrop = document.querySelector("[data-modal-backdrop]");
    const workspaceModal = document.querySelector("[data-workspace-modal]");
    const memberModal = document.querySelector("[data-member-modal]");
    const documentDetailModal = document.querySelector("[data-document-detail-modal]");
    const workspaceForm = document.querySelector("[data-workspace-form]");
    const memberForm = document.querySelector("[data-member-form]");

    const openModal = (modal) => {
        workspaceModalBackdrop.hidden = false;
        workspaceModal.hidden = modal !== workspaceModal;
        memberModal.hidden = modal !== memberModal;
        documentDetailModal.hidden = modal !== documentDetailModal;
        initializeIcons();
        modal.querySelector("input, textarea, select")?.focus();
    };

    const closeModal = () => {
        workspaceModalBackdrop.hidden = true;
        workspaceModal.hidden = true;
        memberModal.hidden = true;
        documentDetailModal.hidden = true;
        workspaceForm.reset();
        memberForm.reset();
        workspaceEditingId = null;
        document.querySelector("#workspace-modal-title").textContent = "Create a workspace";
        document.querySelector("[data-workspace-submit]").textContent = "Create workspace";
        document.querySelector("[data-workspace-message]").textContent = "";
        document.querySelector("[data-member-message]").textContent = "";
        clearErrors(workspaceForm);
        clearErrors(memberForm);
    };

    const dateLabel = (value) => {
        if (!value) return "—";
        return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(value));
    };

    const dateTimeLabel = (value) => {
        if (!value) return "—";
        return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
    };

    const initials = (name) => name.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();

    const renderWorkspaceCard = (workspace) => {
        const card = document.createElement("button");
        card.type = "button";
        card.className = "workspace-card";
        card.dataset.workspaceId = workspace.id;
        const top = document.createElement("div");
        top.className = "workspace-card-top";
        const icon = document.createElement("span");
        icon.className = "workspace-card-icon";
        icon.innerHTML = '<i data-lucide="folder" aria-hidden="true"></i>';
        const role = document.createElement("span");
        role.className = "role-pill";
        role.textContent = workspace.current_user_role;
        top.append(icon, role);
        const name = document.createElement("h3");
        name.textContent = workspace.name;
        const description = document.createElement("p");
        description.textContent = workspace.description || "No description yet.";
        const meta = document.createElement("div");
        meta.className = "workspace-card-meta";
        const members = document.createElement("span");
        members.textContent = `${workspace.member_count} ${workspace.member_count === 1 ? "member" : "members"}`;
        const updated = document.createElement("span");
        updated.textContent = `Updated ${dateLabel(workspace.updated_at)}`;
        meta.append(members, updated);
        card.append(top, name, description, meta);
        card.addEventListener("click", () => loadWorkspaceDetails(workspace.id));
        return card;
    };

    const renderWorkspaces = (payload) => {
        accessibleWorkspaces = payload.items || [];
        const list = document.querySelector("[data-workspace-list]");
        const empty = document.querySelector("[data-workspace-empty]");
        const count = document.querySelector("[data-workspace-count]");
        list.replaceChildren();
        count.textContent = `${payload.total} ${payload.total === 1 ? "workspace" : "workspaces"}`;
        empty.hidden = payload.items.length > 0;
        payload.items.forEach((workspace) => list.appendChild(renderWorkspaceCard(workspace)));
        initializeIcons();
    };

    const loadWorkspaces = async () => {
        try {
            const payload = await apiRequest("/api/v1/workspaces?limit=50&offset=0");
            renderWorkspaces(payload);
            await loadDashboardStats();
            await loadDashboardActivity();
        } catch (error) {
            if (error.status === 401) showAuth("login", "Your session has expired. Please sign in again.");
        }
    };

    const loadDashboardStats = async () => {
        const totals = { documents: 0, conversations: 0, pending: 0 };
        const results = await Promise.all(accessibleWorkspaces.map(async (workspace) => {
            const [documents, conversations] = await Promise.all([
                apiRequest(`/api/v1/workspaces/${workspace.id}/documents?limit=100&offset=0&sort_order=desc`),
                apiRequest(`/api/v1/workspaces/${workspace.id}/conversations?limit=1&offset=0`),
            ]);
            return { documents: documents.items || [], conversations: conversations.total || 0 };
        }));
        results.forEach((result) => {
            totals.documents += result.documents.length;
            totals.conversations += result.conversations;
            totals.pending += result.documents.filter((item) => ["uploaded", "processing"].includes(item.status)).length;
        });
        document.querySelector("[data-stat-workspaces]").textContent = accessibleWorkspaces.length;
        document.querySelector("[data-stat-documents]").textContent = totals.documents;
        document.querySelector("[data-stat-conversations]").textContent = totals.conversations;
        document.querySelector("[data-stat-pending]").textContent = totals.pending;
    };

    const activityIcon = (eventType) => ({
        workspace_created: "folder-plus",
        workspace_updated: "pencil",
        workspace_deleted: "trash-2",
        member_added: "user-plus",
        member_removed: "user-minus",
        member_role_changed: "user-cog",
        document_uploaded: "file-up",
        document_processed: "file-check-2",
        document_processing_failed: "file-warning",
        document_indexed: "database-zap",
        document_indexing_failed: "database-zap",
        document_deleted: "file-x-2",
        conversation_created: "message-square-plus",
        conversation_updated: "message-circle",
        conversation_deleted: "message-square-x",
    }[eventType] || "activity");

    const loadDashboardActivity = async () => {
        const list = document.querySelector("[data-activity-list]");
        const empty = document.querySelector("[data-activity-empty]");
        const message = document.querySelector("[data-activity-message]");
        if (!list || !empty) return;
        try {
            const payload = await apiRequest("/api/v1/activity?limit=4&offset=0");
            list.replaceChildren();
            empty.hidden = payload.items.length > 0;
            const names = new Map(accessibleWorkspaces.map((workspace) => [workspace.id, workspace.name]));
            payload.items.forEach((item) => {
                const row = document.createElement("div");
                row.className = "activity-row";
                const icon = document.createElement("span");
                icon.className = "activity-icon";
                icon.innerHTML = `<i data-lucide="${activityIcon(item.event_type)}" aria-hidden="true"></i>`;
                const copy = document.createElement("div");
                copy.className = "activity-copy";
                const description = document.createElement("strong");
                description.textContent = item.description;
                const workspace = document.createElement("span");
                workspace.textContent = `${item.workspace_id ? (names.get(item.workspace_id) || "Workspace") : "Account"} · ${dateTimeLabel(item.created_at)}`;
                copy.append(description, workspace);
                row.append(icon, copy);
                list.appendChild(row);
            });
            message.textContent = "";
            initializeIcons();
        } catch (error) {
            list.replaceChildren();
            empty.hidden = false;
            message.textContent = error.status === 401 ? "Your session has expired." : "Activity is temporarily unavailable.";
        }
    };

    const setDetailsView = (visible) => {
        dashboardView.hidden = visible;
        workspaceDetailsView.hidden = !visible;
        document.querySelector("[data-sidebar-history]").hidden = !visible || !activeWorkspaceId;
        if (!visible) {
            processingPollers.forEach((timer) => { if (timer) clearTimeout(timer); });
            processingPollers.clear();
            indexingPollers.forEach((timer) => { if (timer) clearTimeout(timer); });
            indexingPollers.clear();
        }
        if (!visible) window.location.hash = "workspaces";
    };

    const renderMembers = (members, isOwner) => {
        const list = document.querySelector("[data-member-list]");
        list.replaceChildren();
        members.forEach((member) => {
            const row = document.createElement("div");
            row.className = "member-row";
            const avatar = document.createElement("span");
            avatar.className = "member-avatar";
            avatar.textContent = initials(member.full_name);
            const info = document.createElement("div");
            info.className = "member-info";
            const name = document.createElement("strong");
            name.textContent = member.full_name;
            const email = document.createElement("span");
            email.textContent = member.email;
            info.append(name, email);
            const role = document.createElement("div");
            role.className = "member-role";
            if (member.role === "owner" || !isOwner) {
                const pill = document.createElement("span");
                pill.className = "role-pill";
                pill.textContent = member.role;
                role.appendChild(pill);
            } else {
                const select = document.createElement("select");
                select.setAttribute("aria-label", `Role for ${member.full_name}`);
                ["editor", "viewer"].forEach((value) => {
                    const option = document.createElement("option");
                    option.value = value;
                    option.textContent = value[0].toUpperCase() + value.slice(1);
                    option.selected = value === member.role;
                    select.appendChild(option);
                });
                select.addEventListener("change", async () => {
                    try {
                        await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/members/${member.user_id}`, {
                            method: "PATCH",
                            headers: { "X-CSRF-Token": csrfToken() },
                            body: JSON.stringify({ role: select.value }),
                        });
                    } catch (error) {
                        select.value = member.role;
                        window.alert(error.message);
                    }
                });
                const remove = document.createElement("button");
                remove.type = "button";
                remove.className = "icon-button member-remove";
                remove.setAttribute("aria-label", `Remove ${member.full_name}`);
                remove.innerHTML = '<i data-lucide="user-minus" aria-hidden="true"></i>';
                remove.addEventListener("click", async () => {
                    if (!window.confirm(`Remove ${member.full_name} from this workspace?`)) return;
                    try {
                        await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/members/${member.user_id}`, {
                            method: "DELETE",
                            headers: { "X-CSRF-Token": csrfToken() },
                        });
                        await loadWorkspaceDetails(activeWorkspaceId);
                    } catch (error) {
                        window.alert(error.message);
                    }
                });
                role.append(select, remove);
            }
            row.append(avatar, info, role);
            list.appendChild(row);
        });
        initializeIcons();
    };

    const renderWorkspaceDetails = (workspace) => {
        document.querySelector("[data-details-name]").textContent = workspace.name;
        document.querySelector("[data-details-description]").textContent = workspace.description || "No description yet.";
        document.querySelector("[data-details-owner]").textContent = workspace.owner.full_name;
        document.querySelector("[data-details-role]").textContent = workspace.current_user_role;
        document.querySelector("[data-details-member-count]").textContent = workspace.member_count;
        document.querySelector("[data-details-created]").textContent = dateLabel(workspace.created_at);
        const ownerActions = document.querySelector("[data-owner-actions]");
        const addMemberButton = document.querySelector("[data-open-member-modal]");
        const uploadButtons = document.querySelectorAll("[data-upload-documents]");
        const uploadDropzone = document.querySelector("[data-upload-dropzone]");
        const isOwner = workspace.current_user_role === "owner";
        ownerActions.hidden = !isOwner;
        addMemberButton.hidden = !isOwner;
        uploadButtons.forEach((button) => { button.hidden = !isOwner && workspace.current_user_role !== "editor"; });
        uploadDropzone.hidden = !isOwner && workspace.current_user_role !== "editor";
        activeConversationId = null;
        chatSessions.set(workspace.id, { messages: [] });
        renderMembers(workspace.members, isOwner);
        setDetailsView(true);
        showWorkspaceTab("overview");
        loadConversationHistory();
        initializeIcons();
    };

    const loadWorkspaceDetails = async (workspaceId) => {
        try {
            const workspace = await apiRequest(`/api/v1/workspaces/${workspaceId}`);
            activeWorkspaceId = workspaceId;
            renderWorkspaceDetails(workspace);
        } catch (error) {
            if (error.status === 401) showAuth("login", "Your session has expired. Please sign in again.");
            else window.alert(error.message);
        }
    };

    const formatBytes = (bytes) => {
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    };

    const showWorkspaceTab = async (tab) => {
        const overview = document.querySelector("[data-workspace-overview]");
        const documents = document.querySelector("[data-workspace-documents]");
        const search = document.querySelector("[data-workspace-search]");
        const history = document.querySelector("[data-workspace-history]");
        document.querySelectorAll("[data-workspace-tab]").forEach((button) => {
            const active = button.dataset.workspaceTab === tab;
            button.classList.toggle("is-active", active);
            button.setAttribute("aria-selected", String(active));
        });
        overview.hidden = tab !== "overview" && tab !== "members";
        documents.hidden = tab !== "documents";
        search.hidden = tab !== "search";
        history.hidden = tab !== "history";
        if (tab !== "documents") {
            processingPollers.forEach((timer) => { if (timer) clearTimeout(timer); });
            processingPollers.clear();
            indexingPollers.forEach((timer) => { if (timer) clearTimeout(timer); });
            indexingPollers.clear();
        }
        if (tab === "documents") await loadDocuments();
        if (tab === "search") await loadSearchDocuments();
        if (tab === "history") await loadConversationHistory();
        if (tab === "members") document.querySelector("[data-member-list]")?.scrollIntoView({ behavior: "smooth", block: "center" });
    };

    const processingLabel = (value) => ({
        uploaded: "Uploaded — awaiting processing",
        processing: "Processing",
        chunked: "Chunked — ready for embeddings",
        failed: "Processing failed",
    }[value] || value);

    const indexingLabel = (value) => ({
        pending: "Pending",
        indexing: "Indexing",
        indexed: "Indexed",
        failed: "Indexing failed",
    }[value] || value);

    const fillDocumentDetails = (documentItem, processing = null, indexing = null) => {
        document.querySelector("[data-document-detail-name]").textContent = documentItem.original_filename;
        document.querySelector("[data-document-detail-type]").textContent = documentItem.file_type;
        document.querySelector("[data-document-detail-size]").textContent = formatBytes(documentItem.file_size);
        document.querySelector("[data-document-detail-uploader]").textContent = documentItem.uploader.full_name;
        document.querySelector("[data-document-detail-date]").textContent = dateLabel(documentItem.created_at);
        document.querySelector("[data-document-detail-status]").textContent = processingLabel(processing?.document_status || documentItem.status);
        document.querySelector("[data-document-detail-stage]").textContent = processing?.current_stage || "—";
        document.querySelector("[data-document-detail-chunks]").textContent = processing?.total_chunks ?? "—";
        document.querySelector("[data-document-detail-characters]").textContent = processing?.extracted_character_count ?? "—";
        document.querySelector("[data-document-detail-indexing-status]").textContent = indexingLabel(indexing?.indexing_status || documentItem.indexing_status);
        document.querySelector("[data-document-detail-indexing-stage]").textContent = indexing?.current_stage || "—";
        document.querySelector("[data-document-detail-indexed-chunks]").textContent = indexing?.indexed_chunks ?? documentItem.indexed_chunk_count ?? "—";
        document.querySelector("[data-document-detail-embedding-model]").textContent = indexing?.embedding_model_name || documentItem.embedding_model_name || "—";
        document.querySelector("[data-document-detail-embedding-dimensions]").textContent = indexing?.embedding_dimensions ?? documentItem.embedding_dimensions ?? "—";
        const note = document.querySelector("[data-document-detail-note]");
        note.textContent = processing?.processing_error
            ? `Processing failed: ${processing.processing_error}`
            : indexing?.indexing_error
                ? `Indexing failed: ${indexing.indexing_error}`
                : "Documents are extracted, embedded and available for workspace-scoped search and grounded chat.";
    };

    const openDocumentDetails = async (documentItem) => {
        fillDocumentDetails(documentItem);
        openModal(documentDetailModal);
        try {
            const [processing, indexing] = await Promise.all([
                apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents/${documentItem.id}/processing`),
                apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents/${documentItem.id}/indexing`),
            ]);
            fillDocumentDetails(documentItem, processing, indexing);
        } catch (error) {
            if (error.status !== 404) window.alert(error.message);
        }
    };

    const pollProcessing = (documentId) => {
        if (processingPollers.has(documentId)) return;
        const check = async () => {
            if (!activeWorkspaceId) return;
            try {
                const processing = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents/${documentId}/processing`);
                await loadDocuments();
                if (processing.document_status === "processing") {
                    processingPollers.set(documentId, setTimeout(check, 2500));
                } else {
                    processingPollers.delete(documentId);
                    await loadDashboardActivity();
                }
            } catch (error) {
                processingPollers.delete(documentId);
                if (error.status === 401) showAuth("login", "Your session has expired. Please sign in again.");
            }
        };
        processingPollers.set(documentId, null);
        check();
    };

    const startProcessing = async (documentItem) => {
        try {
            await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents/${documentItem.id}/process`, {
                method: "POST",
                headers: { "X-CSRF-Token": csrfToken() },
            });
            await loadDocuments();
            pollProcessing(documentItem.id);
        } catch (error) {
            window.alert(error.message);
        }
    };

    const pollIndexing = (documentId) => {
        if (indexingPollers.has(documentId)) return;
        const check = async () => {
            if (!activeWorkspaceId) return;
            try {
                const indexing = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents/${documentId}/indexing`);
                await loadDocuments();
                if (indexing.indexing_status === "indexing") {
                    indexingPollers.set(documentId, setTimeout(check, 2500));
                } else {
                    indexingPollers.delete(documentId);
                    await loadDashboardActivity();
                }
            } catch (error) {
                indexingPollers.delete(documentId);
                if (error.status === 401) showAuth("login", "Your session has expired. Please sign in again.");
            }
        };
        indexingPollers.set(documentId, null);
        check();
    };

    const startIndexing = async (documentItem) => {
        try {
            await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents/${documentItem.id}/index`, {
                method: "POST",
                headers: { "X-CSRF-Token": csrfToken() },
            });
            await loadDocuments();
            pollIndexing(documentItem.id);
        } catch (error) {
            window.alert(error.message);
        }
    };

    const renderDocumentRow = (documentItem, canDelete) => {
        const row = document.createElement("div");
        row.className = "document-row";
        const main = document.createElement("div");
        main.className = "document-main";
        const name = document.createElement("strong");
        name.textContent = documentItem.original_filename;
        const note = document.createElement("span");
        note.textContent = processingLabel(documentItem.status);
        main.append(name, note);
        const type = document.createElement("span");
        type.className = "document-type";
        type.textContent = documentItem.file_type;
        const size = document.createElement("span");
        size.className = "document-cell";
        size.textContent = formatBytes(documentItem.file_size);
        const uploader = document.createElement("div");
        uploader.className = "document-uploader";
        const uploaderName = document.createElement("span");
        uploaderName.textContent = documentItem.uploader.full_name;
        const uploaderEmail = document.createElement("span");
        uploaderEmail.textContent = documentItem.uploader.email;
        uploader.append(uploaderName, uploaderEmail);
        const date = document.createElement("span");
        date.className = "document-cell";
        date.textContent = dateLabel(documentItem.created_at);
        const status = document.createElement("span");
        status.className = "document-status";
        status.textContent = documentItem.status === "chunked" ? "Chunked" : documentItem.status[0].toUpperCase() + documentItem.status.slice(1);
        status.classList.toggle("is-processing", documentItem.status === "processing");
        status.classList.toggle("is-error", documentItem.status === "failed");
        const indexingStatus = document.createElement("span");
        indexingStatus.className = "document-status document-indexing-status";
        indexingStatus.textContent = indexingLabel(documentItem.indexing_status);
        indexingStatus.classList.toggle("is-processing", documentItem.indexing_status === "indexing");
        indexingStatus.classList.toggle("is-error", documentItem.indexing_status === "failed");
        const actions = document.createElement("div");
        actions.className = "document-actions";
        const details = document.createElement("button");
        details.type = "button";
        details.className = "icon-button";
        details.title = "View details";
        details.setAttribute("aria-label", `View details for ${documentItem.original_filename}`);
        details.innerHTML = '<i data-lucide="info" aria-hidden="true"></i>';
        details.addEventListener("click", () => openDocumentDetails(documentItem));
        const download = document.createElement("button");
        download.type = "button";
        download.className = "icon-button";
        download.title = "Download document";
        download.setAttribute("aria-label", `Download ${documentItem.original_filename}`);
        download.innerHTML = '<i data-lucide="download" aria-hidden="true"></i>';
        download.addEventListener("click", () => {
            window.location.href = `/api/v1/workspaces/${activeWorkspaceId}/documents/${documentItem.id}/download`;
        });
        actions.append(details, download);
        if (canDelete) {
            const processButton = document.createElement("button");
            processButton.type = "button";
            processButton.className = "icon-button";
            processButton.title = documentItem.status === "failed" ? "Retry processing" : "Process document";
            processButton.setAttribute("aria-label", `${processButton.title} ${documentItem.original_filename}`);
            processButton.innerHTML = `<i data-lucide="${documentItem.status === "failed" ? "rotate-ccw" : "play"}" aria-hidden="true"></i>`;
            processButton.disabled = documentItem.status === "processing";
            processButton.addEventListener("click", () => startProcessing(documentItem));
            actions.appendChild(processButton);
            const indexButton = document.createElement("button");
            indexButton.type = "button";
            indexButton.className = "icon-button";
            indexButton.title = documentItem.indexing_status === "failed" ? "Retry indexing" : "Generate embeddings";
            indexButton.setAttribute("aria-label", `${indexButton.title} ${documentItem.original_filename}`);
            indexButton.innerHTML = `<i data-lucide="${documentItem.indexing_status === "failed" ? "rotate-ccw" : "database-zap"}" aria-hidden="true"></i>`;
            indexButton.disabled = documentItem.status !== "chunked" || documentItem.indexing_status === "indexing";
            indexButton.addEventListener("click", () => startIndexing(documentItem));
            actions.appendChild(indexButton);
        }
        if (canDelete) {
            const remove = document.createElement("button");
            remove.type = "button";
            remove.className = "icon-button member-remove";
            remove.title = "Delete document";
            remove.setAttribute("aria-label", `Delete ${documentItem.original_filename}`);
            remove.innerHTML = '<i data-lucide="trash-2" aria-hidden="true"></i>';
            remove.addEventListener("click", async () => {
                if (!window.confirm(`Delete ${documentItem.original_filename}? This cannot be undone.`)) return;
                try {
                    await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents/${documentItem.id}`, { method: "DELETE", headers: { "X-CSRF-Token": csrfToken() } });
                    await loadDocuments();
                    await loadWorkspaces();
                } catch (error) { window.alert(error.message); }
            });
            actions.appendChild(remove);
        }
        row.append(main, type, size, uploader, date, status, indexingStatus, actions);
        return row;
    };

    const loadDocuments = async () => {
        if (!activeWorkspaceId) return;
        const params = new URLSearchParams({ limit: "100", offset: "0" });
        const search = document.querySelector("[data-document-search]").value.trim();
        const fileType = document.querySelector("[data-document-type-filter]").value;
        const status = document.querySelector("[data-document-status-filter]").value;
        const sort = document.querySelector("[data-document-sort]").value;
        if (search) params.set("search", search);
        if (fileType) params.set("file_type", fileType);
        if (status) params.set("status", status);
        params.set("sort_order", sort);
        try {
            const payload = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents?${params}`);
            const list = document.querySelector("[data-document-list]");
            const empty = document.querySelector("[data-document-empty]");
            list.replaceChildren();
            document.querySelector("[data-document-count]").textContent = `${payload.total} ${payload.total === 1 ? "document" : "documents"}`;
            const role = document.querySelector("[data-details-role]").textContent;
            const canDelete = role === "owner" || role === "editor";
            empty.hidden = payload.items.length > 0;
            payload.items.forEach((item) => list.appendChild(renderDocumentRow(item, canDelete)));
            initializeIcons();
        } catch (error) {
            if (error.status === 401) showAuth("login", "Your session has expired. Please sign in again.");
        }
    };

    const populateIndexedDocumentSelect = (select, items) => {
        if (!select) return;
        select.replaceChildren();
        items.filter((item) => item.indexing_status === "indexed").forEach((item) => {
            const option = document.createElement("option");
            option.value = String(item.id);
            option.textContent = `${item.original_filename} (${item.file_type})`;
            select.appendChild(option);
        });
        if (!select.options.length) {
            const option = document.createElement("option");
            option.textContent = "No indexed documents yet";
            option.disabled = true;
            select.appendChild(option);
        }
    };

    const fetchIndexedDocuments = async () => {
        const payload = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/documents?limit=100&offset=0&sort_order=desc`);
        return payload.items;
    };

    const loadSearchDocuments = async () => {
        if (!activeWorkspaceId) return;
        try {
            populateIndexedDocumentSelect(document.querySelector("[data-semantic-search-documents]"), await fetchIndexedDocuments());
        } catch (error) {
            document.querySelector("[data-semantic-search-message]").textContent = error.message;
        }
    };

    const loadChatDocuments = async () => {
        if (!activeWorkspaceId) return;
        try {
            const documents = await fetchIndexedDocuments();
            populateIndexedDocumentSelect(document.querySelector("[data-workspace-chat-documents]"), documents);
            chatHasIndexedDocuments = documents.some((item) => item.indexing_status === "indexed");
            const note = document.querySelector("[data-chat-message]");
            const link = document.querySelector("[data-chat-documents-link]");
            if (!chatHasIndexedDocuments) {
                note.textContent = "This workspace has no indexed documents yet. Upload and index a document before asking a grounded question.";
                link.hidden = false;
            } else {
                note.textContent = "";
                link.hidden = true;
            }
        } catch (error) {
            chatHasIndexedDocuments = false;
            document.querySelector("[data-chat-message]").textContent = error.message;
        }
    };

    const populateChatWorkspaceSelector = () => {
        const selector = document.querySelector("[data-chat-workspace-selector]");
        if (!selector) return;
        const previous = activeWorkspaceId ? String(activeWorkspaceId) : "";
        selector.replaceChildren();
        if (!accessibleWorkspaces.length) {
            const option = document.createElement("option");
            option.textContent = "Create or join a workspace first";
            option.disabled = true;
            selector.appendChild(option);
            selector.disabled = true;
            document.querySelector("[data-chat-workspace-help]").textContent = "Create or join a workspace before starting a chat.";
            document.querySelector("[data-chat-workspace-create]").hidden = false;
            return;
        }
        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = "Choose a workspace";
        placeholder.disabled = true;
        selector.appendChild(placeholder);
        accessibleWorkspaces.forEach((workspace) => {
            const option = document.createElement("option");
            option.value = String(workspace.id);
            option.textContent = workspace.name;
            selector.appendChild(option);
        });
        selector.disabled = false;
        selector.value = accessibleWorkspaces.some((workspace) => String(workspace.id) === previous) ? previous : "";
        document.querySelector("[data-chat-workspace-help]").textContent = selector.value
            ? "Questions are limited to this workspace's indexed documents."
            : "Choose a workspace before asking a question.";
        document.querySelector("[data-chat-workspace-create]").hidden = true;
    };

    const setChatWorkspace = async (workspaceId, reset = true) => {
        const workspace = accessibleWorkspaces.find((item) => item.id === Number(workspaceId));
        if (!workspace) return;
        activeWorkspaceId = workspace.id;
        chatHasIndexedDocuments = false;
        if (reset) activeConversationId = null;
        chatSessions.set(activeWorkspaceId, reset ? { messages: [] } : (chatSessions.get(activeWorkspaceId) || { messages: [] }));
        const query = document.querySelector("[data-workspace-chat-query]");
        const documents = document.querySelector("[data-workspace-chat-documents]");
        const submit = document.querySelector("[data-chat-submit]");
        const title = document.querySelector("[data-global-chat-title]");
        if (title) title.textContent = workspace.name;
        if (query) query.disabled = false;
        if (documents) documents.disabled = false;
        if (submit) submit.disabled = !query?.value.trim();
        await loadChatDocuments();
        renderChatSession(activeWorkspaceId);
        await loadConversationHistory();
    };

    const showTopView = (name) => {
        dashboardView.hidden = name !== "dashboard";
        workspaceDetailsView.hidden = true;
        document.querySelectorAll("[data-top-view]").forEach((view) => { view.hidden = view.dataset.topView !== name; });
        document.querySelector("[data-sidebar-history]").hidden = name !== "chat" || !activeWorkspaceId;
        updateActiveNavigation(name === "dashboard" ? "dashboard" : name);
        if (name === "chat") {
            populateChatWorkspaceSelector();
            if (activeWorkspaceId) setChatWorkspace(activeWorkspaceId, false);
        }
        if (name === "history") loadGlobalConversationHistory();
        if (name === "settings") loadSettings();
        initializeIcons();
    };

    const routeFromHash = async () => {
        if (authShell.hidden === false) return;
        const route = window.location.hash.slice(1) || "dashboard";
        const chatRoute = route.match(/^chat\/(\d+)\/(\d+)$/);
        if (chatRoute) {
            showTopView("chat");
            const workspaceId = Number(chatRoute[1]);
            const conversationId = Number(chatRoute[2]);
            if (activeWorkspaceId !== workspaceId || activeConversationId !== conversationId) {
                await openConversation(conversationId, workspaceId);
            }
            return;
        }
        if (route.startsWith("settings-")) {
            showTopView("settings");
            document.querySelector(`#${route}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
            return;
        }
        if (["chat", "history", "settings", "help"].includes(route)) {
            showTopView(route);
            return;
        }
        if (["documents", "search", "workspaces"].includes(route)) {
            showTopView("dashboard");
            await loadWorkspaces();
            if (route === "documents" || route === "search") {
                if (activeWorkspaceId) {
                    setDetailsView(true);
                    await showWorkspaceTab(route);
                } else document.querySelector("#workspaces")?.scrollIntoView({ behavior: "smooth", block: "start" });
            } else if (!workspaceDetailsView.hidden) setDetailsView(false);
            return;
        }
        showTopView("dashboard");
        await loadWorkspaces();
    };

    const conversationGroup = (value) => {
        const date = new Date(value);
        const today = new Date();
        const startToday = new Date(today.getFullYear(), today.getMonth(), today.getDate());
        const startDate = new Date(date.getFullYear(), date.getMonth(), date.getDate());
        const days = Math.floor((startToday - startDate) / 86400000);
        if (days === 0) return "Today";
        if (days === 1) return "Yesterday";
        if (days <= 7) return "Previous 7 Days";
        return "Older";
    };

    const renderConversationHistory = (payload) => {
        const list = document.querySelector("[data-conversation-history]");
        const empty = document.querySelector("[data-conversation-history-empty]");
        list.replaceChildren();
        empty.hidden = payload.items.length > 0;
        let currentGroup = "";
        payload.items.forEach((conversation) => {
            const group = conversationGroup(conversation.last_message_at);
            if (group !== currentGroup) {
                const heading = document.createElement("p");
                heading.className = "conversation-history-group";
                heading.textContent = group;
                list.appendChild(heading);
                currentGroup = group;
            }
            const item = document.createElement("div");
            item.className = "conversation-history-item";
            item.classList.toggle("is-active", conversation.id === activeConversationId);
            const open = document.createElement("button");
            open.type = "button";
            open.className = "conversation-history-open";
            open.textContent = conversation.title;
            open.title = conversation.title;
            open.addEventListener("click", () => openConversation(conversation.id));
            const actions = document.createElement("div");
            actions.className = "conversation-history-actions";
            const rename = document.createElement("button");
            rename.type = "button";
            rename.className = "conversation-history-action";
            rename.setAttribute("aria-label", `Rename ${conversation.title}`);
            rename.title = "Rename conversation";
            rename.innerHTML = '<i data-lucide="pencil" aria-hidden="true"></i>';
            rename.addEventListener("click", async () => {
                const title = window.prompt("Rename conversation", conversation.title);
                if (title === null) return;
                try {
                    await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/conversations/${conversation.id}`, {
                        method: "PATCH",
                        headers: { "X-CSRF-Token": csrfToken() },
                        body: JSON.stringify({ title }),
                    });
                    await loadConversationHistory();
                } catch (error) { window.alert(error.message); }
            });
            const remove = document.createElement("button");
            remove.type = "button";
            remove.className = "conversation-history-action";
            remove.setAttribute("aria-label", `Delete ${conversation.title}`);
            remove.title = "Delete conversation";
            remove.innerHTML = '<i data-lucide="trash-2" aria-hidden="true"></i>';
            remove.addEventListener("click", async () => {
                if (!window.confirm(`Delete ${conversation.title}? This cannot be undone.`)) return;
                try {
                    await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/conversations/${conversation.id}`, {
                        method: "DELETE",
                        headers: { "X-CSRF-Token": csrfToken() },
                    });
                    if (activeConversationId === conversation.id) startNewChat();
                    await loadConversationHistory();
                } catch (error) { window.alert(error.message); }
            });
            actions.append(rename, remove);
            item.append(open, actions);
            list.appendChild(item);
        });
        initializeIcons();
    };

    const renderWorkspaceConversationHistory = (payload) => {
        const list = document.querySelector("[data-workspace-history-list]");
        const empty = document.querySelector("[data-workspace-history-empty]");
        if (!list || !empty) return;
        list.replaceChildren();
        empty.hidden = payload.items.length > 0;
        payload.items.forEach((conversation) => {
            const row = document.createElement("article");
            row.className = "workspace-history-row";
            const copy = document.createElement("div");
            copy.className = "workspace-history-copy";
            const title = document.createElement("strong");
            title.textContent = conversation.title;
            const meta = document.createElement("span");
            meta.textContent = `${conversation.message_count} ${conversation.message_count === 1 ? "message" : "messages"} · ${dateTimeLabel(conversation.last_message_at)}`;
            copy.append(title, meta);
            const open = document.createElement("button");
            open.type = "button";
            open.className = "button button-secondary";
            open.textContent = "Open conversation";
            open.addEventListener("click", () => openConversation(conversation.id, activeWorkspaceId));
            row.append(copy, open);
            list.appendChild(row);
        });
        initializeIcons();
    };

    const loadConversationHistory = async () => {
        if (!activeWorkspaceId) return;
        try {
            const payload = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/conversations?limit=100&offset=0`);
            renderConversationHistory(payload);
            renderWorkspaceConversationHistory(payload);
        } catch (error) {
            if (error.status === 401) showAuth("login", "Your session has expired. Please sign in again.");
        }
    };

    const renderGlobalConversationHistory = (items) => {
        const list = document.querySelector("[data-global-history]");
        const empty = document.querySelector("[data-global-history-empty]");
        if (!list || !empty) return;
        const query = document.querySelector("[data-history-search]")?.value.trim().toLowerCase() || "";
        const filtered = items.filter((item) => !query || item.title.toLowerCase().includes(query) || item.workspace_name.toLowerCase().includes(query));
        list.replaceChildren();
        empty.hidden = filtered.length > 0;
        filtered.forEach((conversation) => {
            const card = document.createElement("article");
            card.className = "history-card";
            const heading = document.createElement("div");
            heading.className = "history-card-heading";
            const title = document.createElement("h2");
            title.textContent = conversation.title;
            const workspace = document.createElement("span");
            workspace.textContent = conversation.workspace_name;
            heading.append(title, workspace);
            const meta = document.createElement("p");
            meta.textContent = `${conversation.message_count} ${conversation.message_count === 1 ? "message" : "messages"} · ${dateLabel(conversation.last_message_at)}`;
            const actions = document.createElement("div");
            actions.className = "history-card-actions";
            const open = document.createElement("button");
            open.className = "button button-secondary";
            open.type = "button";
            open.textContent = "Open conversation";
            open.addEventListener("click", () => openConversation(conversation.id, conversation.workspace_id));
            const rename = document.createElement("button");
            rename.className = "text-button";
            rename.type = "button";
            rename.textContent = "Rename";
            rename.addEventListener("click", async () => {
                const titleValue = window.prompt("Rename conversation", conversation.title);
                if (titleValue === null) return;
                try {
                    await apiRequest(`/api/v1/workspaces/${conversation.workspace_id}/conversations/${conversation.id}`, { method: "PATCH", headers: { "X-CSRF-Token": csrfToken() }, body: JSON.stringify({ title: titleValue }) });
                    await loadGlobalConversationHistory();
                } catch (error) { window.alert(error.message); }
            });
            const remove = document.createElement("button");
            remove.className = "text-button danger-text";
            remove.type = "button";
            remove.textContent = "Delete";
            remove.addEventListener("click", async () => {
                if (!window.confirm(`Delete ${conversation.title}? This cannot be undone.`)) return;
                try {
                    await apiRequest(`/api/v1/workspaces/${conversation.workspace_id}/conversations/${conversation.id}`, { method: "DELETE", headers: { "X-CSRF-Token": csrfToken() } });
                    await loadGlobalConversationHistory();
                } catch (error) { window.alert(error.message); }
            });
            actions.append(open, rename, remove);
            card.append(heading, meta, actions);
            list.appendChild(card);
        });
    };

    const loadGlobalConversationHistory = async () => {
        if (!accessibleWorkspaces.length) await loadWorkspaces();
        const results = await Promise.all(accessibleWorkspaces.map(async (workspace) => {
            try {
                const payload = await apiRequest(`/api/v1/workspaces/${workspace.id}/conversations?limit=100&offset=0`);
                return payload.items.map((item) => ({ ...item, workspace_name: workspace.name }));
            } catch { return []; }
        }));
        renderGlobalConversationHistory(results.flat().sort((a, b) => new Date(b.last_message_at) - new Date(a.last_message_at)));
    };

    const loadSettings = () => {
        if (!currentUser) return;
        document.querySelector("[data-settings-name]").textContent = currentUser.full_name;
        document.querySelector("[data-settings-email]").textContent = currentUser.email;
        document.querySelector("[data-settings-role]").textContent = currentUser.role;
        const theme = localStorage.getItem("knowledge-assistant-theme") || "system";
        document.querySelectorAll("[data-theme-option]").forEach((option) => { option.checked = option.value === theme; });
        document.body.dataset.theme = theme === "system" ? "" : theme;
        document.querySelector("[data-pref-sources]").checked = localStorage.getItem("knowledge-assistant-show-sources") !== "false";
        document.querySelector("[data-pref-enter]").checked = localStorage.getItem("knowledge-assistant-enter-send") !== "false";
        document.querySelector("[data-pref-detailed]").checked = localStorage.getItem("knowledge-assistant-response-style") === "detailed";
    };

    const startNewChat = async (workspaceId = null) => {
        activeConversationId = null;
        if (workspaceId !== null) {
            const workspace = accessibleWorkspaces.find((item) => item.id === Number(workspaceId));
            activeWorkspaceId = workspace ? workspace.id : null;
        } else {
            chatHasIndexedDocuments = false;
            activeWorkspaceId = null;
        }
        if (activeWorkspaceId) chatSessions.set(activeWorkspaceId, { messages: [] });
        window.location.hash = "chat";
        showTopView("chat");
        populateChatWorkspaceSelector();
        if (activeWorkspaceId) await setChatWorkspace(activeWorkspaceId, false);
        else {
            document.querySelector("[data-global-chat-title]").textContent = "Choose a workspace";
            document.querySelector("[data-workspace-chat-query]").disabled = true;
            document.querySelector("[data-workspace-chat-documents]").disabled = true;
            document.querySelector("[data-chat-submit]").disabled = true;
            document.querySelector("[data-chat-message]").textContent = "";
            document.querySelector("[data-chat-documents-link]").hidden = true;
            renderChatSession(null);
        }
    };

    const openConversation = async (conversationId, workspaceId = activeWorkspaceId) => {
        try {
            activeWorkspaceId = Number(workspaceId);
            const payload = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/conversations/${conversationId}?message_limit=200&message_offset=0`);
            activeConversationId = payload.id;
            chatSessions.set(activeWorkspaceId, {
                messages: payload.messages.map((message) => ({
                    role: message.role,
                    content: message.content,
                    sources: message.sources || [],
                    status: message.status,
                })),
            });
            window.location.hash = `chat/${activeWorkspaceId}/${payload.id}`;
            showTopView("chat");
            populateChatWorkspaceSelector();
            document.querySelector("[data-chat-workspace-selector]").value = String(activeWorkspaceId);
            await setChatWorkspace(activeWorkspaceId, false);
            renderChatSession(activeWorkspaceId);
            await loadConversationHistory();
        } catch (error) {
            window.alert(error.message);
        }
    };

    const appendInlineMarkdown = (container, value) => {
        const pattern = /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`)/g;
        let lastIndex = 0;
        value.replace(pattern, (match, _, offset) => {
            if (offset > lastIndex) container.appendChild(document.createTextNode(value.slice(lastIndex, offset)));
            const element = match.startsWith("`") ? document.createElement("code") : document.createElement("strong");
            element.textContent = match.slice(match.startsWith("`") ? 1 : 2, match.startsWith("`") ? -1 : -2);
            container.appendChild(element);
            lastIndex = offset + match.length;
            return match;
        });
        if (lastIndex < value.length) container.appendChild(document.createTextNode(value.slice(lastIndex)));
    };

    const renderMarkdown = (container, markdown) => {
        container.replaceChildren();
        const lines = String(markdown || "").replace(/\r/g, "").split("\n");
        let index = 0;
        while (index < lines.length) {
            const line = lines[index];
            if (!line.trim()) { index += 1; continue; }
            if (line.trim().startsWith("```")) {
                const code = document.createElement("code");
                const codeLines = [];
                index += 1;
                while (index < lines.length && !lines[index].trim().startsWith("```")) codeLines.push(lines[index++]);
                index += 1;
                code.textContent = codeLines.join("\n");
                const pre = document.createElement("pre");
                pre.appendChild(code);
                container.appendChild(pre);
                continue;
            }
            const heading = line.match(/^(#{1,3})\s+(.+)$/);
            if (heading) {
                const element = document.createElement(`h${heading[1].length}`);
                appendInlineMarkdown(element, heading[2]);
                container.appendChild(element);
                index += 1;
                continue;
            }
            const isTable = line.includes("|") && index + 1 < lines.length && /^\s*\|?\s*:?-{3,}/.test(lines[index + 1]);
            if (isTable) {
                const table = document.createElement("table");
                const head = document.createElement("thead");
                const body = document.createElement("tbody");
                const parseRow = (row) => row.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
                const headerRow = document.createElement("tr");
                parseRow(line).forEach((cell) => { const th = document.createElement("th"); appendInlineMarkdown(th, cell); headerRow.appendChild(th); });
                head.appendChild(headerRow);
                table.append(head);
                index += 2;
                while (index < lines.length && lines[index].includes("|") && lines[index].trim()) {
                    const row = document.createElement("tr");
                    parseRow(lines[index++]).forEach((cell) => { const td = document.createElement("td"); appendInlineMarkdown(td, cell); row.appendChild(td); });
                    body.appendChild(row);
                }
                table.appendChild(body);
                container.appendChild(table);
                continue;
            }
            const listMatch = line.match(/^\s*[-*]\s+(.+)$/);
            const orderedMatch = line.match(/^\s*\d+\.\s+(.+)$/);
            if (listMatch || orderedMatch) {
                const list = document.createElement(orderedMatch ? "ol" : "ul");
                while (index < lines.length) {
                    const match = lines[index].match(orderedMatch ? /^\s*\d+\.\s+(.+)$/ : /^\s*[-*]\s+(.+)$/);
                    if (!match) break;
                    const item = document.createElement("li");
                    appendInlineMarkdown(item, match[1]);
                    list.appendChild(item);
                    index += 1;
                }
                container.appendChild(list);
                continue;
            }
            const paragraph = [];
            while (index < lines.length && lines[index].trim() && !/^(#{1,3})\s+|^\s*[-*]\s+|^\s*\d+\.\s+|^```/.test(lines[index])) paragraph.push(lines[index++]);
            const element = document.createElement("p");
            appendInlineMarkdown(element, paragraph.join(" "));
            container.appendChild(element);
        }
    };

    const renderChatSources = (sources) => {
        if (!sources?.length) return null;
        const section = document.createElement("section");
        section.className = "chat-sources";
        const heading = document.createElement("h4");
        heading.textContent = "Sources";
        section.appendChild(heading);
        sources.forEach((source) => {
            const details = document.createElement("details");
            const summary = document.createElement("summary");
            const page = source.page_number ? ` · Page ${source.page_number}` : "";
            summary.textContent = `[${source.source_id}] ${source.filename}${page}`;
            const excerpt = document.createElement("p");
            excerpt.textContent = source.excerpt;
            details.append(summary, excerpt);
            section.appendChild(details);
        });
        return section;
    };

    const renderChatMessage = (message, workspaceId, messageIndex) => {
        const article = document.createElement("article");
        article.className = `chat-message is-${message.role}`;
        const label = document.createElement("span");
        label.className = "chat-message-role";
        label.textContent = message.role === "user" ? "You" : "Knowledge Assistant";
        const body = document.createElement("div");
        body.className = "chat-message-body";
        if (message.role === "assistant") renderMarkdown(body, message.content);
        else body.textContent = message.content;
        article.append(label, body);
        if (message.role === "assistant") {
            const sources = localStorage.getItem("knowledge-assistant-show-sources") === "false" ? null : renderChatSources(message.sources);
            if (sources) article.appendChild(sources);
            const actions = document.createElement("div");
            actions.className = "chat-message-actions";
            const copy = document.createElement("button");
            copy.type = "button";
            copy.className = "text-button";
            copy.textContent = "Copy";
            copy.addEventListener("click", async () => {
                await navigator.clipboard.writeText(message.content);
                copy.textContent = "Copied";
                setTimeout(() => { copy.textContent = "Copy"; }, 1200);
            });
            const regenerate = document.createElement("button");
            regenerate.type = "button";
            regenerate.className = "text-button";
            regenerate.textContent = "Regenerate";
            regenerate.addEventListener("click", () => regenerateChat(workspaceId, messageIndex));
            actions.append(copy, regenerate);
            article.appendChild(actions);
        }
        return article;
    };

    const renderChatSession = (workspaceId, loading = false) => {
        const container = document.querySelector("[data-chat-messages]");
        const session = chatSessions.get(workspaceId) || { messages: [] };
        container.replaceChildren();
        session.messages.forEach((message, index) => container.appendChild(renderChatMessage(message, workspaceId, index)));
        if (!session.messages.length && !loading) {
            const empty = document.createElement("div");
            empty.className = "chat-session-empty";
            const heading = document.createElement("h3");
            heading.textContent = "Start a workspace conversation";
            const description = document.createElement("p");
            description.textContent = "Ask a question about the indexed documents in this workspace.";
            empty.append(heading, description);
            container.appendChild(empty);
        }
        if (loading) {
            const indicator = document.createElement("div");
            indicator.className = "chat-thinking";
            indicator.textContent = "Thinking...";
            container.appendChild(indicator);
        }
        container.scrollTop = container.scrollHeight;
    };

    const requestChatAnswer = async (workspaceId, query, selectedDocuments, history, session, submit, message) => {
        renderChatSession(workspaceId, true);
        submit.disabled = true;
        try {
            const payload = await apiRequest(`/api/v1/workspaces/${workspaceId}/chat`, {
                method: "POST",
                headers: { "X-CSRF-Token": csrfToken() },
                body: JSON.stringify({ query, top_k: 5, conversation_id: activeConversationId, ...(selectedDocuments.length ? { document_ids: selectedDocuments } : {}) }),
            });
            activeConversationId = payload.conversation_id;
            message.textContent = payload.status === "answered" ? "" : payload.answer;
            await openConversation(payload.conversation_id, workspaceId);
            await loadDashboardActivity();
        } catch (error) {
            message.textContent = error.status === 401 ? "Your session has expired. Please sign in again." : error.message;
            renderChatSession(workspaceId);
        } finally {
            submit.disabled = false;
            initializeIcons();
        }
    };

    const regenerateChat = async (workspaceId, messageIndex) => {
        const session = chatSessions.get(workspaceId);
        if (!session || messageIndex < 1) return;
        const query = session.messages[messageIndex - 1]?.content;
        if (!query) return;
        const history = session.messages.slice(0, messageIndex - 1).map((item) => ({ role: item.role, content: item.content })).slice(-4);
        session.messages = session.messages.slice(0, messageIndex);
        const form = document.querySelector("[data-workspace-chat-form]");
        const selected = Array.from(form.querySelector("[data-workspace-chat-documents]").selectedOptions).filter((option) => !option.disabled).map((option) => Number(option.value));
        await requestChatAnswer(workspaceId, query, selected, history, session, form.querySelector("[data-chat-submit]"), form.querySelector("[data-chat-message]"));
    };

    document.querySelector("[data-workspace-chat-form]")?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const input = form.querySelector("[data-workspace-chat-query]");
        const message = form.querySelector("[data-chat-message]");
        const submit = form.querySelector("[data-chat-submit]");
        const query = input.value.trim();
        if (!query || submit.disabled) return;
        if (!chatHasIndexedDocuments) {
            message.textContent = "No indexed documents are available in this workspace yet. Upload and index a document first.";
            return;
        }
        const selected = Array.from(form.querySelector("[data-workspace-chat-documents]").selectedOptions).filter((option) => !option.disabled).map((option) => Number(option.value));
        const session = chatSessions.get(activeWorkspaceId) || { messages: [] };
        chatSessions.set(activeWorkspaceId, session);
        const history = session.messages.map((item) => ({ role: item.role, content: item.content })).slice(-4);
        session.messages.push({ role: "user", content: query });
        input.value = "";
        input.style.height = "auto";
        message.textContent = "";
        await requestChatAnswer(activeWorkspaceId, query, selected, history, session, submit, message);
    });

    document.querySelector("[data-workspace-chat-query]")?.addEventListener("keydown", (event) => {
        const enterToSend = localStorage.getItem("knowledge-assistant-enter-send") !== "false";
        if (event.key === "Enter" && !event.shiftKey && enterToSend) {
            event.preventDefault();
            event.currentTarget.form.requestSubmit();
        }
    });

    const renderSearchResults = (payload) => {
        const results = document.querySelector("[data-search-results]");
        const empty = document.querySelector("[data-search-empty]");
        results.replaceChildren();
        empty.hidden = payload.results.length > 0;
        results.hidden = payload.results.length === 0;
        payload.results.forEach((result, index) => {
            const card = document.createElement("article");
            card.className = "search-result-card";
            const heading = document.createElement("div");
            heading.className = "search-result-heading";
            const position = document.createElement("span");
            position.className = "search-result-position";
            position.textContent = `Result ${index + 1}`;
            const source = document.createElement("strong");
            source.textContent = result.filename;
            heading.append(position, source);
            const meta = document.createElement("span");
            meta.className = "search-result-meta";
            const page = result.page_number ? `Page ${result.page_number}` : "Page unavailable";
            const score = result.score === null || result.score === undefined ? "Similarity unavailable" : `Similarity ${result.score.toFixed(3)} (not confidence)`;
            meta.textContent = `${result.file_type} · ${page} · Chunk ${result.chunk_index} · ${score}`;
            const text = document.createElement("p");
            text.className = "search-result-text";
            text.textContent = result.text;
            card.append(heading, meta, text);
            results.appendChild(card);
        });
    };

    document.querySelector("[data-semantic-search-form]")?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const query = form.querySelector("[data-semantic-search-query]").value.trim();
        const message = form.querySelector("[data-semantic-search-message]");
        const submit = form.querySelector("[data-semantic-search-submit]");
        message.textContent = "";
        if (!query) { message.textContent = "Enter a natural-language search query."; return; }
        const selectedDocuments = Array.from(form.querySelector("[data-semantic-search-documents]").selectedOptions)
            .filter((option) => !option.disabled)
            .map((option) => Number(option.value));
        submit.disabled = true;
        submit.dataset.originalLabel = submit.textContent;
        submit.textContent = "Searching...";
        try {
            const payload = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/search`, {
                method: "POST",
                headers: { "X-CSRF-Token": csrfToken() },
                body: JSON.stringify({
                    query,
                    top_k: Number(form.querySelector("[data-semantic-search-top-k]").value),
                    ...(selectedDocuments.length ? { document_ids: selectedDocuments } : {}),
                }),
            });
            renderSearchResults(payload);
        } catch (error) {
            message.textContent = error.message;
            document.querySelector("[data-search-results]").hidden = true;
            document.querySelector("[data-search-empty]").hidden = false;
        } finally {
            submit.disabled = false;
            submit.innerHTML = '<i data-lucide="search" aria-hidden="true"></i> Search documents';
            initializeIcons();
        }
    });

    const uploadFiles = (files) => {
        const selected = Array.from(files);
        const maxFiles = 10;
        const validSelection = selected.slice(0, maxFiles);
        if (selected.length > maxFiles) window.alert("You can select up to 10 documents at a time.");
        const queue = document.querySelector("[data-upload-queue]");
        validSelection.forEach((file) => {
            const item = document.createElement("div");
            item.className = "upload-item";
            const icon = document.createElement("i");
            icon.setAttribute("data-lucide", "file-up");
            icon.setAttribute("aria-hidden", "true");
            const name = document.createElement("span");
            name.className = "upload-item-name";
            name.textContent = file.name;
            const progress = document.createElement("div");
            progress.className = "upload-progress";
            const progressBar = document.createElement("span");
            progress.appendChild(progressBar);
            const status = document.createElement("span");
            status.className = "upload-item-status";
            status.textContent = "Uploading...";
            item.append(icon, name, progress, status);
            queue.appendChild(item);
            initializeIcons();
            const extension = file.name.split(".").pop()?.toLowerCase();
            if (!["pdf", "docx", "txt"].includes(extension) || file.size === 0 || file.size > 20 * 1024 * 1024) {
                status.textContent = file.size > 20 * 1024 * 1024 ? "Failed — file is too large" : "Failed — unsupported or empty file";
                status.classList.add("is-error");
                progress.hidden = true;
                return;
            }
            const request = new XMLHttpRequest();
            request.open("POST", `/api/v1/workspaces/${activeWorkspaceId}/documents`);
            request.withCredentials = true;
            request.setRequestHeader("X-CSRF-Token", csrfToken());
            request.upload.addEventListener("progress", (event) => {
                if (event.lengthComputable) progressBar.style.width = `${Math.round((event.loaded / event.total) * 100)}%`;
            });
            request.addEventListener("load", async () => {
                let response = {};
                try { response = JSON.parse(request.responseText); } catch { /* keep generic message */ }
                if (request.status === 201) {
                    status.textContent = "Uploaded — awaiting processing";
                    progressBar.style.width = "100%";
                    await loadDocuments();
                    await loadWorkspaces();
                } else {
                    status.textContent = `Failed — ${response.detail || "upload error"}`;
                    status.classList.add("is-error");
                }
            });
            request.addEventListener("error", () => {
                status.textContent = "Failed — network error";
                status.classList.add("is-error");
            });
            const formData = new FormData();
            formData.append("file", file);
            request.send(formData);
        });
    };

    document.querySelectorAll("[data-workspace-tab]").forEach((button) => button.addEventListener("click", () => showWorkspaceTab(button.dataset.workspaceTab)));
    document.querySelectorAll("[data-upload-documents]").forEach((button) => button.addEventListener("click", () => document.querySelector("[data-document-input]").click()));
    document.querySelector("[data-browse-documents]")?.addEventListener("click", (event) => { event.stopPropagation(); document.querySelector("[data-document-input]").click(); });
    document.querySelector("[data-document-input]")?.addEventListener("change", (event) => { uploadFiles(event.target.files); event.target.value = ""; });
    const dropzone = document.querySelector("[data-upload-dropzone]");
    dropzone?.addEventListener("click", (event) => { if (event.target === dropzone) document.querySelector("[data-document-input]").click(); });
    dropzone?.addEventListener("dragover", (event) => { event.preventDefault(); dropzone.classList.add("is-dragging"); });
    dropzone?.addEventListener("dragleave", () => dropzone.classList.remove("is-dragging"));
    dropzone?.addEventListener("drop", (event) => { event.preventDefault(); dropzone.classList.remove("is-dragging"); uploadFiles(event.dataTransfer.files); });
    ["[data-document-type-filter]", "[data-document-status-filter]", "[data-document-sort]"].forEach((selector) => document.querySelector(selector)?.addEventListener("change", loadDocuments));
    let searchTimer;
    document.querySelector("[data-document-search]")?.addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(loadDocuments, 250); });

    document.querySelectorAll("[data-open-workspace-modal]").forEach((button) => button.addEventListener("click", () => {
        workspaceEditingId = null;
        document.querySelector("#workspace-modal-title").textContent = "Create a workspace";
        document.querySelector("[data-workspace-submit]").textContent = "Create workspace";
        openModal(workspaceModal);
    }));
    document.querySelectorAll("[data-close-modal]").forEach((button) => button.addEventListener("click", closeModal));
    workspaceModalBackdrop?.addEventListener("click", (event) => {
        if (event.target === workspaceModalBackdrop) closeModal();
    });

    workspaceForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearErrors(workspaceForm);
        const formData = new FormData(workspaceForm);
        const name = String(formData.get("name") || "").trim();
        const description = String(formData.get("description") || "").trim();
        if (!name) { workspaceForm.querySelector("[data-workspace-error='name']").textContent = "Workspace name is required."; return; }
        if (name.length > 100) { workspaceForm.querySelector("[data-workspace-error='name']").textContent = "Workspace name must be 100 characters or fewer."; return; }
        if (description.length > 500) { workspaceForm.querySelector("[data-workspace-error='description']").textContent = "Description must be 500 characters or fewer."; return; }
        const submit = document.querySelector("[data-workspace-submit]");
        submit.disabled = true;
        try {
            const editedWorkspaceId = workspaceEditingId;
            const method = editedWorkspaceId ? "PATCH" : "POST";
            const path = editedWorkspaceId ? `/api/v1/workspaces/${editedWorkspaceId}` : "/api/v1/workspaces";
            await apiRequest(path, { method, headers: { "X-CSRF-Token": csrfToken() }, body: JSON.stringify({ name, description }) });
            closeModal();
            if (editedWorkspaceId) await loadWorkspaceDetails(editedWorkspaceId);
            await loadWorkspaces();
        } catch (error) {
            setMessage(workspaceForm, error.message);
        } finally {
            submit.disabled = false;
        }
    });

    document.querySelector("[data-edit-workspace]")?.addEventListener("click", async () => {
        try {
            const workspace = await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}`);
            workspaceEditingId = activeWorkspaceId;
            document.querySelector("#workspace-modal-title").textContent = "Edit workspace";
            document.querySelector("[data-workspace-submit]").textContent = "Save changes";
            workspaceForm.querySelector("[name='name']").value = workspace.name;
            workspaceForm.querySelector("[name='description']").value = workspace.description;
            openModal(workspaceModal);
        } catch (error) { window.alert(error.message); }
    });

    document.querySelector("[data-delete-workspace]")?.addEventListener("click", async () => {
        if (!window.confirm("Delete this workspace and its membership records? This cannot be undone.")) return;
        try {
            await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}`, { method: "DELETE", headers: { "X-CSRF-Token": csrfToken() } });
            setDetailsView(false);
            await loadWorkspaces();
        } catch (error) { window.alert(error.message); }
    });
    document.querySelector("[data-workspace-back]")?.addEventListener("click", () => setDetailsView(false));
    document.querySelector("[data-open-member-modal]")?.addEventListener("click", () => openModal(memberModal));
    document.querySelectorAll("[data-start-chat-workspace]").forEach((button) => button.addEventListener("click", () => startNewChat(activeWorkspaceId)));
    memberForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearErrors(memberForm);
        const formData = new FormData(memberForm);
        const email = String(formData.get("email") || "").trim();
        if (!email || !email.includes("@")) { memberForm.querySelector("[data-member-error='email']").textContent = "Enter a valid email address."; return; }
        const submit = document.querySelector("[data-member-submit]");
        submit.disabled = true;
        try {
            await apiRequest(`/api/v1/workspaces/${activeWorkspaceId}/members`, { method: "POST", headers: { "X-CSRF-Token": csrfToken() }, body: JSON.stringify({ email, role: formData.get("role") }) });
            closeModal();
            await loadWorkspaceDetails(activeWorkspaceId);
            await loadWorkspaces();
        } catch (error) { setMessage(memberForm, error.message); }
        finally { submit.disabled = false; }
    });

    document.querySelector("[data-logout]")?.addEventListener("click", async () => {
        try {
            await apiRequest(`${AUTH_API}/logout`, {
                method: "POST",
                headers: { "X-CSRF-Token": csrfToken() },
            });
        } catch (error) {
            if (error.status !== 401) {
                window.alert("Log out could not be confirmed. Refresh the page and try again.");
                return;
            }
        }
        showAuth();
    });

    document.querySelectorAll("[data-start-chat], [data-new-chat]").forEach((button) => button.addEventListener("click", startNewChat));
    document.querySelector("[data-chat-workspace-selector]")?.addEventListener("change", async (event) => {
        window.location.hash = "chat";
        await setChatWorkspace(event.target.value, true);
    });
    document.querySelector("[data-workspace-chat-query]")?.addEventListener("input", (event) => {
        const submit = document.querySelector("[data-chat-submit]");
        submit.disabled = !activeWorkspaceId || event.currentTarget.value.trim().length === 0;
        event.currentTarget.style.height = "auto";
        event.currentTarget.style.height = `${Math.min(event.currentTarget.scrollHeight, 160)}px`;
    });
    document.querySelector("[data-history-search]")?.addEventListener("input", () => loadGlobalConversationHistory());
    document.querySelector("[data-settings-logout]")?.addEventListener("click", () => document.querySelector("[data-logout]")?.click());
    document.querySelectorAll("[data-theme-option]").forEach((option) => option.addEventListener("change", () => {
        localStorage.setItem("knowledge-assistant-theme", option.value);
        document.body.dataset.theme = option.value === "system" ? "" : option.value;
    }));
    document.querySelector("[data-pref-sources]")?.addEventListener("change", (event) => localStorage.setItem("knowledge-assistant-show-sources", event.target.checked));
    document.querySelector("[data-pref-enter]")?.addEventListener("change", (event) => localStorage.setItem("knowledge-assistant-enter-send", event.target.checked));
    document.querySelector("[data-pref-detailed]")?.addEventListener("change", (event) => localStorage.setItem("knowledge-assistant-response-style", event.target.checked ? "detailed" : "concise"));
    window.addEventListener("hashchange", routeFromHash);

    const checkAuthentication = async () => {
        try {
            const user = await apiRequest(`${AUTH_API}/me`);
            showDashboard(user);
        } catch (error) {
            showAuth("login", error.status === 503 ? "Authentication is temporarily unavailable." : "");
        }
    };

    initializeIcons();
    checkAuthentication();
});
