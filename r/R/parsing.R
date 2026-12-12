# Turning model text into data. Never guesses: unreadable answers come back as NA / failed.

strip_think <- function(x) gsub("(?is)<think>.*?</think>", "", x, perl = TRUE)

#' The first JSON object in a text (also inside ```json fences), as a list. NULL if none.
extract_json <- function(text) {
  if (is.null(text) || length(text) == 0 || is.na(text) || !nzchar(text)) return(NULL)
  text <- strip_think(text)
  chars <- strsplit(text, "")[[1]]
  starts <- which(chars == "{")
  for (s in starts) {
    depth <- 0; in_str <- FALSE; esc <- FALSE
    for (i in s:length(chars)) {
      c <- chars[i]
      if (in_str) {
        if (esc) esc <- FALSE else if (c == "\\") esc <- TRUE else if (c == '"') in_str <- FALSE
      } else if (c == '"') in_str <- TRUE
      else if (c == "{") depth <- depth + 1
      else if (c == "}") {
        depth <- depth - 1
        if (depth == 0) {
          obj <- tryCatch(jsonlite::fromJSON(paste(chars[s:i], collapse = ""), simplifyVector = FALSE),
                          error = function(e) NULL)
          if (!is.null(obj)) return(obj)
          break
        }
      }
    }
  }
  NULL
}

#' Answer code 1..k from a respondent's reply, or NA if it is not clear.
parse_answer <- function(text, options) {
  if (is.null(text) || length(text) == 0 || is.na(text) || !nzchar(text)) return(NA_integer_)
  t <- trimws(strip_think(text))
  k <- length(options)
  obj <- extract_json(t)
  if (is.list(obj) && !is.null(obj$answer)) {
    v <- suppressWarnings(as.integer(obj$answer))
    return(if (!is.na(v) && v >= 1 && v <= k) v else NA_integer_)
  }
  nums <- unique(as.integer(regmatches(t, gregexpr("(?<!\\d)(?<!\\d\\.)\\d+(?!\\d)(?!\\.\\d)", t, perl = TRUE))[[1]]))
  if (length(nums) == 1) return(if (nums >= 1 && nums <= k) nums else NA_integer_)
  if (length(nums) == 0) {
    low <- tolower(gsub("^[ .\"']+|[ .\"']+$", "", t))
    hit <- which(tolower(options) == low)
    if (length(hit)) return(hit[1])
  }
  NA_integer_
}

num <- function(x) if (is.null(x)) NA_real_ else suppressWarnings(as.numeric(x[[1]]))
chr <- function(x) if (is.null(x)) "" else paste(unlist(x), collapse = " ")
