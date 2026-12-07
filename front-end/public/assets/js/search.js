let searchGames = [];
let showingFavorites = false;

let currentPage = 1;
let hasNextPage = false;
let loadingResults = false;
const resultsPerPage = 20;

const pagination = document.querySelector("#pagination");
const previousPageButton = document.querySelector("#previous-page");
const nextPageButton = document.querySelector("#next-page");
const pageNumber = document.querySelector("#page-number");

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

resultsSearchInput.placeholder = "Search games, consoles, or genres...";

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

// update pagination buttons
function updatePagination() {
    pageNumber.textContent = "Page " + currentPage;

    previousPageButton.disabled =
        loadingResults || currentPage === 1;

    nextPageButton.disabled =
        loadingResults || !hasNextPage;

    pagination.classList.toggle("d-none", showingFavorites);
}

// request games from backend
async function loadSearchResults() {
    showingFavorites = false;
    favoritesViewButton.textContent = "My favorites";
    loadingResults = true;
    hasNextPage = false;
    updatePagination();

    const params = new URLSearchParams();
    params.set("field", "all");
    params.set("q", resultsSearchInput.value.trim());
    params.set("limit", String(resultsPerPage));
    params.set("page", String(currentPage));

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

        if (!Array.isArray(payload.results)) {
            throw new Error("Invalid search results");
        }

        hasNextPage = payload.has_next === true;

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

    finally {
        loadingResults = false;
        updatePagination();
    }
}

// submit a new search
resultsSearchForm.addEventListener("submit", (event) => {
    event.preventDefault();

    if (loadingResults) {
        return;
    }

    currentPage = 1;
    loadSearchResults();
});

// go to previous page
previousPageButton.addEventListener("click", () => {
    if (currentPage > 1 && !loadingResults) {
        currentPage--;
        loadSearchResults();
        window.scrollTo(0, 0);
    }
});

// go to next page
nextPageButton.addEventListener("click", () => {
    if (hasNextPage && !loadingResults) {
        currentPage++;
        loadSearchResults();
        window.scrollTo(0, 0);
    }
});

// switch between favorites and search results
favoritesViewButton.addEventListener("click", () => {

    if (loadingResults) {
        return;
    }

    showingFavorites = !showingFavorites;
    updatePagination();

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