const homeSearchInput = document.querySelector("#game-search");

// remove unsupported filters
const filterIds = [
    "#platform-filter",
    "#genre-filter",
    "#status-filter",
    "#date-filter"
];

filterIds.forEach((id) => {
    document.querySelector(id)?.closest(".col-12")?.remove();
});

document.querySelector("#sort-games")?.parentElement?.remove();
document.querySelector("#clear-filters")?.remove();

// create search form
const searchForm = document.createElement("form");
searchForm.className = "input-group input-group-lg";

homeSearchInput.parentElement.insertBefore(searchForm, homeSearchInput);
searchForm.appendChild(homeSearchInput);

homeSearchInput.placeholder = "Search by game title...";

// create search button
const searchButton = document.createElement("button");
searchButton.className = "btn btn-primary";
searchButton.type = "submit";
searchButton.textContent = "Search";
searchForm.appendChild(searchButton);

// go to search results
searchForm.addEventListener("submit", (event) => {
    event.preventDefault();

    const params = new URLSearchParams();
    params.set("q", homeSearchInput.value.trim());

    window.location.href = `/search.html?${params.toString()}`;
});

// remove unused homepage results
document.querySelector("#result-count")?.closest(".d-flex")?.remove();
document.querySelector("#game-list")?.remove();