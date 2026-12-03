(() => {
  const cvv = document.querySelector("#dynamic-cvv");
  if (!cvv) return;
  const refresh = async () => {
    try {
      const response = await fetch("/api/card", {cache: "no-store"});
      const card = await response.json();
      if (!card.activated) return;
      cvv.textContent = card.dynamic_cvv;
      document.querySelector("#seconds-remaining").textContent = card.seconds_remaining;
      const status = document.querySelector("#card-status");
      status.textContent = card.status;
      status.className = `status ${card.status}`;
      const stateMessage = document.querySelector("#card-state-message");
      if (card.status === "revoked") {
        stateMessage.textContent = "This card has been revoked by the issuer.";
        stateMessage.hidden = false;
      } else if (card.status === "locked") {
        stateMessage.textContent = "This card is temporarily locked.";
        stateMessage.hidden = false;
      } else {
        stateMessage.hidden = true;
      }
    } catch (_) {
      document.querySelector("#card-status").textContent = "offline";
    }
  };
  refresh();
  window.setInterval(refresh, 1000);
})();
