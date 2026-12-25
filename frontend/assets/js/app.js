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
    const loginForm = document.querySelector("[data-login-form]");
    const registerForm = document.querySelector("[data-register-form]");
    const authTitle = document.querySelector("[data-auth-title]");
    const authSubtitle = document.querySelector("[data-auth-subtitle]");

    const showAuth = (view = "login", message = "") => {
        authShell.hidden = false;
        appShell.hidden = true;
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
        authShell.hidden = true;
        appShell.hidden = false;
        document.querySelector("[data-user-name]").textContent = user.full_name;
        document.querySelector("[data-user-email]").textContent = `${user.email} · ${user.role}`;
        initializeIcons();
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
    const questionInput = document.querySelector("[data-question-input]");
    const sendButton = document.querySelector("[data-send-button]");
    const composer = document.querySelector("[data-composer]");
    const composerNote = document.querySelector("[data-composer-note]");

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
    navItems.forEach((item) => item.addEventListener("click", () => {
        navItems.forEach((navItem) => navItem.classList.remove("is-active"));
        item.classList.add("is-active");
        if (window.innerWidth <= 820) setSidebarState(false);
    }));

    const updateComposerState = () => {
        if (!questionInput || !sendButton) return;
        sendButton.disabled = questionInput.value.trim().length === 0;
        questionInput.style.height = "auto";
        questionInput.style.height = `${Math.min(questionInput.scrollHeight, 120)}px`;
    };
    document.querySelectorAll("[data-question]").forEach((suggestion) => suggestion.addEventListener("click", () => {
        questionInput.value = suggestion.dataset.question;
        updateComposerState();
        questionInput.focus();
    }));
    questionInput?.addEventListener("input", updateComposerState);
    composer?.addEventListener("submit", (event) => {
        event.preventDefault();
        composerNote.textContent = "Chat responses will be available in a later stage.";
        questionInput.focus();
    });

    document.querySelector("[data-logout]")?.addEventListener("click", async () => {
        try {
            await apiRequest(`${AUTH_API}/logout`, {
                method: "POST",
                headers: { "X-CSRF-Token": csrfToken() },
            });
        } catch {
            // Clear the local view even if the server session has already expired.
        }
        showAuth("login", "You have been logged out.");
    });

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
