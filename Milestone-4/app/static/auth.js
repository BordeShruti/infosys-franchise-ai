// ======================================================
// FRANCHISEOPS AI - AUTHENTICATION JAVASCRIPT
// Connected to the existing FastAPI backend
// ======================================================


// ======================================================
// AUTHENTICATION STATE
// ======================================================

let token = null; // The integrated app uses an HttpOnly session cookie.

let otpResends = 0;
const MAX_OTP_RESENDS = 2;

let otpAttempts = 0;
const MAX_OTP_ATTEMPTS = 5;



// ======================================================
// MESSAGE DISPLAY
// ======================================================

function showMessage(text, ok = false) {

    const el = document.getElementById("message");

    if (!el) return;

    el.textContent = text || "";
    el.className = "message" + (ok ? " ok" : "");
}


// ======================================================
// SAFE ELEMENT ACCESS
// ======================================================

function setValue(id, value) {

    const element = document.getElementById(id);

    if (element) {
        element.value = value ?? "";
    }
}

function getValue(id) {

    const element = document.getElementById(id);

    return element ? element.value.trim() : "";
}


// ======================================================
// FORM NAVIGATION
// ======================================================

function showForm(name) {

    const forms = [
        "login",
        "signup",
        "forgot",
        "otp-verification",
        "reset",
        "security-recovery"
    ];

    forms.forEach(id => {

        const form = document.getElementById(id + "-form");

        if (form) {
            form.classList.toggle("hidden", id !== name);
        }
    });

    const loginTab = document.getElementById("login-tab");
    const signupTab = document.getElementById("signup-tab");

    if (loginTab && signupTab) {

        loginTab.classList.toggle("active", name === "login");
        signupTab.classList.toggle("active", name === "signup");

        const showTabs = ["login", "signup"].includes(name);

        loginTab.style.display = showTabs ? "" : "none";
        signupTab.style.display = showTabs ? "" : "none";
    }

    showMessage("");
}


// ======================================================
// API REQUEST FUNCTION
// ======================================================

async function api(path, body = null, auth = false) {

    const headers = {
        "Content-Type": "application/json"
    };

    if (auth && token) {
        headers.Authorization = "Bearer " + token;
    }

    let response;

    try {

        response = await fetch(path, {
            method: body === null ? "GET" : "POST",
            headers,
            credentials: "same-origin",
            body: body === null ? undefined : JSON.stringify(body)
        });

    } catch (networkError) {

        throw new Error(
            "Unable to connect to the server. Please check whether FastAPI is running."
        );
    }

    const data = await response.json().catch(() => ({
        detail: "Unexpected server response."
    }));

    if (!response.ok) {

        let errorMessage = data.detail || "Request failed.";

        if (Array.isArray(errorMessage)) {

            errorMessage = errorMessage
                .map(item => item.msg || "Invalid input")
                .join(", ");
        }

        const error = new Error(errorMessage);

        error.status = response.status;

        throw error;
    }

    return data;
}


// ======================================================
// PASSWORD VALIDATION
// ======================================================

function validatePassword(password) {

    if (password.length < 8) {
        return "Password must contain at least 8 characters.";
    }

    if (new TextEncoder().encode(password).length > 72) {
        return "Password must not exceed 72 UTF-8 bytes.";
    }

    if (/\s/.test(password)) {
        return "Password must not contain spaces.";
    }

    if (!/[A-Z]/.test(password)) {
        return "Password must contain an uppercase letter.";
    }

    if (!/[a-z]/.test(password)) {
        return "Password must contain a lowercase letter.";
    }

    if (!/[0-9]/.test(password)) {
        return "Password must contain a number.";
    }

    if (!/[^A-Za-z0-9\s]/.test(password)) {
        return "Password must contain a special character.";
    }

    return null;
}




// ======================================================
// OTP ATTEMPT DISPLAY
// Backend is the source of truth for OTP attempts.
// ======================================================

function updateOTPAttemptCount() {

    const attemptCount =
        document.getElementById("otp-attempt-count");

    if (!attemptCount) return;

    const remaining = Math.max(
        0,
        MAX_OTP_ATTEMPTS - otpAttempts
    );

    attemptCount.textContent =
        `Attempts remaining: ${remaining}/${MAX_OTP_ATTEMPTS}`;
}


