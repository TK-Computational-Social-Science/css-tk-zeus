# fulltext.R -- open-access full texts (shared by all steps)
#
# For each paper, first asks CORE (R/core.R) for its full text, then tries the
# open-access copies Semantic Scholar and OpenAlex know of (publisher PDFs, repositories, preprint servers) and Europe PMC's text for
# papers in PubMed Central. Many publishers refuse scripted downloads, so expect
# full text for roughly half to two-thirds of open-access papers and none for
# paywalled ones. Texts are cached in output/fulltext/ (one .txt per paper; a
# .none file marks papers where nothing could be downloaded and a .core file
# papers already asked of CORE, so they are not retried on every run: delete the
# marker to try again).
#
# Usage:  source("R/semantic_scholar_lit_review.R"); source("R/openalex.R"); source("R/fulltext.R")
#         (loads R/core.R itself)
# Needs:  pdftools, xml2

suppressPackageStartupMessages({ library(pdftools); library(xml2) })
source("R/core.R")

FT_DIR <- file.path(Sys.getenv("LIT_OUTPUT", "output"), "fulltext")
FT_PARALLEL <- 4          # downloads at once (mostly different hosts; 4 keeps it gentle per host)
FT_UA <- "Mozilla/5.0 (X11; Linux x86_64) academic-literature-review (R)"

ft_file <- function(paperId, ext) file.path(FT_DIR, paste0(gsub("[^A-Za-z0-9._-]", "_", paperId), ext))

# A PDF's text, or NULL if the download is not a PDF.
ft_pdf_text <- function(url) {
  tmp <- tempfile(fileext = ".pdf"); on.exit(unlink(tmp))
  .rate_gate("downloads")                    # at most 2 downloads started per second
  r <- tryCatch(GET(url, user_agent(FT_UA), timeout(45), write_disk(tmp, overwrite = TRUE)),
                error = function(e) NULL)
  if (is.null(r) || status_code(r) != 200 || file.size(tmp) < 1000) return(NULL)
  if (!identical(readBin(tmp, "raw", 4), charToRaw("%PDF"))) return(NULL)
  txt <- tryCatch(suppressMessages(paste(pdf_text(tmp), collapse = "\n")), error = function(e) NULL)
  if (is.null(txt) || nchar(txt) < 3000) NULL else txt
}

# Europe PMC full text (XML) for a PubMed Central id, as plain text with headings.
ft_europepmc_text <- function(pmcid) {
  pmcid <- sub(".*(PMC[0-9]+).*", "\\1", pmcid)
  .rate_gate("europepmc")
  r <- tryCatch(GET(sprintf("https://www.ebi.ac.uk/europepmc/webservices/rest/%s/fullTextXML", pmcid),
                    user_agent(FT_UA), timeout(45)), error = function(e) NULL)
  if (is.null(r) || status_code(r) != 200) return(NULL)
  x <- tryCatch(read_xml(content(r, "text", encoding = "UTF-8")), error = function(e) NULL)
  if (is.null(x)) return(NULL)
  secs <- xml_find_all(x, "//body/sec")
  if (!length(secs)) return(NULL)
  txt <- paste(map_chr(secs, function(s) paste0(
    xml_text(xml_find_first(s, "./title")), "\n", xml_text(s))), collapse = "\n\n")
  if (nchar(txt) < 3000) NULL else txt
}

# Where to look: the Semantic Scholar PDF link, OpenAlex's open-access locations
# and, for PubMed Central papers, Europe PMC.
ft_sources <- function(d) {
  src <- map(seq_len(nrow(d)), function(i) list(pdf = na.omit(d$pdf[i]), pmcid = character()))
  names(src) <- d$paperId
  dois <- na.omit(d$doi)
  w <- if (length(dois)) oa_try(oa_lookup(dois, "doi,ids,locations"), list()) else list()
  for (x in w) {
    i <- which(tolower(d$doi) == oa_norm_doi(x$doi %||% ""))
    if (!length(i)) next
    pdfs <- unlist(map(x$locations %||% list(), ~ .x$pdf_url))
    for (j in i) {
      src[[j]]$pdf <- unique(c(src[[j]]$pdf, pdfs))
      if (!is.null(x$ids$pmcid)) src[[j]]$pmcid <- x$ids$pmcid
    }
  }
  src
}

