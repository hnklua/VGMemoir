const favoritesStorageKey = "vgmemoir-favorites";
const registeredGames = new Map();

function getFavoriteGameId(game) {
    return game?.id ?? game?.gameId ?? "";
}

function readFavorites() {
    try {
        const saved = JSON.parse(localStorage.getItem(favoritesStorageKey) || "[]");
        return Array.isArray(saved) ? saved : [];
    } catch {
        return [];
    }
}

function escapeFavoriteHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        "\"": "&quot;",
        "'": "&#39;"
    })[character]);
}

function renderFavoriteButton(game) {
    const id = String(getFavoriteGameId(game));
    if (!id) return "";

    registeredGames.set(id, game);
    const saved = readFavorites().some((favorite) => String(getFavoriteGameId(favorite)) === id);

    return `<button class="btn btn-sm btn-outline-primary favorite-toggle" type="button" data-favorite-toggle="${escapeFavoriteHTML(id)}" aria-pressed="${saved}">${saved ? "♥ Saved" : "♡ Favorite"}</button>`;
}

function refreshFavoriteButtons() {
    document.querySelectorAll("[data-favorite-toggle]").forEach((button) => {
        const saved = readFavorites().some((game) => String(getFavoriteGameId(game)) === button.dataset.favoriteToggle);
        button.textContent = saved ? "♥ Saved" : "♡ Favorite";
        button.setAttribute("aria-pressed", String(saved));
    });
}

document.addEventListener("click", (event) => {
    if (!(event.target instanceof Element)) return;

    const button = event.target.closest("[data-favorite-toggle]");
    if (!button) return;

    const id = button.dataset.favoriteToggle;
    const favorites = readFavorites();
    const existingIndex = favorites.findIndex((game) => String(getFavoriteGameId(game)) === id);

    if (existingIndex >= 0) {
        favorites.splice(existingIndex, 1);
    } else if (registeredGames.has(id)) {
        favorites.push(registeredGames.get(id));
    }

    try {
        localStorage.setItem(favoritesStorageKey, JSON.stringify(favorites));
    } catch {
        return;
    }

    refreshFavoriteButtons();
    window.dispatchEvent(new Event("vgmemoir:favorites-changed"));
});

window.addEventListener("storage", refreshFavoriteButtons);

window.VGMemoirFavorites = {
    getAll: readFavorites,
    getId: getFavoriteGameId,
    isFavorite(id) {
        return readFavorites().some((game) => String(getFavoriteGameId(game)) === String(id));
    },
    button: renderFavoriteButton
};