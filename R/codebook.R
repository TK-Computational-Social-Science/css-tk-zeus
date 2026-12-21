# codebook.R -- sort predictors into explanations (step 3) and outcomes into kinds of outcome (step 6).
# Below, "predictor" and "explanation" stand for both; the wording comes from a `frame`
# (CAUSES, the default, or OUTCOMES). Changing CAUSES makes saved step 3 answers be asked again.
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

# The wording. item/items: what is sorted; cat/cats: what it is sorted into (cats is also the
# name of the field in the model's answer); intro: what the studies did; rules: what every
# explanation must meet; catch_all: names that say nothing; restates: why a name with the concept is refused.
CATCH_ALL_RX <- "\\b(other|various|miscellaneous|general|mixed) (\\w+ )?(factors?|causes?|conditions?|influences?|explanations?|variables?)\\b|^(\\w+ ){0,2}(factors|drivers|determinants|predictors|causes|conditions|influences|perceptions)$"
CAUSES <- list(
  item = "predictor", items = "predictors", cat = "explanation", cats = "explanations",
  intro = function(concept, definition) paste0("Studies have tried to explain ", concept, ".\nDefinition: ", definition,
    "\n\nBelow is every kind of predictor they tested, "),
  sorts = function(concept) paste("predictors of", concept),
  missing = "one for each cause or characteristic that ", vague = "mix several causes", common = "cause",
  catch_all = CATCH_ALL_RX, restates = "restates the concept instead of naming a cause",
  attempt = "names a method or an attempt to change the concept, not what varies",
  rules = function(concept) paste0(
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
    "No two explanations overlap.\n"))
OUTCOMES <- list(
  item = "measured outcome", items = "measured outcomes", cat = "outcome", cats = "outcomes",
  intro = function(concept, definition) paste0("Studies have tested what ", concept, " (or its opposite) affects.\nDefinition: ", definition,
    "\n\nBelow is every outcome they measured, "),
  sorts = function(concept) paste("outcomes that", concept, "may affect"),
  missing = "one for each thing affected that ", vague = "mix several things", common = "meaning",
  catch_all = paste0("\\b(other|various|miscellaneous|general|mixed) (\\w+ )?(outcomes?|effects?|attitudes?|behaviou?rs?|reactions?|responses?|consequences?|variables?)\\b|",
                     "^(\\w+(-\\w+)? )?(attitudes|behaviou?rs?|outcomes?|effects?|reactions|responses|consequences|perceptions|evaluations)$"),
  restates = "restates the predictor instead of naming what it affects",
  attempt = "names a method or an attempt, not what was affected",
  rules = function(concept) paste0(
    "Rules for every outcome:\n",
    "- It names something that ", concept, " may AFFECT and that can be higher or lower (or present or absent), so that ",
    "'more of it' has one clear meaning. Name it as that variable, in plain lowercase words, at most 6 words.\n",
    "- It does not restate ", concept, " or a component of it, and is not a study method, a type of evidence or a measure.\n",
    "- It is specific enough that a reader knows what was affected. No catch-alls ('attitudes', 'behavior', 'outcomes', ",
    "'effects', 'perceptions').\n",
    "- Opposite ends of one variable are one outcome (the lack of a thing belongs under the thing), named by the end studied most.\n",
    "- Its definition says what belongs and what does not, so that someone else would sort the same way. ",
    "No two outcomes overlap.\n"))

expl_item <- function() obj_schema(list(
  definition = list(type = "string", description = "One sentence: what varies, and what belongs here"),
  excludes = list(type = "string", description = "What looks similar but belongs elsewhere; empty if nothing"),
  name = list(type = "string", description = "The variable, plain lowercase words, at most 6")))
codebook_schema <- function(frame = CAUSES) obj_schema(list(families = list(type = "array", items = obj_schema(setNames(list(
  list(type = "string", description = "Broad family, plain lowercase words, at most 5"),
  list(type = "array", items = expl_item())), c("family", frame$cats))))))

one_chr <- function(x) if (length(x) && !is.na(x[[1]])) gsub("_", " ", trimws(as.character(x[[1]]))) else ""
as_rows <- function(df) if (!is.data.frame(df) || !nrow(df)) list() else
  lapply(seq_len(nrow(df)), function(i) lapply(df, function(col) col[[i]]))
