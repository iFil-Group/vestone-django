(function () {
    "use strict";

    var root = document.querySelector("[data-media-library]");
    if (!root) {
        return;
    }

    var searchForm = root.querySelector("[data-media-search-form]");
    var search = root.querySelector("[data-media-search]");
    var empty = root.querySelector("[data-media-empty]");
    var cards = Array.prototype.slice.call(root.querySelectorAll("[data-media-card]"));

    function applySearch() {
        var query = search ? search.value.trim().toLowerCase() : "";
        var visible = 0;
        cards.forEach(function (card) {
            if (card.classList.contains("is-removed")) {
                return;
            }
            var haystack = (card.getAttribute("data-media-name") || "").toLowerCase();
            var match = !query || haystack.indexOf(query) !== -1;
            card.hidden = !match;
            card.classList.toggle("is-hidden", !match);
            if (match) {
                visible += 1;
            }
        });
        if (empty) {
            empty.hidden = visible > 0;
        }
    }

    if (searchForm) {
        searchForm.addEventListener("submit", function (event) {
            event.preventDefault();
            applySearch();
        });
    }

    if (search) {
        search.addEventListener("input", applySearch);
        search.addEventListener("search", applySearch);
        search.addEventListener("keydown", function (event) {
            if (event.key === "Enter") {
                event.preventDefault();
                applySearch();
            }
        });
    }

    applySearch();

    root.querySelectorAll("[data-media-delete]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            if (!window.confirm("Usunąć ten plik z serwera?")) {
                return;
            }
            var body = new FormData(form);
            fetch(form.action || window.location.href, {
                method: "POST",
                body: body,
                headers: { "X-Requested-With": "XMLHttpRequest" },
                credentials: "same-origin",
            })
                .then(function (response) {
                    if (!response.ok) {
                        throw new Error("delete failed");
                    }
                    var card = form.closest("[data-media-card]");
                    if (card) {
                        card.classList.add("is-removed", "is-hidden");
                        card.hidden = true;
                    }
                    applySearch();
                })
                .catch(function () {
                    window.alert("Nie udało się usunąć pliku. Odśwież stronę i spróbuj ponownie.");
                });
        });
    });
})();