function resetOTPAttempts() {

    otpAttempts = 0;

    updateOTPAttemptCount();

    const verifyButton = document.querySelector(
        "#otp-verification-form button[type='submit']"
    );

    if (verifyButton) {
        verifyButton.disabled = false;
    }
}


function updateAttemptsFromBackend(message) {

    // Example backend message:
    // Incorrect OTP. 4 attempt(s) remaining.

    const match = message.match(
        /(\d+)\s+attempt(?:\(s\)|s)?\s+remaining/i
    );

    if (match) {

        const remaining = Math.min(
            MAX_OTP_ATTEMPTS,
            Math.max(0, Number(match[1]))
        );

        otpAttempts = MAX_OTP_ATTEMPTS - remaining;

        updateOTPAttemptCount();

        return;
    }

    if (
        message.toLowerCase().includes("maximum attempts reached")
    ) {

        otpAttempts = MAX_OTP_ATTEMPTS;

        updateOTPAttemptCount();

        const verifyButton = document.querySelector(
            "#otp-verification-form button[type='submit']"
        );

        if (verifyButton) {
            verifyButton.disabled = true;
        }
    }
}


// ======================================================
// OTP INPUT MODE
// ======================================================

function setOTPMode(enabled) {

    const otpInput =
        document.getElementById("verification-otp");

    const resendButton =
        document.getElementById("resend-otp-button");

    if (otpInput) {
        otpInput.disabled = !enabled;
        otpInput.required = enabled;

        if (!enabled) {
            otpInput.value = "";
        }
    }

    if (resendButton) {
        resendButton.style.display = enabled ? "" : "none";
        resendButton.disabled = !enabled;
    }
}


// ======================================================
// CREATE RESEND OTP BUTTON IF MISSING
// ======================================================

function createResendOTPButton() {

    const otpInput =
        document.getElementById("verification-otp");

    if (!otpInput) return;

    if (document.getElementById("resend-otp-button")) return;

    const button = document.createElement("button");

    button.type = "button";
    button.id = "resend-otp-button";
    button.textContent = "Resend OTP";
    button.disabled = false;

    button.style.marginTop = "10px";
    button.style.cursor = "pointer";

    button.addEventListener("click", resendOTP);

    otpInput.insertAdjacentElement("afterend", button);
}


// ======================================================
// SIGNUP
// POST /api/auth/signup
// ======================================================


async function signup(event) {

    event.preventDefault();

    const username = getValue("signup-username");
    const email = getValue("signup-email");

    // Get selected role
    const role = "staff"; // public self-registration is always least-privilege

    const password =
        document.getElementById("signup-password").value;

    const confirmPassword =
        document.getElementById("signup-confirm-password").value;

    const securityQuestion =
        getValue("signup-security-question");

    const securityAnswer =
        getValue("signup-security-answer");

    if (username.length < 3 || username.length > 50) {
        showMessage("Username must contain 3 to 50 characters.");
        return;
    }

    // Validate role
    if (!role) {
        showMessage("Please select your account role.");
        return;
    }

    const passwordError = validatePassword(password);

    if (passwordError) {
        showMessage(passwordError);
        return;
    }

    if (password !== confirmPassword) {
        showMessage("Passwords do not match.");
        return;
    }

    if (!securityQuestion || !securityAnswer) {
        showMessage("Please complete your password recovery details.");
        return;
    }

    if (securityAnswer.length > 200) {
        showMessage("Security answer must be 200 characters or fewer.");
        return;
    }

    showMessage("Creating your account...");

    try {

        const data = await api(
            "/api/auth/signup",
            {

    username,
    email,
    password,
    confirm_password: confirmPassword,
    security_question: securityQuestion,
    security_answer: securityAnswer,
    role: role
          }
        );

        const signupForm =
            document.getElementById("signup-form");

        if (signupForm) {
            signupForm.reset();
        }

        showForm("login");

        setValue("login-email", email);

        showMessage(
            data.message ||
            "Account created successfully. Please sign in.",
            true
        );

    } catch (error) {

        showMessage(error.message);
    }
}