# The model's families as one row per explanation: family, name, definition, excludes.
read_codebook <- function(res) {
  out <- bind_rows(lapply(as_rows(res$families), function(f) bind_rows(lapply(as_rows(f$explanations %||% f$outcomes), function(e)
    tibble(family = tolower(one_chr(f$family)), name = tolower(one_chr(e$name)), definition = one_chr(e$definition), excludes = one_chr(e$excludes))))))
  if (!nrow(out)) return(tibble(family = character(), name = character(), definition = character(), excludes = character()))
  out %>% filter(nzchar(name)) %>% mutate(family = ifelse(nzchar(family), family, name))
}

# What breaks the rules, as sentences the model can act on (one per explanation at most).
METHOD_RX <- "^(attempts?|efforts?|interventions?|treatments?|strateg(y|ies)|programs?|measures?) (to|for|that|aimed|against)\\b|\\b(experiment(al)?|survey|correlational|causal|longitudinal|meta-analy\\w*) (evidence|design|stud(y|ies)|effects?)\\b"
codebook_problems <- function(cb, concept_names, frame = CAUSES) {
  why <- rep("", nrow(cb))
  add <- function(i, txt) why[i & why == ""] <<- txt
  add(has_name(cb$name, concept_names), frame$restates)
  add(grepl(METHOD_RX, cb$name, perl = TRUE), frame$attempt)
  add(grepl(frame$catch_all, cb$name, perl = TRUE), "is a catch-all")
  add(lengths(strsplit(cb$name, "\\s+")) > 8, "has a name that is too long")
  add(duplicated(cb$name), paste("has the same name as another", frame$cat))
  add(nchar(cb$definition) < 15, "has no usable definition")
  why
}

codebook_text <- function(cb, with_family = TRUE) paste(sprintf("%s = %s%s: %s%s", cb$code, cb$name,
  if (with_family) paste0(" [", cb$family, "]") else "", cb$definition,
  ifelse(nzchar(cb$excludes), paste0(" Not: ", cb$excludes), "")), collapse = "\n")
cap <- function(x) paste0(toupper(substr(x, 1, 1)), substr(x, 2, nchar(x)))
add_codes <- function(cb) mutate(cb, code = paste0("C", row_number()))

SORT_SYS <- "You are a careful coder applying a codebook for a systematic review. Use only the definitions given."
BOOK_SYS <- "You are an expert in the social and behavioral sciences writing the codebook of a literature review."

# One answer per distinct request, saved in `parts`, so a rerun does not ask again.
# ok: a check of the answer; an answer that fails it is returned but not saved, so the next call asks again (before 0.6.1 an
# empty codebook or an empty list of additions was saved and reused by every retry and every later run).
ask_once <- function(ask, parts, prompt, schema, system, effort = "medium", ok = NULL) {
  f <- NULL
  if (!is.null(parts)) {
    tf <- tempfile(); writeLines(c(system, prompt, if (startsWith(effort, "always_")) effort), tf)
    f <- file.path(parts, paste0(unname(tools::md5sum(tf)), ".json")); unlink(tf)
    if (file.exists(f)) return(read_json(f, simplifyVector = TRUE))
  }
  res <- ask(prompt = prompt, schema = schema, system = system, effort = effort)
  if (!is.null(f) && (is.null(ok) || isTRUE(tryCatch(ok(res), error = function(e) FALSE)))) write_json(res, f, auto_unbox = TRUE)
  res
}
# Asked up to twice: the first answer counts only if it passes `ok`; the second is kept whatever it is, so a rerun asks nothing again.
ask_checked <- function(ask, parts, prompt, schema, system, effort, ok) {
  r <- ask_once(ask, parts, prompt, schema, system, effort, ok = ok)
  if (isTRUE(tryCatch(ok(r), error = function(e) FALSE))) return(r)
  ask_once(ask, parts, prompt, schema, system, effort)
}
has_book <- function(n) function(r) nrow(read_codebook(r)) >= n

