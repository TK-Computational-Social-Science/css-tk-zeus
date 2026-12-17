# codebook.R -- sort predictors into explanations that mean something (step 1, part 2).
#
# Works for any concept: nothing here refers to a topic.
#   1. tight_groups()     small groups of predictors with nearly the same meaning; a similarity
#                         cutoff taken from the data decides how many, not a fixed number
#   2. make_codebook()    the model sees all groups at once and writes a codebook: families of
#                         explanation, each with specific explanations and their definitions
#   3. codebook_problems() rules every explanation must meet; the model gets one chance to fix them
#   4. sort_predictors()  each predictor is sorted into one explanation, or none ("doesn't fit")
#      add_missing()      if many fit none, the model adds the explanations the codebook missed
#   5. check_sorting()    a sample is sorted again from the definitions alone; explanations on
#                         which the two sortings disagree are redefined, split or dissolved
#   6. drop_single()      an explanation must rest on at least 2 studies; the predictors of one
#                         that does not are sorted into the others, or fit none
# build_clusters() runs all of it. Model requests go through `ask` (llm_json), so the logic can
# be tested without a model. Each answer is saved as it arrives in `parts`; a rerun continues.
#
# Usage: source("R/llm.R"); source("R/studies.R"); source("R/clustering.R"); source("R/codebook.R")

CODEBOOK_VERSION <- 4
NO_FIT <- "ungrouped"
# Writing the codebook (1-4 requests per concept) is the one task that gets high reasoning whatever
# LLM_EFFORT says: on 495 predictors, 9% fitted no explanation with high, 45% with medium or low.
BOOK_EFFORT <- "always_high"

# Average linkage, cut at the distance within which half of the items have their nearest
# neighbour. If that leaves more groups than fit in one request, Ward's method makes that many
# groups of similar size instead: cut looser, average linkage put 300 of 923 predictors in one group,
# of which the model then saw 4 (2026-12-17). `show`: how many predictors of a group it sees.
tight_groups <- function(texts, max_groups = 150) {
  n <- length(texts)
  if (n < 3) return(list(group = seq_len(n), method = "none", show = 4))
  m <- embed_texts(texts)
  method <- if (is.null(m)) "text similarity (TF-IDF)" else paste("embeddings:", LLM_EMBED$model)
  if (is.null(m)) m <- tfidf_vectors(texts)
  nrm <- sqrt(rowSums(m^2)); nrm[nrm == 0] <- 1
  d <- 1 - tcrossprod(m / nrm); d[d < 0] <- 0
  nn <- d; diag(nn) <- Inf
  hc <- hclust(as.dist(d), method = "average")
  g <- cutree(hc, h = median(apply(nn, 1, min)))
  capped <- max(g) > max_groups
  if (capped) g <- cutree(hclust(dist(m / nrm), method = "ward.D2"), k = max_groups)
  list(group = as.integer(g), method = method, show = if (capped) 8 else 4)
}

RULES <- function(concept) paste0(
  "Rules for every explanation:\n",
  "- It names a possible CAUSE of ", concept, " that can be higher or lower (or present or absent), so that ",
  "'more of it' has one clear meaning. Name it as that variable, in plain lowercase words, at most 6 words.\n",
  "- It does not restate ", concept, " or a component of it, and is not a study method, a type of evidence, a measure, ",
  "or 'attempts/interventions to change' the concept: name what an intervention changes instead.\n",
  "- It is specific enough that a reader knows what was varied. No catch-alls ('other factors', 'social factors', ",
  "'perceptions', 'conditions').\n",
  "- A characteristic of people, places or periods that studies tested (such as sex, ethnic minority status, religion, ",
  "occupation, region) is an explanation too: one explanation per characteristic, named so that 'more' is clear.\n",
  "- Its definition says what belongs and what does not, so that someone else would sort the same way. ",
  "No two explanations overlap.\n")

expl_item <- function() obj_schema(list(
  definition = list(type = "string", description = "One sentence: what varies, and what belongs here"),
  excludes = list(type = "string", description = "What looks similar but belongs elsewhere; empty if nothing"),
  name = list(type = "string", description = "The variable, plain lowercase words, at most 6")))
codebook_schema <- function() obj_schema(list(families = list(type = "array", items = obj_schema(list(
  family = list(type = "string", description = "Broad family, plain lowercase words, at most 5"),
  explanations = list(type = "array", items = expl_item()))))))