// ======================================================
// LOGIN
// POST /api/auth/login
// ======================================================

// ======================================================
// LOGIN
// ======================================================

async function login(event) {
    event.preventDefault();
    const loginId = getValue("login-email");
    const password = document.getElementById("login-password")?.value || "";

    if (!loginId || !password) {
        showMessage("Enter your email/username and password.");
        return;
    }

    showMessage("Signing in...");
    try {
        const data = await api("/api/login", { email: loginId, login_id: loginId, password });
        if (!data || data.ok === false) throw new Error(data?.detail || data?.msg || "Sign-in failed.");
        showMessage("Login successful. Opening your role workspace...", true);
        // The server resolves the role and /api/me selects its configured landing page.
        window.location.replace("/");
    } catch (error) {
        showMessage(error.message || "Sign-in failed.");
    }
}

// ======================================================
// DISPLAY USER ROLE
// ======================================================

function displayUserRole(role) {

    const roleElement =
        document.getElementById("user-role");

    if (!roleElement || !role) {
        return;
    }

    const roleNames = {

        admin: "Admin",

        franchise_owner: "Franchise Owner",

        store_manager: "Store Manager",

        staff: "Staff",

        auditor: "Auditor"
    };

    roleElement.textContent =
        roleNames[role] || role;
}


// ======================================================
// FORGOT PASSWORD - REQUEST OTP
// POST /api/auth/forgot/otp/request
// ======================================================

async function forgot(event) {

    event.preventDefault();

    const email = getValue("forgot-email").toLowerCase();

    if (!email) {
        showMessage("Please enter your registered email address.");
        return;
    }

    sessionStorage.removeItem("reset_token");

    showMessage("Requesting OTP...");

    try {

        const data = await api(
            "/api/auth/forgot/otp/request",
            { email }
        );

        setValue("reset-email", email);

        const otpMessage =
            document.getElementById("otp-sent-to");

        if (otpMessage) {
            otpMessage.textContent =
                "If this address belongs to an active account, a code has been emailed to " + email + ". Check Inbox, Spam, and Promotions.";
        }

        setValue("verification-otp", "");

        otpResends = 0;

        resetOTPAttempts();

        setOTPMode(true);

        showForm("otp-verification");

        showMessage(
            data.message ||
            "Request processed. If this address belongs to an active account, a 6-digit code has been sent. Check Inbox, Spam, and Promotions.",
            true
        );

    } catch (error) {

        showMessage(error.message);
    }
}


// ======================================================
// VERIFY OTP
// POST /api/auth/forgot/otp/verify
// ======================================================

async function verifyOTP(event) {

    event.preventDefault();

    if (otpAttempts >= MAX_OTP_ATTEMPTS) {

        showMessage(
            "Maximum OTP attempts reached. Please request a new OTP."
        );

        return;
    }

    const email = getValue("reset-email");

    const otp = getValue("verification-otp");

    if (!email) {
        showMessage("Email address is missing. Please start again.");
        return;
    }

    if (!/^[0-9]{6}$/.test(otp)) {
        showMessage("Please enter a valid 6-digit OTP.");
        return;
    }

    showMessage("Verifying OTP...");

    try {

        const data = await api(
            "/api/auth/forgot/otp/verify",
            {
                email,
                otp
            }
        );

        if (!data.reset_token) {
            throw new Error(
                "Verification succeeded but no reset token was returned."
            );
        }

        sessionStorage.setItem(
            "reset_token",
            data.reset_token
        );

        setValue("reset-password", "");
        setValue("reset-confirm-password", "");

        showForm("reset");

        showMessage(
            "Email verified successfully. You can now reset your password.",
            true
        );

    } catch (error) {

        // Only an incorrect OTP consumes an attempt.
        // Expired OTP, 404, 429, 500 and network errors
        // are not incorrectly counted as wrong OTP entries.

        if (
            error.message.startsWith("Incorrect OTP.")
        ) {

            updateAttemptsFromBackend(error.message);

        } else if (
            error.message.toLowerCase().includes(
                "maximum attempts reached"
            )
        ) {

            updateAttemptsFromBackend(error.message);
        }

        showMessage(error.message);
    }
}


