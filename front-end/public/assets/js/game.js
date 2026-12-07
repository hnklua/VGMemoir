const apiBase = window.VGMemoirApiBase || "/api";
const gameId = new URLSearchParams(window.location.search).get("id");
const detailStatus = document.querySelector("#game-detail-status");
const detailContainer = document.querySelector("#game-detail");

function escapeDetail(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        "\"": "&quot;",
        "'": "&#39;"
    })[character]);
}

function getGameConsoles(game) {
    const value = game.consoles || game.platforms || game.platform || [];
    return (Array.isArray(value) ? value : [value]).filter(Boolean);
}

function detailRow(label, value) {
    if (!value || (Array.isArray(value) && value.length === 0)) return "";
    const text = Array.isArray(value) ? value.join(", ") : value;
    return `<div class="detail-row"><dt>${escapeDetail(label)}</dt><dd>${escapeDetail(text)}</dd></div>`;
}

function renderGameDetails(game) {
    const year = game.releaseYear ?? game.year ?? "";
    const details = [
        detailRow("Release year", year),
        detailRow("Genre", game.genre),
        detailRow("Available on", getGameConsoles(game)),
        detailRow("Developer", game.developer),
        detailRow("Publisher", game.publisher),
        detailRow("Release date", game.releaseDate),
        detailRow("Game modes", game.modes || game.gameModes)
    ].filter(Boolean).join("");

    detailContainer.innerHTML = `
        <div class="p-4 p-md-5">
            <div class="d-flex flex-column flex-sm-row justify-content-between gap-3 mb-4">
                <div>
                    <p class="eyebrow mb-2">GAME DETAILS</p>
                    <h1 class="display-6 fw-bold mb-0">${escapeDetail(game.title || "")}</h1>
                </div>
                ${window.VGMemoirFavorites.button(game)}
            </div>
            ${game.description ? `<p class="game-description mb-4">${escapeDetail(game.description)}</p>` : ""}
            ${details ? `<dl class="game-detail-list mb-0">${details}</dl>` : ""}
        </div>
    `;

    detailContainer.hidden = false;
    detailStatus.textContent = "";
}

async function loadGameDetails() {
    if (!gameId) {
        detailStatus.textContent = "No game was selected.";
        return;
    }

    try {
        const response = await fetch(`${apiBase}/games/${encodeURIComponent(gameId)}`);
        if (!response.ok) throw new Error(`Game details failed (${response.status})`);

        const payload = await response.json();
        renderGameDetails(payload.game || payload);
    } catch (error) {
        detailStatus.textContent = "Could not load game details. Check the game service and try again.";
    }
}

loadGameDetails();