one_chr <- function(x) if (length(x) && !is.na(x[[1]])) gsub("_", " ", trimws(as.character(x[[1]]))) else ""
as_rows <- function(df) if (!is.data.frame(df) || !nrow(df)) list() else
  lapply(seq_len(nrow(df)), function(i) lapply(df, function(col) col[[i]]))
# The model's families as one row per explanation: family, name, definition, excludes.
read_codebook <- function(res) {
  out <- bind_rows(lapply(as_rows(res$families), function(f) bind_rows(lapply(as_rows(f$explanations), function(e)
    tibble(family = tolower(one_chr(f$family)), name = tolower(one_chr(e$name)), definition = one_chr(e$definition), excludes = one_chr(e$excludes))))))
  if (!nrow(out)) return(tibble(family = character(), name = character(), definition = character(), excludes = character()))
  out %>% filter(nzchar(name)) %>% mutate(family = ifelse(nzchar(family), family, name))
}

# What breaks the rules, as sentences the model can act on (one per explanation at most).
CATCH_ALL_RX <- "\\b(other|various|miscellaneous|general|mixed) (\\w+ )?(factors?|causes?|conditions?|influences?|explanations?|variables?)\\b|^(\\w+ ){0,2}(factors|drivers|determinants|predictors|causes|conditions|influences|perceptions)$"
METHOD_RX <- "^(attempts?|efforts?|interventions?|treatments?|strateg(y|ies)|programs?|measures?) (to|for|that|aimed|against)\\b|\\b(experiment(al)?|survey|correlational|causal|longitudinal|meta-analy\\w*) (evidence|design|stud(y|ies)|effects?)\\b"
codebook_problems <- function(cb, concept_names) {
  why <- rep("", nrow(cb))
  add <- function(i, txt) why[i & why == ""] <<- txt
  add(has_name(cb$name, concept_names), "restates the concept instead of naming a cause")
  add(grepl(METHOD_RX, cb$name, perl = TRUE), "names a method or an attempt to change the concept, not what varies")
  add(grepl(CATCH_ALL_RX, cb$name, perl = TRUE), "is a catch-all")
  add(lengths(strsplit(cb$name, "\\s+")) > 8, "has a name that is too long")
  add(duplicated(cb$name), "has the same name as another explanation")
  add(nchar(cb$definition) < 15, "has no usable definition")
  why
}

codebook_text <- function(cb, with_family = TRUE) paste(sprintf("%s = %s%s: %s%s", cb$code, cb$name,
  if (with_family) paste0(" [", cb$family, "]") else "", cb$definition,
  ifelse(nzchar(cb$excludes), paste0(" Not: ", cb$excludes), "")), collapse = "\n")
add_codes <- function(cb) mutate(cb, code = paste0("C", row_number()))

SORT_SYS <- "You are a careful coder applying a codebook for a systematic review. Use only the definitions given."
BOOK_SYS <- "You are an expert in the social and behavioral sciences writing the codebook of a literature review."

# One answer per distinct request, saved in `parts`, so a rerun does not ask again.
ask_once <- function(ask, parts, prompt, schema, system, effort = "medium") {
  f <- NULL
  if (!is.null(parts)) {
    tf <- tempfile(); writeLines(c(system, prompt, if (startsWith(effort, "always_")) effort), tf)
    f <- file.path(parts, paste0(unname(tools::md5sum(tf)), ".json")); unlink(tf)
    if (file.exists(f)) return(read_json(f, simplifyVector = TRUE))
  }
  res <- ask(prompt = prompt, schema = schema, system = system, effort = effort)
  if (!is.null(f)) write_json(res, f, auto_unbox = TRUE)
  res
}