# Full texts for the papers in d (columns paperId, doi, pdf). With pdf = FALSE, only
# what databases return directly (CORE, Europe PMC): no PDF downloads. Returns a tibble
# paperId, ft_source ("CORE", "Europe PMC", "PDF" or NA) and the cached text file.
ft_get <- function(d, pdf = TRUE) {
  dir.create(FT_DIR, recursive = TRUE, showWarnings = FALSE)
  d <- distinct(d, paperId, .keep_all = TRUE)
  # CORE first: it returns the text itself, 10 papers per request. Papers already
  # asked are marked with a .core file (also papers whose download failed earlier).
  ask_core <- d[!file.exists(ft_file(d$paperId, ".txt")) & !file.exists(ft_file(d$paperId, ".core")) & !is.na(d$doi), ]
  if (nrow(ask_core) && core_available()) {
    core <- core_fulltexts(ask_core$doi)
    for (i in which(tolower(ask_core$doi) %in% names(core))) {
      writeLines(c("# source: CORE", core[[tolower(ask_core$doi[i])]]), ft_file(ask_core$paperId[i], ".txt"))
      unlink(ft_file(ask_core$paperId[i], ".none"))
    }
    # Marked as asked only where CORE answered: a failed request is asked again in a later run.
    answered <- tolower(ask_core$doi) %in% (attr(core, "asked") %||% tolower(ask_core$doi))
    if (any(answered)) file.create(ft_file(ask_core$paperId[answered], ".core"))
    message(sprintf("  CORE: full text for %d of %d papers asked%s", length(core), nrow(ask_core),
                    if (any(!answered)) sprintf(" (%d left for a later run: CORE did not answer)", sum(!answered)) else ""))
  } else if (nrow(ask_core)) message("  CORE skipped (no key in .core_key)")
  # Europe PMC (and, with pdf = TRUE, PDFs). A .db file marks papers already tried
  # without PDFs, a .none file papers where PDFs were tried too.
  done <- file.exists(ft_file(d$paperId, ".txt")) | file.exists(ft_file(d$paperId, ".none")) |
          (!pdf & file.exists(ft_file(d$paperId, ".db")))
  todo <- d[!done, ]
  message(sprintf("  %s: %d papers have a text or were tried before, %d to try",
                  if (pdf) "Europe PMC and PDF downloads" else "Europe PMC", sum(done), nrow(todo)))
  if (nrow(todo)) {
    oa_was <- oa_available()
    src <- ft_sources(todo)
    # Without OpenAlex's list of open copies (it failed just now), a paper with no link of its own is not marked as tried.
    no_lookup <- oa_was && !oa_available()
    invisible(parallel::mclapply(seq_len(nrow(todo)), function(i) {
      id <- todo$paperId[i]; s <- src[[i]]; txt <- NULL; how <- NA
      if (length(s$pmcid)) { txt <- ft_europepmc_text(s$pmcid); how <- "Europe PMC" }
      # Repository copies first: publishers refuse scripted downloads more often.
      urls <- if (!pdf) character() else
        s$pdf[order(grepl("sagepub|tandfonline|wiley\\.com|springer|elsevier|sciencedirect|jstor", s$pdf))]
      for (u in head(urls, 5)) { if (!is.null(txt)) break; txt <- ft_pdf_text(u); how <- "PDF" }
      if (is.null(txt) && !no_lookup) file.create(ft_file(id, if (pdf) ".none" else ".db"))
      else writeLines(c(paste0("# source: ", how), txt), ft_file(id, ".txt"))
      NULL
    }, mc.cores = FT_PARALLEL, mc.preschedule = FALSE))
  }
  have <- file.exists(ft_file(d$paperId, ".txt"))
  how <- map_chr(seq_len(nrow(d)), function(i) if (!have[i]) NA_character_ else
    sub("^# source: ", "", readLines(ft_file(d$paperId[i], ".txt"), n = 1)))
  message(sprintf("  full text available for %d of %d papers", sum(have), nrow(d)))
  tibble(paperId = d$paperId, ft_source = how,
         ft_path = ifelse(have, ft_file(d$paperId, ".txt"), NA_character_))
}