MAX_FAMILIES <- 14
make_codebook <- function(items, group, concept, definition, concept_names, ask, parts, show = 4, frame = CAUSES) {
  target <- max(6, min(45, round(nrow(items) / 8)))
  size <- sort(table(group), decreasing = TRUE)
  lines <- vapply(names(size), function(g) {
    x <- items[group == as.integer(g), ]
    sprintf("- %s%s", paste(head(x$text, show), collapse = " | "), if (nrow(x) > show) sprintf(" (+%d more)", nrow(x) - show) else "") }, "")
  Items <- cap(frame$items); a <- paste("an", frame$cat)
  base <- paste0(frame$intro(concept, definition),
    "one group of near-identical ", frame$items, " per line (label: what was studied). Write the codebook for sorting them: ",
    "families of ", frame$cat, ", and within each family the specific ", frame$cats, ".\n\n", frame$rules(concept),
    "- Sizes: about 6-14 families; ", a, " should normally cover ", frame$items, " from several studies, so about ",
    target, " ", frame$cats, " in total.\n",
    "- ", Items, " that fit nothing will be left out later. Do not invent ", a, " for leftovers.\n\n", Items, ":\n", paste(lines, collapse = "\n"))
  cb <- read_codebook(ask_once(ask, parts, base, codebook_schema(frame), BOOK_SYS, BOOK_EFFORT, ok = has_book(2)))
  if (nrow(cb) < 2) stop("the model returned no usable codebook")
  why <- codebook_problems(cb, concept_names, frame)
  too_big <- function(x) nrow(x) > 1.3 * target || n_distinct(x$family) > MAX_FAMILIES
  if (any(why != "") || too_big(cb)) {
    message(sprintf("  %d of %d %s break the rules%s; asking for a corrected codebook", sum(why != ""), nrow(cb), frame$cats,
                    if (too_big(cb)) sprintf(" and there are too many (%d families)", n_distinct(cb$family)) else ""))
    again <- tryCatch(read_codebook(ask_once(ask, parts, paste0(base, "\n\nYour first version was:\n", codebook_text(add_codes(cb)),
      "\n\nFix these and return the whole codebook again:\n", paste(c(sprintf("- '%s' %s", cb$name[why != ""], why[why != ""]),
        if (too_big(cb)) sprintf("- There are %d %s in %d families. Merge those that are close in meaning or cover few %s, down to about %d %s in at most %d families.",
                                 nrow(cb), frame$cats, n_distinct(cb$family), frame$items, target, frame$cats, MAX_FAMILIES)), collapse = "\n")),
      codebook_schema(frame), BOOK_SYS, BOOK_EFFORT, ok = has_book(2))), error = function(e) cb)
    n_bad <- sum(codebook_problems(again, concept_names, frame) != "")
    if (nrow(again) >= 2 && (n_bad <= sum(why != "") || (too_big(cb) && !too_big(again) && n_bad < nrow(again) / 4))) cb <- again
  }
  # What still breaks the rules is not used: its predictors are sorted elsewhere or left out.
  bad <- codebook_problems(cb, concept_names, frame) != ""
  add_codes(cb[!bad, ])
}

