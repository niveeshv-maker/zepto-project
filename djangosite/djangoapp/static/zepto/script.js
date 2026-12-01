// Welcome Message
console.log("Welcome to Zepto Grocery Delivery System");

// Show / Hide Offer

const offerButton = document.getElementById("offerButton");
const offerText = document.getElementById("offerText");

if (offerButton) {

    offerButton.addEventListener("click", function () {

        if (offerText.style.display === "none") {

            offerText.style.display = "block";
            offerButton.textContent = "Hide Offer";

        } else {

            offerText.style.display = "none";
            offerButton.textContent = "Show Offer";
        }
    });
}

// Product Search

const searchInput = document.getElementById("searchInput");

if (searchInput) {

    searchInput.addEventListener("keyup", function () {

        let filter = this.value.toLowerCase();

        let rows = document.querySelectorAll("table tr");

        for (let i = 1; i < rows.length; i++) {

            let product =
                rows[i].cells[0].textContent.toLowerCase();

            rows[i].style.display =
                product.includes(filter)
                ? ""
                : "none";
        }
    });
}

// Character Counter

const comments =
    document.getElementById("comments");

const charCount =
    document.getElementById("charCount");

if (comments) {

    comments.addEventListener("input", function () {

        charCount.textContent =
            "Characters: " + comments.value.length;
    });
}

// Form Validation (if it passes, the form is submitted to Django and saved in MySQL)

const feedbackForm = document.getElementById("feedback-form");

if (feedbackForm) {
    feedbackForm.addEventListener("submit", function (e) {
        const name = document.getElementById("name").value.trim();
        const email = document.getElementById("email").value.trim();

        if (name === "" || email === "") {
            e.preventDefault();
            alert("Please fill all fields.");
            return;
        }

        if (!email.includes("@")) {
            e.preventDefault();
            alert("Enter a valid email.");
        }
    });
}

// ---------- Cart + live tracking (fetch API) ----------
const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;

async function postJSON(url, data = {}) {
    const response = await fetch(url, {
        method: "POST",
        headers: {
            "X-CSRFToken": csrfToken,
            "X-Requested-With": "XMLHttpRequest",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        body: new URLSearchParams(data),
    });
    return response.json();
}

function showToast(text, isError = false) {
    const toast = document.createElement("div");
    toast.className = "toast" + (isError ? " error" : "");
    toast.textContent = text;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 2500);
}

function updateCartCount(count) {
    const badge = document.getElementById("cartCount");
    if (badge) badge.textContent = count;
}

// Add to cart (products list + product detail)
document.addEventListener("click", async (e) => {
    const button = e.target.closest(".add-to-cart");
    if (!button) return;
    try {
        const data = await postJSON(button.dataset.url);
        if (data.ok) {
            updateCartCount(data.cart_count);
            showToast(data.message);
        } else {
            showToast(data.message, true);
        }
    } catch (err) {
        showToast("Could not add to cart.", true);
    }
});

// Cart page: change quantity or remove
async function updateCartRow(url, quantity, row) {
    try {
        const data = await postJSON(url, { quantity });
        if (!data.ok) { showToast(data.message, true); return; }
        updateCartCount(data.cart_count);
        document.getElementById("cartTotal").textContent = data.cart_total;
        if (data.quantity === 0) {
            row.remove();
            if (!document.querySelector("[data-row]")) location.reload();
        } else {
            row.querySelector(".qty-input").value = data.quantity;
            row.querySelector(".line-total").textContent = data.line_total;
        }
    } catch (err) {
        showToast("Could not update cart.", true);
    }
}

document.addEventListener("change", (e) => {
    if (e.target.classList.contains("qty-input")) {
        const input = e.target;
        updateCartRow(input.dataset.url, input.value, input.closest("[data-row]"));
    }
});

document.addEventListener("click", (e) => {
    const button = e.target.closest(".remove-item");
    if (button) updateCartRow(button.dataset.url, 0, button.closest("[data-row]"));
});

// Order page: poll status every 10 seconds
const tracker = document.getElementById("tracker");
if (tracker) {
    const poll = async () => {
        try {
            const res = await fetch(tracker.dataset.url);
            const data = await res.json();
            document.getElementById("orderStatus").textContent = data.label;
            tracker.innerHTML = data.steps
                .map(s => `<li class="${s.done ? "done" : ""}">${s.label}</li>`)
                .join("");
            if (data.final) clearInterval(timer);
        } catch (err) { /* ignore, try again next time */ }
    };
    const timer = setInterval(poll, 10000);
}
