document.querySelectorAll(".field__repeat").forEach((btn) => {
    btn.addEventListener("click", () => {
        const targetId = btn.dataset.target;
        const value = btn.dataset.value;
        const input = document.getElementById(targetId);
        if (input) {
            input.value = value;
            input.focus();
        }
    });
});