# Sort predictors with the codebook: code ("" = fits nothing) and whether more of the predictor
# means less of the explanation. Items the model skips are asked once more.
sort_predictors <- function(items, cb, ask, parts, map_f = lapply, batch = 60, with_family = TRUE, shuffle = FALSE, frame = CAUSES) {
  schema <- obj_schema(list(sorted = list(type = "array", items = obj_schema(list(
    no = list(type = "integer"), code = list(type = "string", description = "A code from the codebook, or 'none'"),
    reversed = list(type = "boolean", description = sprintf("true if MORE of the %s means LESS of the named %s (e.g. 'lack of X' under 'X')", frame$item, frame$cat)))))))
  out <- tibble(no = seq_len(nrow(items)), code = NA_character_, reversed = FALSE)
  book <- if (shuffle) cb[rev(seq_len(nrow(cb))), ] else cb
  for (pass in 1:2) {
    todo <- out$no[is.na(out$code)]
    if (!length(todo)) break
    if (pass == 2) batch <- max(5, batch %/% 2)
    res <- map_f(unname(split(todo, ceiling(seq_along(todo) / batch))), function(nos) {
      r <- ask_once(ask, parts, paste0("Codebook (code = name: definition):\n", codebook_text(book, with_family),
        "\n\nSort each ", frame$item, " below into the one ", frame$cat, " whose DEFINITION it meets. Judge what was studied, not shared words. ",
        "If it meets no definition, answer 'none': a wrong fit is worse than none. Answer for every number.\n\n", cap(frame$items), ":\n",
        paste(sprintf("%d. %s", nos, items$text[nos]), collapse = "\n")), schema, SORT_SYS, "medium",
        ok = function(x) is.data.frame(x$sorted) && nrow(x$sorted) > 0)$sorted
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
add_missing_once <- function(items, s, cb, concept, concept_names, ask, parts, map_f, max_left = 0.1, frame = CAUSES) {
  left <- which(s$code == "" & !s$missing)
  same <- list(s = s, cb = cb, added = 0L)
  if (length(left) < max(5, max_left * nrow(items))) return(same)
  add <- tryCatch(read_codebook(ask_checked(ask, parts, paste0("This codebook sorts ", frame$sorts(concept), ":\n", codebook_text(cb),
    "\n\nThe ", frame$items, " below fit none of its ", frame$cats, ". Add the ", frame$cats, " it misses: ", frame$missing,
    "at least 3 of these ", frame$items, " share. Return ONLY the additions, at most 12; they must not overlap with the codebook or each other. ",
    "Put them in the codebook's own families, by the same name, wherever one fits. ",
    "Leave out ", frame$items, " that are vague, ", frame$vague, ", or share nothing with others.\n\n", frame$rules(concept),
    "\n", cap(frame$items), ":\n", paste("-", items$text[left], collapse = "\n")), codebook_schema(frame), BOOK_SYS, BOOK_EFFORT, ok = has_book(1))),
    error = function(e) { message("  (no additions to the codebook: ", substr(conditionMessage(e), 1, 160), ")"); NULL })
  if (is.null(add) || !nrow(add)) return(same)
  add <- add[codebook_problems(add, concept_names, frame) == "" & !add$name %in% cb$name, ]
  if (!nrow(add)) return(same)
  last <- max(0, suppressWarnings(as.integer(sub("^A", "", grep("^A[0-9]+$", cb$code, value = TRUE)))))
  add$code <- paste0("A", last + seq_len(nrow(add)))
  both <- bind_rows(cb, add)
  s2 <- sort_predictors(items[left, ], both, ask, parts, map_f, frame = frame)
  few <- setdiff(add$code, names(which(table(s2$code) >= 2)))
  s2$code[s2$code %in% few] <- ""
  ok <- !s2$missing                      # unanswered ones keep their "fits none"
  s$code[left[ok]] <- s2$code[ok]; s$reversed[left[ok]] <- s2$reversed[ok]
  message(sprintf("  %d %s fit none; %d %s added, %d still fit none", length(left), frame$items, nrow(add) - length(few), frame$cats, sum(s$code == "")))
  list(s = s, cb = filter(both, !code %in% few), added = nrow(add) - length(few))
}

# Share of a sample (at most `per` predictors per explanation) that lands in the same
# explanation when sorted again, without families and with the codebook in another order.
check_sorting <- function(items, sorted, cb, ask, parts, map_f, codes = cb$code, per = 5, frame = CAUSES) {
  pick <- unlist(lapply(codes, function(cd) { w <- which(sorted$code == cd); if (length(w)) w[unique(round(seq(1, length(w), length.out = min(per, length(w)))))] }))
  if (!length(pick)) return(tibble(code = character(), n = integer(), agree = numeric()))
  pick <- pick[order(items$text[pick])]
  s2 <- sort_predictors(items[pick, ], cb, ask, parts, map_f, with_family = FALSE, shuffle = TRUE, frame = frame)
  tibble(code = sorted$code[pick], same = s2$code == sorted$code[pick], missing = s2$missing) %>% filter(!missing) %>%
    group_by(code) %>% summarise(n = n(), agree = mean(same), .groups = "drop")
}

# Explanations resting on a single study are taken out; their predictors are sorted into the rest.
drop_single <- function(items, s, cb, ask, parts, map_f, frame = CAUSES) {
  studies <- if ("studies" %in% names(items)) items$studies else as.list(items$label)
  n <- vapply(cb$code, function(cd) length(unique(unlist(studies[s$code == cd]))), 1L)
  single <- cb$code[n < 2]
  if (!length(single) || length(single) == nrow(cb)) return(list(s = s, cb = cb, dropped = 0L))
  redo <- which(s$code %in% single); cb <- filter(cb, !code %in% single)
  if (!length(redo)) return(list(s = s, cb = cb, dropped = sum(n == 1)))
  s2 <- sort_predictors(items[redo, ], cb, ask, parts, map_f, frame = frame)
  s$code[redo] <- s2$code; s$reversed[redo] <- s2$reversed; s$missing[redo] <- s2$missing     # unanswered ones are asked again next run
  message(sprintf("  %d %s rested on one study%s; %d of their %d %s sorted elsewhere", sum(n == 1), frame$cats,
                  if (any(n == 0)) sprintf(" and %d on none", sum(n == 0)) else "", sum(s2$code != ""), length(redo), frame$items))
  list(s = s, cb = cb, dropped = sum(n == 1))
}

# Polarity: whether MORE of a sorted item means LESS of what it was sorted under. The sorting answers this in passing, and a
# model may then never say 'reversed' (a slow run of 2026-12-20: none of 1,106, so 'lack of X' counted as X). It is therefore
# asked again on its own, each item against the name and definition; that answer counts where it is given.
polarity_pass <- function(items, s, cb, ask, parts, map_f = lapply, batch = 50, frame = CAUSES) {
  todo <- which(s$code != "" & s$code %in% cb$code)
  none <- list(s = s, asked = 0L, answered = 0L, changed = 0L)
  if (!length(todo)) return(none)
  schema <- obj_schema(list(polarity = list(type = "array", items = obj_schema(list(no = list(type = "integer"),
    direction = list(type = "string", enum = list("same", "reversed"), description = "same: more of the item means more of what it is sorted under; reversed: less of it"))))))
  nm <- cb$name[match(s$code, cb$code)]; df <- cb$definition[match(s$code, cb$code)]
  res <- map_f(unname(split(todo, ceiling(seq_along(todo) / batch))), function(nos) {
    r <- tryCatch(ask_once(ask, parts, paste0("Each ", frame$item, " below was sorted under a named ", frame$cat, ". Say for each whether MORE of the ", frame$item,
      " means MORE of the ", frame$cat, " as it is named (same) or LESS of it (reversed). Reversed are items worded as the lack, the absence, a low level, a reduction ",
      "or the opposite pole of what the ", frame$cat, " names. Judge the wording of the ", frame$item, " against the name and the definition. Answer for every number.\n\n",
      paste(sprintf("%d. %s || sorted under: %s (%s)", nos, items$text[nos], nm[nos], df[nos]), collapse = "\n")), schema, SORT_SYS, "medium",
      ok = function(x) is.data.frame(x$polarity) && nrow(x$polarity) > 0)$polarity, error = function(e) NULL)
    if (!is.data.frame(r) || !all(c("no", "direction") %in% names(r))) return(NULL)
    tibble(no = suppressWarnings(as.integer(r$no)), rev = as.character(r$direction) == "reversed") %>% filter(no %in% nos, !is.na(rev)) %>% distinct(no, .keep_all = TRUE)
  })
  res <- bind_rows(compact(res))
  if (!nrow(res)) return(modifyList(none, list(asked = length(todo))))
  changed <- sum(s$reversed[res$no] != res$rev); s$reversed[res$no] <- res$rev
  message(sprintf("  direction of %d %s checked against their %s: %d reversed (%d differ from the sorting's own answer)", nrow(res), frame$items, frame$cats, sum(res$rev), changed))
  list(s = s, asked = length(todo), answered = nrow(res), changed = changed)
}

# The whole procedure. items: label, text, and optionally studies (a list: the ids that tested it). Returns clusters (family, name, description, agreement)
# and assignments (label, cluster, polarity), with a short account of what was done.
build_clusters <- function(items, concept, definition, concept_names, ask, parts = NULL, map_f = lapply, min_agree = 0.6, frame = CAUSES) {
  grp <- tight_groups(items$text)
  message(sprintf("  %d %s in %d tight groups by %s; writing the codebook", nrow(items), frame$items, n_distinct(grp$group), grp$method))
  cb <- make_codebook(items, grp$group, concept, definition, concept_names, ask, parts, grp$show, frame)
  message(sprintf("  codebook: %d %s in %d families; sorting the %s", nrow(cb), frame$cats, n_distinct(cb$family), frame$items))
  s <- sort_predictors(items, cb, ask, parts, map_f, frame = frame)
  am <- add_missing(items, s, cb, concept, concept_names, ask, parts, map_f, frame = frame)
  s <- am$s; cb <- am$cb
  chk <- check_sorting(items, s, cb, ask, parts, map_f, frame = frame)
  first_agree <- if (nrow(chk)) weighted.mean(chk$agree, chk$n) else NA_real_
  weak <- chk$code[chk$n >= 2 & chk$agree < min_agree]
  n_weak <- length(weak); n_dissolved <- 0L
  if (n_weak) {
    message(sprintf("  second sorting agrees for %.0f%%; redefining %d unclear %s", 100 * first_agree, n_weak, frame$cats))
    mem <- vapply(weak, function(cd) paste0(cd, ": ", paste(head(items$text[s$code == cd], 12), collapse = " | ")), "")
    fix <- tryCatch(read_codebook(ask_checked(ask, parts, paste0("This codebook sorts ", frame$sorts(concept), ":\n", codebook_text(cb), "\n\n",
      frame$rules(concept), "\nTwo coders sorted ", frame$items, " differently for the ", frame$cats, " below. Replace them: sharpen the definition, split one ",
      "into clearer ones, or leave it out if its ", frame$items, " share no common ", frame$common, ". Return ONLY the replacements, not the rest of the codebook; ",
      "they must not overlap with it, belong in its existing families, and each must cover several of these ", frame$items, ".\n\nUnclear ", frame$cats, " and their ", frame$items, ":\n", paste(mem, collapse = "\n")),
      codebook_schema(frame), BOOK_SYS, BOOK_EFFORT, ok = has_book(1))), error = function(e) NULL)
    if (!is.null(fix)) {
      fix <- fix[codebook_problems(fix, concept_names, frame) == "" & !fix$name %in% cb$name[!cb$code %in% weak], ]
      redo <- which(s$code %in% weak)
      fix$code <- if (nrow(fix)) paste0("R", seq_len(nrow(fix))) else character()
      cb <- bind_rows(filter(cb, !code %in% weak), fix)
      s2 <- sort_predictors(items[redo, ], cb, ask, parts, map_f, frame = frame)
      s$code[redo] <- s2$code; s$reversed[redo] <- s2$reversed; s$missing[redo] <- s2$missing
      chk2 <- check_sorting(items, s, cb, ask, parts, map_f, codes = fix$code, frame = frame)
      chk <- bind_rows(filter(chk, !code %in% weak), chk2)
      still <- chk2$code[chk2$n >= 2 & chk2$agree < min_agree]
    } else still <- weak
    n_dissolved <- length(still) + if (is.null(fix)) 0L else max(0L, n_weak - nrow(fix))     # weak ones left out without a replacement count too
    s$code[s$code %in% still] <- ""; cb <- filter(cb, !code %in% still); chk <- filter(chk, !code %in% still)
  }
  ds <- drop_single(items, s, cb, ask, parts, map_f, frame)
  s <- ds$s; cb <- filter(ds$cb, code %in% s$code); chk <- filter(chk, code %in% cb$code)
  pp <- polarity_pass(items, s, cb, ask, parts, map_f, frame = frame); s <- pp$s
  i <- match(s$code, cb$code)
  list(method = paste0("meaning (", grp$method, ") and a codebook"),
       quality = list(predictors = nrow(items), tight_groups = n_distinct(grp$group), explanations = nrow(cb), families = n_distinct(cb$family),
                      ungrouped = sum(is.na(i)), unanswered = sum(s$missing), first_agreement = round(first_agree, 2),
                      agreement = if (nrow(chk)) round(weighted.mean(chk$agree, chk$n), 2) else NA, added = am$added, redefined = n_weak, dissolved = n_dissolved, one_study = ds$dropped,
                      reversed = sum(s$reversed & !is.na(i)), direction_checked = pp$answered, direction_changed = pp$changed),
       clusters = cb %>% transmute(family, name, description = definition, excludes, agreement = round(chk$agree[match(code, chk$code)], 2)),
       assignments = tibble(label = items$label, cluster = coalesce(cb$name[i], NO_FIT), polarity = ifelse(s$reversed & !is.na(i), "reversed", "same")))
}
