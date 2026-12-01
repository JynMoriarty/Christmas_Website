const copyCode = document.getElementById("copy-registration-code");

if (copyCode) {
    copyCode.addEventListener("click", async () => {
        const code = document.getElementById("registration-code");
        const status = document.getElementById("copy-registration-code-status");

        try {
            await navigator.clipboard.writeText(code.value);
            status.textContent = "Code copié.";
        } catch {
            code.focus();
            code.select();
            status.textContent = "Code sélectionné. Utilise le raccourci de copie de ton appareil.";
        }
    });
}