// ======================================================
// RESEND OTP
// Uses the existing OTP request endpoint.
// Backend enforces its 30-second cooldown.
// ======================================================

async function resendOTP() {

    const email = getValue("reset-email");

    const button =
        document.getElementById("resend-otp-button");

    if (!email) {

        showMessage("Please enter your email address again.");

        showForm("forgot");

        return;
    }

    if (otpResends >= MAX_OTP_RESENDS) {

        setValue("forgot-email", email);

        showForm("forgot");

        showMessage(
            "You have used both OTP resend attempts. Please start a new recovery session."
        );

        return;
    }

    if (button) {
        button.disabled = true;
    }

    showMessage("Requesting a new OTP...");

    try {

        const data = await api(
            "/api/auth/forgot/otp/request",
            { email }
        );

        // Increment only after a successful backend response.
        otpResends++;

        setValue("verification-otp", "");

        // The backend resets OTP attempts when a new OTP is issued.
        resetOTPAttempts();

        showMessage(
            data.message ||
            `Request processed. If this address belongs to an active account, a new code has been sent. Check Inbox, Spam, and Promotions. Resends used: ${otpResends}/${MAX_OTP_RESENDS}.`,
            true
        );

    } catch (error) {

        showMessage(error.message);

    } finally {

        if (button && otpResends < MAX_OTP_RESENDS) {
            button.disabled = false;
        }
    }
}


// ======================================================
// SECURITY QUESTION RECOVERY
// POST /api/auth/forgot/security-question
// ======================================================

async function recoverViaSecurity() {

    const email = getValue("forgot-email").toLowerCase();

    if (!email) {
        showMessage("Please enter your registered email address.");
        return;
    }

    showMessage("Retrieving your security question...");

    try {

        const data = await api(
            "/api/auth/forgot/security-question",
            { email }
        );

        if (!data.question) {
            showMessage("Unable to retrieve the security question.");
            return;
        }

        setValue("security-recovery-email", email);

        const questionElement =
            document.getElementById("display-security-question");

        if (questionElement) {
            questionElement.textContent = data.question;
        }

        showForm("security-recovery");

        showMessage(
            "Security question retrieved successfully.",
            true
        );

    } catch (error) {

        showMessage(error.message);
    }
}


// ======================================================
// VERIFY SECURITY ANSWER
// POST /api/auth/forgot/security-verify
// ======================================================

async function verifySecurityAnswer(event) {

    event.preventDefault();

    const email = getValue("security-recovery-email");

    const answer = getValue("recovery-security-answer");

    if (!email) {
        showMessage("Email address is missing. Please start again.");
        return;
    }

    if (!answer) {
        showMessage("Please enter your security answer.");
        return;
    }

    showMessage("Verifying your security answer...");

    try {

        const data = await api(
            "/api/auth/forgot/security-verify",
            {
                email,
                answer
            }
        );

        if (!data.reset_token) {
            throw new Error(
                "Security verification succeeded but no reset token was returned."
            );
        }

        sessionStorage.setItem(
            "reset_token",
            data.reset_token
        );

        setValue("reset-email", email);

        setValue("reset-password", "");

        setValue("reset-confirm-password", "");

        showForm("reset");

        showMessage(
            "Security answer verified successfully! You can now reset your password.",
            true
        );

    } catch (error) {

        // Stay on security recovery form so the user can retry.
        showMessage(error.message);
    }
}


// ======================================================
// RESET PASSWORD
// POST /api/auth/reset-password
// Works after either OTP or security verification.
// ======================================================

