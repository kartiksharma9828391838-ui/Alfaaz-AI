const loginTabBtn = document.querySelector("#loginTabBtn");
const signupTabBtn = document.querySelector("#signupTabBtn");
const loginForm = document.querySelector("#loginForm");
const signupForm = document.querySelector("#signupForm");
const loginError = document.querySelector("#loginError");
const signupError = document.querySelector("#signupError");

function showLoginTab() {
  loginTabBtn.classList.add("active");
  signupTabBtn.classList.remove("active");
  loginTabBtn.setAttribute("aria-selected", "true");
  signupTabBtn.setAttribute("aria-selected", "false");
  loginForm.classList.remove("hidden");
  signupForm.classList.add("hidden");
}

function showSignupTab() {
  signupTabBtn.classList.add("active");
  loginTabBtn.classList.remove("active");
  signupTabBtn.setAttribute("aria-selected", "true");
  loginTabBtn.setAttribute("aria-selected", "false");
  signupForm.classList.remove("hidden");
  loginForm.classList.add("hidden");
}

loginTabBtn.addEventListener("click", showLoginTab);
signupTabBtn.addEventListener("click", showSignupTab);

function setFormLoading(form, isLoading) {
  const button = form.querySelector(".primary-button");
  button.disabled = isLoading;
  button.classList.toggle("loading", isLoading);
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";
  setFormLoading(loginForm, true);

  try {
    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.querySelector("#loginUsername").value.trim(),
        password: document.querySelector("#loginPassword").value,
      }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || "Invalid username or password.");
    }
    window.location.href = "/";
  } catch (error) {
    loginError.textContent = error.message || "Something went wrong. Please try again.";
  } finally {
    setFormLoading(loginForm, false);
  }
});

signupForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  signupError.textContent = "";
  setFormLoading(signupForm, true);

  try {
    const response = await fetch("/api/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.querySelector("#signupUsername").value.trim(),
        password: document.querySelector("#signupPassword").value,
        contact: document.querySelector("#signupContact").value.trim(),
      }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || "Could not create profile.");
    }
    window.location.href = "/";
  } catch (error) {
    signupError.textContent = error.message || "Something went wrong. Please try again.";
  } finally {
    setFormLoading(signupForm, false);
  }
});