MAX_FAMILIES <- 14
make_codebook <- function(items, group, concept, definition, concept_names, ask, parts, show = 4) {
  target <- max(6, min(45, round(nrow(items) / 8)))
  size <- sort(table(group), decreasing = TRUE)
  lines <- vapply(names(size), function(g) {
    x <- items[group == as.integer(g), ]
    sprintf("- %s%s", paste(head(x$text, show), collapse = " | "), if (nrow(x) > show) sprintf(" (+%d more)", nrow(x) - show) else "") }, "")
  base <- paste0("Studies have tried to explain ", concept, ".\nDefinition: ", definition, "\n\nBelow is every kind of predictor they tested, ",
    "one group of near-identical predictors per line (label: what was studied). Write the codebook for sorting them: ",
    "families of explanation, and within each family the specific explanations.\n\n", RULES(concept),
    "- Sizes: about 6-14 families; an explanation should normally cover predictors from several studies, so about ",
    target, " explanations in total.\n",
    "- Predictors that fit nothing will be left out later. Do not invent an explanation for leftovers.\n\nPredictors:\n", paste(lines, collapse = "\n"))
  cb <- read_codebook(ask_once(ask, parts, base, codebook_schema(), BOOK_SYS, BOOK_EFFORT))
  if (nrow(cb) < 2) stop("the model returned no usable codebook")
  why <- codebook_problems(cb, concept_names)
  too_big <- function(x) nrow(x) > 1.3 * target || n_distinct(x$family) > MAX_FAMILIES
  if (any(why != "") || too_big(cb)) {
    message(sprintf("  %d of %d explanations break the rules%s; asking for a corrected codebook", sum(why != ""), nrow(cb),
                    if (too_big(cb)) sprintf(" and there are too many (%d families)", n_distinct(cb$family)) else ""))
    again <- tryCatch(read_codebook(ask_once(ask, parts, paste0(base, "\n\nYour first version was:\n", codebook_text(add_codes(cb)),
      "\n\nFix these and return the whole codebook again:\n", paste(c(sprintf("- '%s' %s", cb$name[why != ""], why[why != ""]),
        if (too_big(cb)) sprintf("- There are %d explanations in %d families. Merge those that are close in meaning or cover few predictors, down to about %d explanations in at most %d families.",
                                 nrow(cb), n_distinct(cb$family), target, MAX_FAMILIES)), collapse = "\n")),
      codebook_schema(), BOOK_SYS, BOOK_EFFORT)), error = function(e) cb)
    n_bad <- sum(codebook_problems(again, concept_names) != "")
    if (nrow(again) >= 2 && (n_bad <= sum(why != "") || (too_big(cb) && !too_big(again) && n_bad < nrow(again) / 4))) cb <- again
  }
  # What still breaks the rules is not used: its predictors are sorted elsewhere or left out.
  bad <- codebook_problems(cb, concept_names) != ""
  add_codes(cb[!bad, ])
}

# Sort predictors with the codebook: code ("" = fits nothing) and whether more of the predictor
# means less of the explanation. Items the model skips are asked once more.
sort_predictors <- function(items, cb, ask, parts, map_f = lapply, batch = 60, with_family = TRUE, shuffle = FALSE) {
  schema <- obj_schema(list(sorted = list(type = "array", items = obj_schema(list(
    no = list(type = "integer"), code = list(type = "string", description = "A code from the codebook, or 'none'"),
    reversed = list(type = "boolean", description = "true if MORE of the predictor means LESS of the named explanation (e.g. 'lack of X' under 'X')"))))))
  out <- tibble(no = seq_len(nrow(items)), code = NA_character_, reversed = FALSE)
  book <- if (shuffle) cb[rev(seq_len(nrow(cb))), ] else cb
  for (pass in 1:2) {
    todo <- out$no[is.na(out$code)]
    if (!length(todo)) break
    if (pass == 2) batch <- max(5, batch %/% 2)
    res <- map_f(unname(split(todo, ceiling(seq_along(todo) / batch))), function(nos) {
      r <- ask_once(ask, parts, paste0("Codebook (code = name: definition):\n", codebook_text(book, with_family),
        "\n\nSort each predictor below into the one explanation whose DEFINITION it meets. Judge what was studied, not shared words. ",
        "If it meets no definition, answer 'none': a wrong fit is worse than none. Answer for every number.\n\nPredictors:\n",
        paste(sprintf("%d. %s", nos, items$text[nos]), collapse = "\n")), schema, SORT_SYS, "medium")$sorted
      if (!is.data.frame(r) || !all(c("no", "code") %in% names(r))) return(NULL)
      tibble(no = suppressWarnings(as.integer(r$no)), code = toupper(trimws(as.character(r$code))),
             reversed = if ("reversed" %in% names(r)) as.logical(r$reversed) %in% TRUE else FALSE) %>%
        filter(no %in% nos, code %in% c(cb$code, "NONE")) %>% distinct(no, .keep_all = TRUE)
    })
    res <- bind_rows(compact(res))
    if (nrow(res)) { i <- match(res$no, out$no); out$code[i] <- ifelse(res$code == "NONE", "", res$code); out$reversed[i] <- res$reversed }
  }
  out$missing <- is.na(out$code); out$code[out$missing] <- ""
  out
}

