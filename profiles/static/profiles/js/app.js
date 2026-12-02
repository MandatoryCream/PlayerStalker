(() => {
    const form = document.querySelector("#search-form");
    const queryInput = document.querySelector("#profile-query");
    const searchButton = document.querySelector("#search-button");
    const statusPanel = document.querySelector("#request-status");
    const statusText = document.querySelector("#request-status-text");
    const errorPanel = document.querySelector("#error-panel");
    const errorMessage = document.querySelector("#error-message");
    const retryButton = document.querySelector("#retry-button");
    const profilePanel = document.querySelector("#profile-panel");
    const detailsPanel = document.querySelector("#details-panel");
    const detailsButton = document.querySelector("#details-button");
    const profileAvatar = document.querySelector("#profile-avatar");
    const avatarFallback = document.querySelector("#avatar-fallback");

    if (!form) {
        return;
    }

    let activeProfile = null;
    let lastQuery = "";
    let retryAction = null;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const numberFormat = new Intl.NumberFormat("es", {
        maximumFractionDigits: 1,
    });

    function scrollTo(element, block = "nearest") {
        element.scrollIntoView({
            behavior: reduceMotion ? "auto" : "smooth",
            block,
        });
    }

    function setStatus(message = "") {
        statusText.textContent = message;
        statusPanel.hidden = !message;
    }

    function hideError() {
        errorPanel.hidden = true;
        errorMessage.textContent = "";
        retryButton.hidden = true;
        retryAction = null;
    }

    function showError(message, retry) {
        setStatus();
        errorMessage.textContent = message;
        retryAction = retry || null;
        retryButton.hidden = !retryAction;
        errorPanel.hidden = false;
        scrollTo(errorPanel);
    }

    function userMessage(status, payload) {
        const code = payload?.error?.code;
        if (code === "profile_not_found" || status === 404) {
            return "No encontramos ese perfil. Revisa el identificador e inténtalo de nuevo.";
        }
        if (code === "external_service_timeout" || status === 504) {
            return "El servicio está tardando en responder. Puedes volver a intentarlo.";
        }
        if (code === "external_service_error" || status === 502) {
            return "No pudimos conectar con el servicio de Steam o PlayerDB. Inténtalo más tarde.";
        }
        if (code === "validation_error" || status === 400) {
            return "El identificador no tiene un formato válido. Comprueba el dato e inténtalo otra vez.";
        }
        return "Ocurrió un problema al consultar los datos. Inténtalo nuevamente.";
    }

    async function fetchJson(url) {
        let response;
        try {
            response = await fetch(url, {
                headers: { Accept: "application/json" },
            });
        } catch {
            throw new Error("No pudimos conectar con PlayerStalker. Revisa tu conexión e inténtalo de nuevo.");
        }

        let payload;
        try {
            payload = await response.json();
        } catch {
            throw new Error("El servicio devolvió una respuesta que no pudimos leer.");
        }

        if (!response.ok) {
            throw new Error(userMessage(response.status, payload));
        }
        return payload;
    }

    function setBusy(button, busy, busyText, defaultText) {
        button.disabled = busy;
        const label = button.querySelector(".button-label");
        if (label) {
            label.textContent = busy ? busyText : defaultText;
        }
    }

    function safeHttpsUrl(value, allowedHost) {
        if (!value) {
            return null;
        }
        try {
            const parsed = new URL(value);
            if (parsed.protocol !== "https:") {
                return null;
            }
            if (allowedHost && parsed.hostname !== allowedHost) {
                return null;
            }
            return parsed.href;
        } catch {
            return null;
        }
    }

    function showAvatar(profile) {
        const imageUrl = safeHttpsUrl(profile.avatar);
        if (!imageUrl) {
            profileAvatar.hidden = true;
            profileAvatar.removeAttribute("src");
            avatarFallback.hidden = false;
            return;
        }

        profileAvatar.alt = `Avatar de ${profile.username}`;
        profileAvatar.onload = () => {
            profileAvatar.hidden = false;
            avatarFallback.hidden = true;
        };
        profileAvatar.onerror = () => {
            profileAvatar.hidden = true;
            avatarFallback.hidden = false;
        };
        profileAvatar.src = imageUrl;
    }

    function formatDate(timestamp) {
        if (timestamp === null || timestamp === undefined) {
            return "No disponible";
        }
        const date = new Date(Number(timestamp) * 1000);
        if (Number.isNaN(date.getTime())) {
            return "No disponible";
        }
        return new Intl.DateTimeFormat("es", {
            year: "numeric",
            month: "short",
            day: "numeric",
            timeZone: "UTC",
        }).format(date);
    }

    function renderProfile(profile) {
        document.querySelector("#profile-name").textContent = profile.username || "Perfil de Steam";
        document.querySelector("#profile-steam64").textContent = profile.steam64id;
        document.querySelector("#profile-steam2").textContent = profile.steam2id || "No disponible";
        document.querySelector("#profile-steam3").textContent = profile.steam3id || "No disponible";
        document.querySelector("#profile-created-at").textContent = formatDate(profile.created_at);

        const visibility = document.querySelector("#profile-visibility");
        if (profile.is_public === true) {
            visibility.textContent = "Perfil público";
            visibility.dataset.state = "public";
        } else if (profile.is_public === false) {
            visibility.textContent = "Perfil privado";
            visibility.dataset.state = "private";
        } else {
            visibility.textContent = "Visibilidad desconocida";
            visibility.dataset.state = "unknown";
        }

        const profileLink = document.querySelector("#profile-link");
        const safeProfileUrl = safeHttpsUrl(
            profile.profile_url,
            "steamcommunity.com",
        );
        if (safeProfileUrl) {
            profileLink.href = safeProfileUrl;
            profileLink.hidden = false;
        } else {
            profileLink.removeAttribute("href");
            profileLink.hidden = true;
        }

        showAvatar(profile);
        profilePanel.hidden = false;
        detailsPanel.hidden = true;
        setBusy(detailsButton, false, "Cargando...", "Cargar estadísticas");
    }

    function formatHours(value) {
        const hours = Number(value);
        return Number.isFinite(hours) ? `${numberFormat.format(hours)} h` : "—";
    }

    function renderGameList(target, games, emptyMessage, recent = false) {
        target.replaceChildren();
        if (!Array.isArray(games) || games.length === 0) {
            const empty = document.createElement("p");
            empty.className = "empty-games";
            empty.textContent = emptyMessage;
            target.append(empty);
            return;
        }

        for (const game of games) {
            const item = document.createElement("article");
            item.className = "game-item";

            const icon = document.createElement("span");
            icon.className = "game-icon";
            icon.setAttribute("aria-hidden", "true");
            icon.textContent = "PS";

            const iconUrl = safeHttpsUrl(game.icon_url);
            if (iconUrl) {
                const image = document.createElement("img");
                image.src = iconUrl;
                image.alt = "";
                image.loading = "lazy";
                image.onerror = () => image.remove();
                icon.replaceChildren(image);
            }

            const copy = document.createElement("div");
            copy.className = "game-copy";
            const name = document.createElement("strong");
            name.textContent = game.name || `Juego ${game.appid}`;
            const appId = document.createElement("span");
            appId.textContent = `App ${game.appid}`;
            copy.append(name, appId);

            const time = document.createElement("span");
            time.className = "game-time";
            time.textContent = formatHours(
                recent ? game.playtime_2weeks_hours : game.playtime_hours,
            );
            item.append(icon, copy, time);
            target.append(item);
        }
    }

    function renderDetails(details) {
        document.querySelector("#stat-level").textContent =
            details.steam_level === null ? "—" : numberFormat.format(details.steam_level);

        const gamesValue = document.querySelector("#stat-games");
        gamesValue.textContent = details.games_private
            ? "Privada"
            : numberFormat.format(details.total_games);
        gamesValue.classList.toggle("stat-value--small", Boolean(details.games_private));
        document.querySelector("#stat-hours").textContent = formatHours(
            details.total_playtime_hours,
        );

        const hasBan = Boolean(
            details.bans.community_banned ||
            details.bans.vac_banned ||
            details.bans.number_of_vac_bans > 0 ||
            details.bans.economy_ban?.toLowerCase() !== "none",
        );
        const banStatus = document.querySelector("#stat-ban-status");
        banStatus.textContent = hasBan ? "Revisar" : "Sin sanciones";
        banStatus.dataset.state = hasBan ? "flagged" : "clear";
        document.querySelector("#stat-ban-caption").textContent = hasBan
            ? `${details.bans.number_of_vac_bans} sanciones VAC registradas`
            : "sin sanciones reportadas";

        const privateNotice = document.querySelector("#private-library-notice");
        privateNotice.hidden = !details.games_private;
        renderGameList(
            document.querySelector("#top-games"),
            details.top_games,
            details.games_private
                ? "No se puede mostrar la biblioteca de esta cuenta."
                : "No hay juegos de biblioteca disponibles.",
        );
        renderGameList(
            document.querySelector("#recent-games"),
            details.recent_games,
            "No hay juegos recientes disponibles.",
            true,
        );
        detailsPanel.hidden = false;
        scrollTo(detailsPanel, "start");
    }

    async function loadProfile(query) {
        lastQuery = query;
        activeProfile = null;
        hideError();
        profilePanel.hidden = true;
        detailsPanel.hidden = true;
        setStatus("Resolviendo la identidad del perfil…");
        setBusy(searchButton, true, "Buscando…", "Buscar perfil");

        try {
            const profile = await fetchJson(
                `/api/steam/profile/${encodeURIComponent(query)}/`,
            );
            activeProfile = profile;
            renderProfile(profile);
            setStatus();
            scrollTo(profilePanel, "start");
        } catch (error) {
            showError(error.message, () => loadProfile(lastQuery));
        } finally {
            setBusy(searchButton, false, "Buscando…", "Buscar perfil");
        }
    }

    async function loadDetails() {
        if (!activeProfile?.steam64id) {
            return;
        }

        const steam64id = activeProfile.steam64id;
        hideError();
        setStatus("Consultando las estadísticas disponibles en Steam…");
        setBusy(detailsButton, true, "Consultando…", "Cargar estadísticas");

        try {
            const details = await fetchJson(
                `/api/steam/profile/${encodeURIComponent(steam64id)}/details/`,
            );
            renderDetails(details);
            setStatus();
        } catch (error) {
            showError(error.message, loadDetails);
        } finally {
            setBusy(detailsButton, false, "Consultando…", "Cargar estadísticas");
        }
    }

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        const query = queryInput.value.trim();
        if (!query) {
            queryInput.focus();
            showError("Escribe un nombre, URL o identificador de Steam para comenzar.");
            return;
        }
        loadProfile(query);
    });

    detailsButton.addEventListener("click", loadDetails);
    retryButton.addEventListener("click", () => {
        if (retryAction) {
            retryAction();
        }
    });

    document.querySelectorAll("[data-query]").forEach((button) => {
        button.addEventListener("click", () => {
            queryInput.value = button.dataset.query || "";
            queryInput.focus();
        });
    });
})();
