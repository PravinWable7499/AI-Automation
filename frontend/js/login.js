
const API_URL = "http://127.0.0.1:8000";

const loginForm = document.getElementById("loginForm");

loginForm.addEventListener("submit", async function(event) {

    event.preventDefault();

    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;

    const loginBtn = document.getElementById("loginBtn");
    const errorMessage = document.getElementById("errorMessage");

    errorMessage.textContent = "";
    loginBtn.disabled = true;
    loginBtn.textContent = "Signing in...";

    try {

        const response = await fetch(`${API_URL}/auth/login`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                username: username,
                password: password
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || result.message || "Login failed"
            );
        }

        const authData = result.data;

        if (!authData || !authData.access_token) {
            throw new Error("Access token not received");
        }

        sessionStorage.setItem(
            "access_token",
            authData.access_token
        );

        sessionStorage.setItem(
            "user",
            JSON.stringify(authData)
        );

        window.location.href = "dashboard.html";

    } catch (error) {

        errorMessage.textContent = error.message;

    } finally {

        loginBtn.disabled = false;
        loginBtn.textContent = "Sign In";

    }

});