# Explanations the codebook missed: when at least 5 predictors and more than `max_left` of all fit
# none, the model reads those and adds explanations for what recurs among them. Additions that
# break the rules or attract fewer than 2 predictors are not used.
# With many predictors one round is not enough (863 of 1,357 fitted none, 12 additions took in 138;
# 2026-12-17): it is repeated, at most `rounds` times, while over a quarter fits none and the last
# round took in at least 2% of all.
add_missing <- function(items, s, cb, ..., rounds = 5) {
  added <- 0L
  for (r in seq_len(rounds)) {
    before <- sum(s$code == "")
    am <- add_missing_once(items, s, cb, ...)
    s <- am$s; cb <- am$cb; added <- added + am$added
    now <- sum(s$code == "")
    if (!am$added || now <= nrow(items) / 4 || before - now < 0.02 * nrow(items)) break
  }
  list(s = s, cb = cb, added = added)
}
add_missing_once <- function(items, s, cb, concept, concept_names, ask, parts, map_f, max_left = 0.1) {
  left <- which(s$code == "" & !s$missing)
  same <- list(s = s, cb = cb, added = 0L)
  if (length(left) < max(5, max_left * nrow(items))) return(same)
  add <- tryCatch(read_codebook(ask_once(ask, parts, paste0("This codebook sorts predictors of ", concept, ":\n", codebook_text(cb),
    "\n\nThe predictors below fit none of its explanations. Add the explanations it misses: one for each cause or characteristic that ",
    "at least 3 of these predictors share. Return ONLY the additions, at most 12; they must not overlap with the codebook or each other. ",
    "Put them in the codebook's own families, by the same name, wherever one fits. ",
    "Leave out predictors that are vague, mix several causes, or share nothing with others.\n\n", RULES(concept),
    "\nPredictors:\n", paste("-", items$text[left], collapse = "\n")), codebook_schema(), BOOK_SYS, BOOK_EFFORT)), error = function(e) NULL)
  if (is.null(add) || !nrow(add)) return(same)
  add <- add[codebook_problems(add, concept_names) == "" & !add$name %in% cb$name, ]
  if (!nrow(add)) return(same)
  last <- max(0, suppressWarnings(as.integer(sub("^A", "", grep("^A[0-9]+$", cb$code, value = TRUE)))))
  add$code <- paste0("A", last + seq_len(nrow(add)))
  both <- bind_rows(cb, add)
  s2 <- sort_predictors(items[left, ], both, ask, parts, map_f)
  few <- setdiff(add$code, names(which(table(s2$code) >= 2)))
  s2$code[s2$code %in% few] <- ""
  ok <- !s2$missing                      # unanswered ones keep their "fits none"
  s$code[left[ok]] <- s2$code[ok]; s$reversed[left[ok]] <- s2$reversed[ok]
  message(sprintf("  %d predictors fit none; %d explanations added, %d still fit none", length(left), nrow(add) - length(few), sum(s$code == "")))
  list(s = s, cb = filter(both, !code %in% few), added = nrow(add) - length(few))
}

# Share of a sample (at most `per` predictors per explanation) that lands in the same
# explanation when sorted again, without families and with the codebook in another order.
check_sorting <- function(items, sorted, cb, ask, parts, map_f, codes = cb$code, per = 5) {
  pick <- unlist(lapply(codes, function(cd) { w <- which(sorted$code == cd); if (length(w)) w[unique(round(seq(1, length(w), length.out = min(per, length(w)))))] }))
  if (!length(pick)) return(tibble(code = character(), n = integer(), agree = numeric()))
  pick <- pick[order(items$text[pick])]
  s2 <- sort_predictors(items[pick, ], cb, ask, parts, map_f, with_family = FALSE, shuffle = TRUE)
  tibble(code = sorted$code[pick], same = s2$code == sorted$code[pick], missing = s2$missing) %>% filter(!missing) %>%
    group_by(code) %>% summarise(n = n(), agree = mean(same), .groups = "drop")
}

# Explanations resting on a single study are taken out; their predictors are sorted into the rest.
drop_single <- function(items, s, cb, ask, parts, map_f) {
  studies <- if ("studies" %in% names(items)) items$studies else as.list(items$label)
  n <- vapply(cb$code, function(cd) length(unique(unlist(studies[s$code == cd]))), 1L)
  single <- cb$code[n < 2]
  if (!length(single) || length(single) == nrow(cb)) return(list(s = s, cb = cb, dropped = 0L))
  redo <- which(s$code %in% single); cb <- filter(cb, !code %in% single)
  s2 <- sort_predictors(items[redo, ], cb, ask, parts, map_f)
  s$code[redo] <- s2$code; s$reversed[redo] <- s2$reversed
  message(sprintf("  %d explanations rested on one study; %d of their %d predictors sorted elsewhere", length(single), sum(s2$code != ""), length(redo)))
  list(s = s, cb = cb, dropped = length(single))
}

