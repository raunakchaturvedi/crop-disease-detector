const fileInput = document.getElementById("leafImage");
const uploadBox = document.getElementById("uploadBox");
const preview = document.getElementById("imagePreview");
const resultBox = document.getElementById("resultBox");

fileInput.addEventListener("change", () => {
  const file = fileInput.files && fileInput.files[0];
  if (!file) return;
  if (!file.type.startsWith("image/")) {
    alert("Please choose an image file.");
    fileInput.value = "";
    return;
  }
  preview.src = URL.createObjectURL(file);
  preview.style.display = "block";
  uploadBox.querySelector(".upload-symbol").style.display = "none";
  uploadBox.querySelector("strong").textContent = file.name;
  uploadBox.querySelector("small").textContent = "Photo selected — ready to scan";
  resultBox.classList.remove("show");
});

["dragenter", "dragover"].forEach(eventName => {
  uploadBox.addEventListener(eventName, event => {
    event.preventDefault();
    uploadBox.style.background = "#edf7ef";
  });
});
["dragleave", "drop"].forEach(eventName => {
  uploadBox.addEventListener(eventName, event => {
    event.preventDefault();
    uploadBox.style.background = "";
  });
});
uploadBox.addEventListener("drop", event => {
  const file = event.dataTransfer.files[0];
  if (!file || !file.type.startsWith("image/")) return;
  const transfer = new DataTransfer();
  transfer.items.add(file);
  fileInput.files = transfer.files;
  fileInput.dispatchEvent(new Event("change"));
});

document.getElementById("scanForm").addEventListener("submit", event => {
  event.preventDefault();
  const crop = document.getElementById("cropSelect").value;
  const file = fileInput.files[0];
  if (!crop) {
    resultBox.textContent = "Please select your crop first.";
    resultBox.classList.add("show");
    return;
  }
  if (!file) {
    resultBox.textContent = "Please upload a clear leaf photo first.";
    resultBox.classList.add("show");
    return;
  }
  // Frontend demo only: connect this form to your ML/backend API for real diagnosis.
  resultBox.innerHTML = `<strong>Photo ready for analysis</strong><br>Crop: ${crop}<br>Image: ${file.name}<br><small>This is a frontend demonstration. Connect your crop-disease model API to display a real diagnosis and treatment plan.</small>`;
  resultBox.classList.add("show");
});

document.getElementById("signInBtn").addEventListener("click", () => alert("Connect this button to your sign-in page."));
document.getElementById("registerBtn").addEventListener("click", () => alert("Connect this button to your registration page."));
document.getElementById("menuBtn").addEventListener("click", () => {
  const nav = document.querySelector(".desktop-nav");
  const visible = nav.style.display === "flex";
  nav.style.display = visible ? "none" : "flex";
  nav.style.position = "absolute";
  nav.style.top = "72px";
  nav.style.left = "0";
  nav.style.right = "0";
  nav.style.padding = "20px";
  nav.style.background = "#fff";
  nav.style.flexDirection = "column";
  nav.style.boxShadow = "0 12px 20px #173c2b12";
});