# The closing sections of a paper (discussion, limitations, future research,
# conclusion): from the first such heading in the second half of the text to the
# references, shortened to about `max_chars`.
ft_closing <- function(path, max_chars = 14000) {
  lines <- readLines(path, warn = FALSE)[-1]
  lines <- lines[nzchar(trimws(lines))]
  n <- length(lines)
  if (!n) return("")
  ref <- grep("^\\s*([0-9]+\\.?\\s*)?(references|bibliography|works cited|literature cited|notes)\\s*$",
              lines, ignore.case = TRUE)
  ref <- ref[ref > n * 0.5]
  if (length(ref)) { lines <- lines[seq_len(ref[1] - 1)]; n <- length(lines) }
  head_rx <- paste0("^\\s*([0-9IVX]+(\\.[0-9]+)*\\.?\\s*)?(general\\s+)?",
                    "(discussion|conclusions?|concluding remarks|limitations|future (research|directions|work)|implications)")
  h <- grep(head_rx, lines, ignore.case = TRUE)
  h <- h[h > n * 0.4 & nchar(trimws(lines[h])) < 90]
  start <- if (length(h)) h[1] else max(1, floor(n * 0.7))
  out <- gsub("[ \t]+", " ", paste(lines[start:n], collapse = "\n"))
  if (nchar(out) > max_chars)
    out <- paste0(substr(out, 1, max_chars * 0.4), "\n[...]\n", substr(out, nchar(out) - max_chars * 0.6, nchar(out)))
  out
}

# The body of a paper without its references, shortened to about `max_chars`: the start
# (question, design) and, from the first results heading on, the findings.
ft_body <- function(path, max_chars = 40000) {
  lines <- readLines(path, warn = FALSE)[-1]
  lines <- lines[nzchar(trimws(lines))]
  n <- length(lines)
  if (!n) return("")
  ref <- grep("^\\s*([0-9]+\\.?\\s*)?(references|bibliography|works cited|literature cited)\\s*$", lines, ignore.case = TRUE)
  ref <- ref[ref > n * 0.4]
  if (length(ref)) { lines <- lines[seq_len(ref[1] - 1)]; n <- length(lines) }
  txt <- function(x) gsub("[ \t]+", " ", paste(x, collapse = "\n"))
  if (nchar(txt(lines)) <= max_chars) return(txt(lines))
  h <- grep("^\\s*([0-9IVX]+(\\.[0-9]+)*\\.?\\s*)?(results?|findings|analys[ie]s|empirical results)\\b", lines, ignore.case = TRUE)
  h <- h[h > n * 0.15 & h < n * 0.9 & nchar(trimws(lines[h])) < 80]
  from <- if (length(h)) h[1] else max(1, floor(n * 0.4))
  paste0(substr(txt(lines[seq_len(from)]), 1, max_chars * 0.3), "\n[...]\n", substr(txt(lines[from:n]), 1, max_chars * 0.7))
}

# Groups of papers whose texts together stay under `max_chars` (at least one paper each).
group_by_size <- function(n_chars, max_chars) {
  g <- integer(length(n_chars)); cur <- 1; tot <- 0
  for (i in seq_along(n_chars)) {
    if (tot > 0 && tot + n_chars[i] > max_chars) { cur <- cur + 1; tot <- 0 }
    g[i] <- cur; tot <- tot + n_chars[i]
  }
  g
}
