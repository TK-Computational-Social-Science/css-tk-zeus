# The population a silicon sample is drawn from: any table, e.g. a census-based raked file.
# The file is not fixed: load_population reads CSV/TSV/RDS/RData, or takes a data.frame you
# prepared yourself (e.g. from haven::read_dta / read_sav). Every column becomes a persona
# attribute unless the study's persona$columns lists which ones to use.

#' Read a population table. `...` goes to the reader (e.g. sep = ";").
#' Text files are read as UTF-8, as Python reads them, unless `...` says otherwise.
load_population <- function(source, ...) {
  if (is.data.frame(source)) return(as.data.frame(source, stringsAsFactors = FALSE))
  ext <- tolower(tools::file_ext(source))
  args <- utils::modifyList(list(source, stringsAsFactors = FALSE, encoding = "UTF-8"), list(...))
  if (ext %in% c("csv", "txt")) return(do.call(utils::read.csv, args))
  if (ext == "tsv") return(do.call(utils::read.delim, args))
  if (ext == "rds") return(as.data.frame(readRDS(source)))
  if (ext %in% c("rdata", "rda")) {
    e <- new.env(); nm <- load(source, envir = e)
    dfs <- nm[vapply(nm, function(n) is.data.frame(e[[n]]), logical(1))]
    if (length(dfs) != 1) stop("the .RData file must hold exactly one data.frame (found: ", paste(nm, collapse = ", "), ")")
    return(as.data.frame(e[[dfs]]))
  }
  stop("unknown file type .", ext, ": read it yourself and pass a data.frame")
}

#' Draw n people (weighted if the table has a weight column). Writes personas.csv.
sample_personas <- function(run, population, n = 600, seed = 1, weight_column = NULL, replace = FALSE) {
  pop <- load_population(population)
  pc <- run$study$persona
  wcol <- weight_column %||% pc$weight_column
  w <- if (!is.null(wcol) && wcol %in% names(pop)) pop[[wcol]] else NULL
  if (n > nrow(pop) && !replace) stop(sprintf("n=%d is larger than the population (%d rows); use replace = TRUE", n, nrow(pop)))
  idx <- with_seed(seed, sample.int(nrow(pop), n, replace = replace, prob = w))
  s <- pop[idx, , drop = FALSE]
  rownames(s) <- NULL
  ids <- if (!is.null(pc$id_column) && pc$id_column %in% names(s) && !replace) as.character(s[[pc$id_column]])
         else sprintf("P%04d", seq_len(n))
  s <- cbind(data.frame(persona_id = ids, stringsAsFactors = FALSE), s)
  write_table(run, "personas.csv", s)
  message(sprintf("personas: %d drawn from %d rows%s -> personas.csv", n, nrow(pop),
                  if (!is.null(w)) paste0(" (weighted by ", wcol, ")") else ""))
  invisible(s)
}

fmt_value <- function(v) {
  if (is.null(v) || length(v) == 0 || is.na(v)) return(NA_character_)
  if (is.numeric(v)) return(if (v == round(v)) sprintf("%.0f", v) else as.character(v))
  as.character(v)
}

persona_columns <- function(df, study) {
  pc <- study$persona
  cols <- names(df)
  if (length(pc$columns)) return(intersect(unlist(pc$columns), cols))
  setdiff(cols, c("persona_id", pc$id_column, pc$weight_column))
}

#' How a person (one row) is described to the respondent model (persona$format in the study).
render_persona <- function(row, study) {
  pc <- study$persona
  interview <- identical(pc$format, "interview")
  lines <- character()
  for (c in persona_columns(row, study)) {
    v <- fmt_value(row[[c]][1])
    if (is.na(v)) next
    if (interview) {
      q <- pc$questions[[c]] %||% paste0("What is your ", gsub("_", " ", c), "?")
      lines <- c(lines, paste0("Interviewer: ", q, "\nYou: ", v))
    } else {
      lines <- c(lines, paste0("- ", gsub("_", " ", c), ": ", v))
    }
  }
  paste0(if (interview) "" else "Your characteristics:\n", paste(lines, collapse = "\n"))
}
