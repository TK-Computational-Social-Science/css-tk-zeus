# Text files are UTF-8, whatever the locale R runs in.
#
# R converts text to the locale's encoding when it reads or writes a file, even a file opened as
# UTF-8. In a C locale (LANG unset: cron jobs, services, plain Docker images) writing turns every
# non-ASCII character into an escape such as <U+2014>, and yaml::read_yaml() stops at the first one
# and drops the rest of the file. A rerun, or Python continuing the run, would then read other text
# than was written: other answers from the cache, other prompts, and new calls that cost money.

#' A YAML file as a list. readLines(encoding = "UTF-8") marks the text as UTF-8 and converts nothing.
read_yaml_utf8 <- function(path) {
  yaml::yaml.load(paste(readLines(path, encoding = "UTF-8", warn = FALSE), collapse = "\n"),
                  error.label = path)
}

#' Append one line to a file as UTF-8 bytes (the call log).
append_line_utf8 <- function(path, line) {
  con <- file(path, open = "ab")
  on.exit(close(con))
  writeBin(c(charToRaw(enc2utf8(as.character(line))), as.raw(10L)), con)
}

utf8_state <- new.env()

#' Evaluate `code` with a UTF-8 character type, so that write.csv() and yaml write text unchanged.
#' The locale changes only if it is not UTF-8 already, and it is set back afterwards.
with_utf8_ctype <- function(code) {
  if (isTRUE(l10n_info()[["UTF-8"]])) return(code)
  old <- Sys.getlocale("LC_CTYPE")
  on.exit(Sys.setlocale("LC_CTYPE", old), add = TRUE)
  for (l in c("C.UTF-8", "en_US.UTF-8", "UTF-8")) {
    if (nzchar(suppressWarnings(Sys.setlocale("LC_CTYPE", l))) && isTRUE(l10n_info()[["UTF-8"]])) break
  }
  if (!isTRUE(l10n_info()[["UTF-8"]]) && is.null(utf8_state$warned)) {
    utf8_state$warned <- TRUE
    warning("this machine has no UTF-8 locale, so non-ASCII text in the tables and study.yaml is ",
            "written as <U+XXXX>; install one (e.g. C.UTF-8) and set LANG", call. = FALSE)
  }
  code
}
