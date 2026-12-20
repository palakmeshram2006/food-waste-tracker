// Barcode lookup + camera scanning for the "Add an item" form.
// Camera scanning uses the browser's built-in BarcodeDetector (Chrome / Edge).
// In other browsers, typing the barcode number still works.
(function () {
  const nameInput = document.getElementById("item-name");
  const codeInput = document.getElementById("barcode-input");
  const lookupBtn = document.getElementById("lookup-btn");
  const scanBtn = document.getElementById("scan-btn");
  const video = document.getElementById("scan-video");
  const msg = document.getElementById("scan-msg");
  if (!nameInput || !codeInput) return;

  let stream = null;
  let timer = null;

  function say(text, isError) {
    msg.textContent = text;
    msg.className = "hint" + (isError ? " err" : "");
  }

  async function lookup(code) {
    code = (code || "").trim();
    if (!/^\d{8,14}$/.test(code)) {
      say("Enter the 8-14 digits printed under the barcode.", true);
      return;
    }
    say("Looking up " + code + "...");
    try {
      const res = await fetch("/api/barcode/" + encodeURIComponent(code));
      const data = await res.json();
      if (!res.ok) {
        say(data.error || "Lookup failed.", true);
        return;
      }
      nameInput.value = data.name;
      say('Found: "' + data.name + '". Shorter names like "milk" match recipes better, so edit it if you like.');
      const expiry = document.querySelector('input[name="expiry"]');
      if (expiry) expiry.focus();
    } catch (err) {
      say("Couldn't reach the server.", true);
    }
  }

  function stopScan() {
    if (timer) clearInterval(timer);
    timer = null;
    if (stream) stream.getTracks().forEach((t) => t.stop());
    stream = null;
    video.hidden = true;
    scanBtn.textContent = "📷 Scan";
  }

  async function startScan() {
    if (!("BarcodeDetector" in window)) {
      say("This browser can't scan with the camera. Type the barcode number instead (Chrome or Edge can scan).", true);
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      say("Camera access isn't available here. Use http://127.0.0.1:5000 or type the number.", true);
      return;
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    } catch (err) {
      say("Camera permission was denied, or no camera was found.", true);
      return;
    }
    video.srcObject = stream;
    video.hidden = false;
    await video.play();
    scanBtn.textContent = "Stop";
    say("Point the camera at a barcode...");

    const detector = new BarcodeDetector({ formats: ["ean_13", "ean_8", "upc_a", "upc_e"] });
    timer = setInterval(async () => {
      try {
        const found = await detector.detect(video);
        if (found.length) {
          const value = found[0].rawValue;
          stopScan();
          codeInput.value = value;
          lookup(value);
        }
      } catch (err) {
        /* ignore frames that fail to decode */
      }
    }, 400);
  }

  lookupBtn.addEventListener("click", () => lookup(codeInput.value));
  codeInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      lookup(codeInput.value);
    }
  });
  scanBtn.addEventListener("click", () => (stream ? stopScan() : startScan()));
})();
