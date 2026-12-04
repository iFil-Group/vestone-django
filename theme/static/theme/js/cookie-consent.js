(function () {
    "use strict";

    var STORAGE_KEY = "vestone_cookie_consent";
    var COOKIE_NAME = "vestone_cookie_consent";
    var bar = document.querySelector("[data-cookie-bar]");
    if (!bar) {
        return;
    }

    function hasConsent() {
        try {
            if (window.localStorage.getItem(STORAGE_KEY) === "1") {
                return true;
            }
        } catch (error) {
            /* ignore */
        }
        return document.cookie.split("; ").indexOf(COOKIE_NAME + "=1") !== -1;
    }

    function saveConsent() {
        try {
            window.localStorage.setItem(STORAGE_KEY, "1");
        } catch (error) {
            /* ignore */
        }
        document.cookie = COOKIE_NAME + "=1; Max-Age=31536000; Path=/; SameSite=Lax";
        document.dispatchEvent(new CustomEvent("vestone:cookie-consent"));
    }

    if (hasConsent()) {
        return;
    }

    bar.hidden = false;
    var accept = bar.querySelector("[data-cookie-accept]");
    if (!accept) {
        return;
    }
    accept.addEventListener("click", function () {
        saveConsent();
        bar.hidden = true;
    });
})();
