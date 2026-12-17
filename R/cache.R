# cache.R -- saved search results (steps 1 and 2).
#
# cached <- search_cache(dir, basis)   opens the folder; it is cleared when `basis` (whatever shapes
#                                      the searches) has changed, so results never mix
# cached("core", search_bulk(...))     returns the saved result, or searches and saves it
# Each search is saved as soon as it is complete, so an interrupted run continues with the
# missing ones. To search again: delete the folder, or run with REFRESH_SEARCHES=1.

suppressPackageStartupMessages({ library(dplyr); library(jsonlite) })

same_json <- function(a, b) identical(as.character(toJSON(a, auto_unbox = TRUE)),
                                      as.character(toJSON(b, auto_unbox = TRUE)))

read_cached <- function(f) {
  d <- as_tibble(read.csv(f, stringsAsFactors = FALSE, na.strings = "NA"))
  d %>% mutate(across(any_of(c("year", "citations", "cited_by_n")), as.integer),
               across(any_of(c("paperId", "title", "venue", "authors", "doi", "abstract", "pdf",
                               "fields", "url", "src", "found_by", "oa_type", "language")), as.character))
}

search_cache <- function(dir, basis) {
  meta <- file.path(dir, "meta.json")
  ok <- Sys.getenv("REFRESH_SEARCHES") != "1" && file.exists(meta) &&
    same_json(read_json(meta, simplifyVector = TRUE)$based_on, basis)
  if (ok) {
    message("\nReusing the searches saved since ", read_json(meta)$created,
            " in ", dir, " (delete it or set REFRESH_SEARCHES=1 to search again)")
  } else {
    unlink(dir, recursive = TRUE)
    dir.create(dir, recursive = TRUE, showWarnings = FALSE)
    write_json(list(note = "Search results behind this step's report; reused while 'based_on' is unchanged.",
                    created = format(Sys.time(), "%Y-%m-%d %H:%M"), based_on = basis),
               meta, pretty = TRUE, auto_unbox = TRUE)
  }
  # `expr` is only evaluated (searched) when nothing is saved. `complete`: checked after the
  # search; if FALSE (OpenAlex was unavailable) the result is used in this run but not saved, so
  # the next run tries again. Empty results are not saved either.
  function(name, expr, complete = function() TRUE) {
    f <- file.path(dir, paste0(name, ".csv"))
    if (file.exists(f)) return(read_cached(f))
    x <- expr
    if (nrow(x) && complete()) {
      tmp <- paste0(f, ".tmp"); write.csv(x, tmp, row.names = FALSE); file.rename(tmp, f)
    }
    x
  }
}

# Move a step's earlier results aside instead of overwriting them
# (<output>/archive/<name>_<time>/<step folder>), and start with an empty folder.
archive_results <- function(out, name) {
  arch <- file.path(dirname(out), "archive", paste0(substr(gsub("[^a-z0-9]+", "_", tolower(name)), 1, 80), "_",
                                                    format(Sys.time(), "%Y%m%d_%H%M%S")))
  dir.create(arch, recursive = TRUE, showWarnings = FALSE)
  if (!file.rename(out, file.path(arch, basename(out)))) stop("Could not move the previous results to ", arch, call. = FALSE)
  dir.create(out, recursive = TRUE, showWarnings = FALSE)
  arch
}
