let games = Array.isArray(window.VGMemoirGames) ? window.VGMemoirGames : [];
let catalogLoaded = Array.isArray(window.VGMemoirGames);

const searchInput = document.querySelector("#game-search");
searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
        event.preventDefault();
        window.location.href = `/search.html?q=${encodeURIComponent(searchInput.value.trim())}`;
    }
});

const platformFilter = document.querySelector("#platform-filter");
const genreFilter = document.querySelector("#genre-filter");
const statusFilter = document.querySelector("#status-filter");
const dateFilter = document.querySelector("#date-filter");
const sortSelect = document.querySelector("#sort-games");
const clearButton = document.querySelector("#clear-filters");
const gameList = document.querySelector("#game-list");
const resultCount = document.querySelector("#result-count");

function getGameConsoles(game) {
    const consoles = game.consoles || game.platforms || game.platform || [];
    return (Array.isArray(consoles) ? consoles : [consoles])
        .filter(Boolean)
        .map(String);
}

function getReleaseYear(game) {
    return game.releaseYear ?? game.year ?? "";
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        "\"": "&quot;",
        "'": "&#39;"
    })[character]);
}

function uniqueValues(values) {
    return [...new Set(values.filter(Boolean).map(String))]
        .sort((a, b) => a.localeCompare(b));
}

function updateSelectOptions(select, defaultLabel, values) {
    const selectedValue = select.value;
    const options = uniqueValues(values).map((value) => new Option(value, value));
    select.replaceChildren(new Option(defaultLabel, ""), ...options);

    if (uniqueValues(values).includes(selectedValue)) {
        select.value = selectedValue;
    }
}

function populateHomeFilters() {
    updateSelectOptions(platformFilter, "All platforms", games.flatMap(getGameConsoles));
    updateSelectOptions(genreFilter, "All genres", games.map((game) => game.genre));
    updateSelectOptions(statusFilter, "All statuses", games.map((game) => game.status));
}

function renderGames() {
    const query = searchInput.value.trim().toLowerCase();
    const selectedPlatform = platformFilter.value;
    const selectedGenre = genreFilter.value;
    const selectedStatus = statusFilter.value;
    const addedSince = dateFilter.value;

    const filteredGames = games.filter((game) => {
        const platforms = getGameConsoles(game);
        const searchableText = [
            game.title,
            game.genre,
            game.status,
            getReleaseYear(game),
            ...platforms
        ].join(" ").toLowerCase();

        return (!query || searchableText.includes(query))
            && (!selectedPlatform || platforms.includes(selectedPlatform))
            && (!selectedGenre || game.genre === selectedGenre)
            && (!selectedStatus || game.status === selectedStatus)
            && (!addedSince || (game.added && game.added >= addedSince));
    });

    if (sortSelect.value === "title") {
        filteredGames.sort((a, b) => String(a.title || "").localeCompare(String(b.title || "")));
    } else if (sortSelect.value === "rating") {
        filteredGames.sort((a, b) => Number(b.rating || 0) - Number(a.rating || 0));
    } else {
        filteredGames.sort((a, b) => String(b.added || "").localeCompare(String(a.added || "")));
    }

    resultCount.textContent = catalogLoaded
        ? `${filteredGames.length} ${filteredGames.length === 1 ? "game" : "games"}`
        : "";

    if (!catalogLoaded) {
        gameList.innerHTML = '<div class="col-12"><div class="empty-state p-5 text-center"><h3 class="h5 text-dark">Your catalog is ready to connect</h3><p class="mb-0">Games will appear here when your catalog data is provided.</p></div></div>';
        return;
    }

    if (filteredGames.length === 0) {
        gameList.innerHTML = '<div class="col-12"><div class="empty-state p-5 text-center"><h3 class="h5 text-dark">No games found</h3><p class="mb-0">Try changing your search or filters.</p></div></div>';
        return;
    }

    gameList.innerHTML = filteredGames.map((game) => {
        const consoles = getGameConsoles(game);
        const details = [game.genre, getReleaseYear(game)].filter(Boolean).map(escapeHTML).join(" · ");
        const status = game.status ? `<span class="status-badge text-nowrap">${escapeHTML(game.status)}</span>` : "";
        const rating = Number.isFinite(Number(game.rating)) && game.rating !== undefined && game.rating !== ""
            ? `<span aria-label="${escapeHTML(game.rating)} rating">★ ${escapeHTML(game.rating)}</span>`
            : "";
        const added = game.added ? `<span>Added ${escapeHTML(game.added)}</span>` : "";

        return `
            <div class="col-12 col-sm-6 col-lg-4">
                <article class="game-card">
                    <div class="game-card-body">
                        <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                            <h3 class="game-title mb-0">${escapeHTML(game.title || "")}</h3>
                            ${status}
                        </div>
                        <p class="game-meta mb-2">${escapeHTML(consoles.join(", "))}</p>
                        ${details ? `<p class="game-meta mb-3">${details}</p>` : ""}
                        <div class="d-flex justify-content-between align-items-center game-meta">
                            ${added}
                            ${rating}
                        </div>
                    </div>
                </article>
            </div>
        `;
    }).join("");
}

[searchInput, platformFilter, genreFilter, statusFilter, dateFilter, sortSelect].forEach((control) => {
    control.addEventListener(control === searchInput ? "input" : "change", renderGames);
});

clearButton.addEventListener("click", () => {
    searchInput.value = "";
    platformFilter.value = "";
    genreFilter.value = "";
    statusFilter.value = "";
    dateFilter.value = "";
    sortSelect.value = "recent";
    renderGames();
});

window.setVGMemoirGames = function (records) {
    games = Array.isArray(records) ? records : [];
    catalogLoaded = true;
    populateHomeFilters();
    renderGames();
};

window.addEventListener("vgmemoir:games-loaded", (event) => {
    window.setVGMemoirGames(event.detail);
});

populateHomeFilters();
renderGames();