async function resetPassword(event) {

    event.preventDefault();

    const email = getValue("reset-email");

    const password =
        document.getElementById("reset-password").value;

    const confirmPassword =
        document.getElementById("reset-confirm-password").value;

    const resetToken =
        sessionStorage.getItem("reset_token");

    if (!resetToken) {

        showMessage(
            "Please verify your identity before resetting your password."
        );

        return;
    }

    const passwordError = validatePassword(password);

    if (passwordError) {
        showMessage(passwordError);
        return;
    }

    if (password !== confirmPassword) {
        showMessage("Passwords do not match.");
        return;
    }

    showMessage("Updating your password...");

    try {

        const data = await api(
            "/api/auth/reset-password",
            {
                reset_token: resetToken,
                new_password: password,
                confirm_password: confirmPassword
            }
        );

        sessionStorage.removeItem("reset_token");

        const resetForm =
            document.getElementById("reset-form");

        if (resetForm) {
            resetForm.reset();
        }

        showForm("login");

        setValue("login-email", email);

        showMessage(
            data.message ||
            "Password updated successfully. Please sign in.",
            true
        );

    } catch (error) {

        showMessage(error.message);
    }
}


// ======================================================
// CANCEL PASSWORD RECOVERY
// ======================================================

function cancelRecovery() {

    sessionStorage.removeItem("reset_token");

    otpAttempts = 0;
    otpResends = 0;

    setValue("verification-otp", "");
    setValue("forgot-email", "");

    setValue("recovery-security-answer", "");

    setValue("reset-password", "");
    setValue("reset-confirm-password", "");

    resetOTPAttempts();

    showForm("login");
}


// ======================================================
// LOAD USER DASHBOARD
// GET /api/auth/me
// Backend returns { username, email } directly.
// ======================================================


// ======================================================
// ROLE-BASED DASHBOARD
// ======================================================



// ======================================================
// LOAD ROLE-BASED DASHBOARD
// ======================================================

async function loadDashboard() {

    if (!token) {

        throw new Error("Please sign in first.");
    }

    // Get authenticated user from backend.
    const data = await api(
        "/api/auth/me",
        null,
        true
    );

    if (!data.authenticated) {

        throw new Error("Authentication failed.");
    }

    const authForms =
        document.getElementById("auth-forms");

    const dashboard =
        document.getElementById("dashboard");

    const welcomeText =
        document.getElementById("welcome-text");

    if (!authForms || !dashboard || !welcomeText) {

        throw new Error(
            "Authentication or dashboard section is missing."
        );
    }

    // Display username.
    welcomeText.textContent =
        `Welcome, ${data.username}!`;

    // Display registered role.
    displayUserRole(data.role);

    // Get backend permissions.
    const permissions = Array.isArray(data.permissions)
        ? data.permissions
        : [];

    // Show only permitted modules.
    document.querySelectorAll(".dashboard-card").forEach(card => {

        const permission = card.dataset.permission;

        card.style.display =
            permissions.includes(permission)
                ? ""
                : "none";

    });

    // Display dashboard.
    authForms.classList.add("hidden");

    dashboard.classList.remove("hidden");

    console.log("Dashboard loaded successfully.");

    console.log("Logged-in role:", data.role);

    console.log("Allowed permissions:", permissions);
}




// ======================================================
// LOGOUT
// POST /api/auth/logout
// ======================================================

async function logout() {

    try {

        await api(
            "/api/auth/logout",
            {},
            true
        );

    } catch (error) {

        // Clear local session even if logout API fails.
    }

    token = null;

    // Session cookie is cleared by the main application logout route.

    sessionStorage.removeItem("reset_token");

    otpResends = 0;
    otpAttempts = 0;

    const dashboard =
        document.getElementById("dashboard");

    const authForms =
        document.getElementById("auth-forms");

    if (dashboard) {
        dashboard.classList.add("hidden");
    }

    if (authForms) {
        authForms.classList.remove("hidden");
    }

    const loginForm =
        document.getElementById("login-form");

    const signupForm =
        document.getElementById("signup-form");

    if (loginForm) {
        loginForm.reset();
    }

    if (signupForm) {
        signupForm.reset();
    }

    showForm("login");

    showMessage("You have signed out.", true);
}


// ======================================================
// PAGE INITIALIZATION
// ======================================================

// ======================================================
// PAGE INITIALIZATION
// ======================================================

document.addEventListener("DOMContentLoaded", () => { showForm("login"); });