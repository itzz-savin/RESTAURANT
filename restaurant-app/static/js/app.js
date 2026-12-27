document.addEventListener("DOMContentLoaded", () => {
  // Prevent accidental double submission of an order form.
  document.querySelectorAll(".order-form").forEach((form) => {
    form.addEventListener("submit", () => {
      const button = form.querySelector('button[type="submit"]');
      if (button) {
        button.disabled = true;
        button.textContent = "Submitting order…";
      }
    });
  });

  // Simple client-side quantity guard.
  document.querySelectorAll('input[name="quantity"]').forEach((input) => {
    input.addEventListener("change", () => {
      const value = Number(input.value);
      if (!Number.isInteger(value) || value < 1) input.value = "1";
      if (value > 20) input.value = "20";
    });
  });
});
