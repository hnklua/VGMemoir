let searchGames = [];
let showingFavorites = false;

const resultsSearchForm = document.querySelector("#results-search-form");
const resultsSearchInput = document.querySelector("#results-search");
const searchResultsContainer = document.querySelector("#search-results");
const searchResultCount = document.querySelector("#search-result-count");

const apiBase = window.VGMemoirApiBase || "/api";

// get search query from homepage
const initialParams = new URLSearchParams(window.location.search);
resultsSearchInput.value = initialParams.get("q") || "";

const consoleFilter = document.querySelector("#console-filter");
const genreFilter = document.querySelector("#results-genre-filter");
const yearFilter = document.querySelector("#release-year-filter");
const clearFilters = document.querySelector("#clear-search-filters");

consoleFilter.value = initialParams.get("console") || "";
genreFilter.value = initialParams.get("genre") || "";
yearFilter.value = initialParams.get("year") || "";

const sortOrder = initialParams.get("sort") || "relevance";

resultsSearchInput.placeholder = "Search by game title...";

// prevent text from being interpreted as HTML
function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        "\"": "&quot;",
        "'": "&#39;"
    })[character]);
}

// create favorites button
const favoritesViewButton = document.createElement("button");
favoritesViewButton.className = "btn btn-sm btn-outline-primary";
favoritesViewButton.type = "button";
favoritesViewButton.textContent = "My favorites";

searchResultCount.parentElement.insertBefore(
    favoritesViewButton,
    searchResultCount
);

// display games
function renderSearchCards(games) {
    searchResultCount.textContent = `${games.length} games`;

    if (games.length === 0) {
        searchResultsContainer.innerHTML = `
            <div class="empty-state text-center">
                No games found.
            </div>
        `;
        return;
    }

    searchResultsContainer.innerHTML = games.map((game) => {
        return `
            <div class="col-12">
                <article class="search-result-card p-3 p-md-4">
                    <div class="d-flex flex-wrap flex-sm-nowrap gap-3">

                        ${game.coverURL ? `
                            <img
                                src="${escapeHTML(game.coverURL)}"
                                alt="${escapeHTML(game.title)}"
                                loading="lazy"
                                style="width: 110px;
                                       height: 150px;
                                       object-fit: cover;
                                       border-radius: 8px;"
                            >
                        ` : ""}

                        <div class="flex-grow-1">
                            <h3 class="game-title mb-2">
                                ${escapeHTML(game.title)}
                            </h3>

                            <p class="small fw-semibold text-secondary mb-1">
                                Available on
                            </p>

                            <p class="console-list mb-2">
                                ${escapeHTML(game.consoles.join(", "))}
                            </p>

                            <p class="small text-secondary">
                                ${escapeHTML(game.genre)}
                            </p>

                            <p class="small mb-1">
                                Critic score:
                                ${game.criticalReception > 0
                                    ? Math.round(game.criticalReception) + "/100"
                                    : "N/A"}
                            </p>

                            <p class="small mb-1">
                                Community score:
                                ${game.CommunityUserReviews > 0
                                    ? Math.round(game.CommunityUserReviews) + "/100"
                                    : "N/A"}
                            </p>
                        </div>

                        <div class="d-flex flex-column align-items-sm-end gap-3">
                            <span class="release-year">
                                ${game.releaseYear
                                    ? "Released " + escapeHTML(game.releaseYear)
                                    : "Unknown year"}
                            </span>

                            ${window.VGMemoirFavorites.button(game)}
                        </div>

                    </div>
                </article>
            </div>
        `;
    }).join("");
}

function applyFilters() {
    if (showingFavorites) {
        return;
    }
    let filteredGames = [...searchGames];

    if (consoleFilter.value !== "") {
        filteredGames = filteredGames.filter((game) =>
            game.consoles.some((consoleName) =>
                consoleName === consoleFilter.value ||
                (consoleFilter.value === "PC" &&
                 consoleName === "PC (Microsoft Windows)")
            )
        );
    }

    if (genreFilter.value !== "") {
        filteredGames = filteredGames.filter((game) =>
            game.genre.split(",").map((genre) =>
                genre.trim()
            ).includes(genreFilter.value)
        );
    }

    if (yearFilter.value !== "") {
        filteredGames = filteredGames.filter((game) =>
            game.releaseYear === yearFilter.value
        );
    }

    if (sortOrder === "releaseYear") {
        filteredGames.sort((a, b) =>
            Number(b.releaseYear) - Number(a.releaseYear)
        );
    }

    if (sortOrder === "title") {
        filteredGames.sort((a, b) =>
            a.title.localeCompare(b.title)
        );
    }

    if (sortOrder === "rating") {
        filteredGames.sort((a, b) =>
            b.criticalReception - a.criticalReception
        );
    }

    renderSearchCards(filteredGames);
}

// request games from backend
async function loadSearchResults() {
    showingFavorites = false;
    favoritesViewButton.textContent = "My favorites";

    const params = new URLSearchParams();
    params.set("field", "title");
    params.set("q", resultsSearchInput.value.trim());
    params.set("limit", "10");

    params.set("console", consoleFilter.value);
    params.set("genre", genreFilter.value);
    params.set("year", yearFilter.value);
    params.set("sort", sortOrder);

    window.history.replaceState(
        null,
        "",
        `/search.html?${params.toString()}`
    );

    searchResultCount.textContent = "Searching...";
    searchResultsContainer.innerHTML = "";

    try {
        const response = await fetch(
            `${apiBase}/search?${params.toString()}`
        );

        if (!response.ok) {
            throw new Error("Search failed");
        }

        const payload = await response.json();

        searchGames = (payload.results || []).map((game) => ({
            ...game,
            id: game.gameID,
            consoles: (game.platforms || "").split(",").filter(Boolean),
            genre: (game.genres || "").split(",").join(", "),
            releaseYear: (game.ReleaseDate || "").slice(0, 4)
        }));

        applyFilters();

    } catch (error) {
        console.error(error);
        searchResultCount.textContent = "";
        searchResultsContainer.innerHTML = `
            <div class="empty-state text-center">
                Could not load results. Check the search service and try again.
            </div>
        `;
    }
}

// submit a new search
resultsSearchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    loadSearchResults();
});

// switch between favorites and search results
favoritesViewButton.addEventListener("click", () => {
    showingFavorites = !showingFavorites;

    favoritesViewButton.textContent = showingFavorites
        ? "Back to results"
        : "My favorites";

    if (showingFavorites) {
        renderSearchCards(window.VGMemoirFavorites.getAll());
    } else {
        applyFilters();
    }
});

// update favorites when a game is removed
window.addEventListener("vgmemoir:favorites-changed", () => {
    if (showingFavorites) {
        renderSearchCards(window.VGMemoirFavorites.getAll());
    }
});

consoleFilter.addEventListener("change", applyFilters);
genreFilter.addEventListener("change", applyFilters);
yearFilter.addEventListener("change", applyFilters);

clearFilters.addEventListener("click", () => {
    consoleFilter.value = "";
    genreFilter.value = "";
    yearFilter.value = "";

    applyFilters();
});

loadSearchResults();