# The whole procedure. items: label, text, and optionally studies (a list: the ids that tested it). Returns clusters (family, name, description, agreement)
# and assignments (label, cluster, polarity), with a short account of what was done.
build_clusters <- function(items, concept, definition, concept_names, ask, parts = NULL, map_f = lapply, min_agree = 0.6) {
  grp <- tight_groups(items$text)
  message(sprintf("  %d predictors in %d tight groups by %s; writing the codebook", nrow(items), n_distinct(grp$group), grp$method))
  cb <- make_codebook(items, grp$group, concept, definition, concept_names, ask, parts, grp$show)
  message(sprintf("  codebook: %d explanations in %d families; sorting the predictors", nrow(cb), n_distinct(cb$family)))
  s <- sort_predictors(items, cb, ask, parts, map_f)
  am <- add_missing(items, s, cb, concept, concept_names, ask, parts, map_f)
  s <- am$s; cb <- am$cb
  chk <- check_sorting(items, s, cb, ask, parts, map_f)
  first_agree <- if (nrow(chk)) weighted.mean(chk$agree, chk$n) else NA_real_
  weak <- chk$code[chk$n >= 2 & chk$agree < min_agree]
  n_weak <- length(weak); n_dissolved <- 0L
  if (n_weak) {
    message(sprintf("  second sorting agrees for %.0f%%; redefining %d unclear explanations", 100 * first_agree, n_weak))
    mem <- vapply(weak, function(cd) paste0(cd, ": ", paste(head(items$text[s$code == cd], 12), collapse = " | ")), "")
    fix <- tryCatch(read_codebook(ask_once(ask, parts, paste0("This codebook sorts predictors of ", concept, ":\n", codebook_text(cb), "\n\n",
      RULES(concept), "\nTwo coders sorted predictors differently for the explanations below. Replace them: sharpen the definition, split one ",
      "into clearer ones, or leave it out if its predictors share no common cause. Return ONLY the replacements, not the rest of the codebook; ",
      "they must not overlap with it, belong in its existing families, and each must cover several of these predictors.\n\nUnclear explanations and their predictors:\n", paste(mem, collapse = "\n")),
      codebook_schema(), BOOK_SYS, BOOK_EFFORT)), error = function(e) NULL)
    if (!is.null(fix)) {
      fix <- fix[codebook_problems(fix, concept_names) == "" & !fix$name %in% cb$name[!cb$code %in% weak], ]
      redo <- which(s$code %in% weak)
      fix$code <- if (nrow(fix)) paste0("R", seq_len(nrow(fix))) else character()
      cb <- bind_rows(filter(cb, !code %in% weak), fix)
      s2 <- sort_predictors(items[redo, ], cb, ask, parts, map_f)
      s$code[redo] <- s2$code; s$reversed[redo] <- s2$reversed; s$missing[redo] <- s2$missing
      chk2 <- check_sorting(items, s, cb, ask, parts, map_f, codes = fix$code)
      chk <- bind_rows(filter(chk, !code %in% weak), chk2)
      still <- chk2$code[chk2$n >= 2 & chk2$agree < min_agree]
    } else still <- weak
    n_dissolved <- length(still) + if (is.null(fix)) 0L else max(0L, n_weak - nrow(fix))     # weak ones left out without a replacement count too
    s$code[s$code %in% still] <- ""; cb <- filter(cb, !code %in% still); chk <- filter(chk, !code %in% still)
  }
  ds <- drop_single(items, s, cb, ask, parts, map_f)
  s <- ds$s; cb <- filter(ds$cb, code %in% s$code); chk <- filter(chk, code %in% cb$code)
  i <- match(s$code, cb$code)
  list(method = paste0("meaning (", grp$method, ") and a codebook"),
       quality = list(predictors = nrow(items), tight_groups = n_distinct(grp$group), explanations = nrow(cb), families = n_distinct(cb$family),
                      ungrouped = sum(is.na(i)), unanswered = sum(s$missing), first_agreement = round(first_agree, 2),
                      agreement = if (nrow(chk)) round(weighted.mean(chk$agree, chk$n), 2) else NA, added = am$added, redefined = n_weak, dissolved = n_dissolved, one_study = ds$dropped),
       clusters = cb %>% transmute(family, name, description = definition, excludes, agreement = round(chk$agree[match(code, chk$code)], 2)),
       assignments = tibble(label = items$label, cluster = coalesce(cb$name[i], NO_FIT), polarity = ifelse(s$reversed & !is.na(i), "reversed", "same")))
}
