(() => {
  const form = document.querySelector("#payment-form");
  const result = document.querySelector("#payment-result");
  if (!form || !result) return;

  const orderId = `ORDER-${crypto.randomUUID().slice(0, 12).toUpperCase()}`;
  document.querySelector("#order-label").textContent = orderId;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    button.textContent = "Checking…";
    result.hidden = true;
    const values = new FormData(form);
    const payload = {
      card_number: String(values.get("card_number") || "").replace(/\s/g, ""),
      expiry_month: Number(values.get("expiry_month")),
      expiry_year: Number(values.get("expiry_year")),
      amount: String(values.get("amount") || ""),
      dynamic_cvv: String(values.get("dynamic_cvv") || ""),
      merchant_id: "LOCAL-MERCHANT",
      order_id: orderId,
    };
    try {
      const response = await fetch("/api/pay", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      result.className = `result ${data.approved ? "success" : "danger"}`;
      result.innerHTML = `<h2>${data.approved ? "Approved" : "Declined"}</h2><p>${data.message}</p><dl><div><dt>Reason code</dt><dd dir="ltr">${data.reason_code}</dd></div><div><dt>Reference</dt><dd dir="ltr">${data.reference_id || "—"}</dd></div></dl><button type="button" id="pay-again">Try again</button>`;
      result.hidden = false;
      document.querySelector("#payment-form-wrap").hidden = true;
      document.querySelector("#pay-again").addEventListener("click", () => {
        result.hidden = true;
        document.querySelector("#payment-form-wrap").hidden = false;
        form.querySelector("[name=dynamic_cvv]").value = "";
      });
    } catch (_) {
      result.className = "result danger";
      result.textContent = "Could not reach the local service.";
      result.hidden = false;
    } finally {
      button.disabled = false;
      button.textContent = "Submit demo payment";
    }
  });
})();
