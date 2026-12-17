# Steps 1-5 of the Zeus Protocol. Each step writes a CSV in the run folder (see README).

IDEA_SCORES <- c("originality", "quality", "promise", "soundness", "contribution")
TREAT_SCORES <- c("alignment", "external_validity", "internal_validity", "originality",
                  "contribution", "soundness")

make_messages <- function(run, prompt, values) {
  t <- read_prompt(prompt, run$prompts_dir)
  list(list(role = "system", content = fill(t$system, values)),
       list(role = "user", content = fill(t$user, values)))
}

base_values <- function(run) {
  s <- run$study
  w <- s$treatment_words
  lit <- run$literature_review %||% s$literature_review %||% ""
  if (!nzchar(lit) && !is.null(run$dir)) {
    lit_files <- list.files(run$dir, pattern = "^literature_review.*\\.(md|txt)$", full.names = TRUE)
    if (length(lit_files) > 0) {
      lit <- paste(readLines(lit_files[1], warn = FALSE, encoding = "UTF-8"), collapse = "\n")
    }
  }
  list(study_block = study_block(s), dv_name = s$dv_name, goal = s$goal,
       concept_definition = s$concept_definition, survey_question = s$survey_question,
       literature_review = lit,
       words = round(mean(w)), min_words = w[1], max_words = w[2])
}

#' The run's literature summary (literature_review.md in the run folder), or a placeholder.
literature_review <- function(run) {
  p <- run_path(run, LITERATURE_FILE)
  text <- if (file.exists(p)) trimws(paste(readLines(p, encoding = "UTF-8", warn = FALSE), collapse = "\n")) else ""
  if (!nzchar(text)) {
    warning("no ", LITERATURE_FILE, " in the run folder: the idea prompt says no summary is available")
    return(NO_LITERATURE)
  }
  text
}

idea_text <- function(row) {
  paste0("Title: ", row$title, "\nMechanism: ", row$mechanism, "\n", row$description,
         "\nPredicted direction: ", row$predicted_direction)
}

idea_row <- function(obj, idea_id, rnd, model, call_id) {
  data.frame(idea_id = idea_id, round = rnd, model = model,
             title = trimws(chr(obj$title)), mechanism = trimws(chr(obj$mechanism)),
             description = trimws(chr(obj$description)),
             predicted_direction = tolower(trimws(chr(obj$predicted_direction))),
             call_id = call_id, stringsAsFactors = FALSE)
}

ok_json <- function(rec) {
  if (identical(rec$status, "ok") && !identical(rec$json_valid, FALSE)) extract_json(rec$output) else NULL
}

# --- 1. ideas ---------------------------------------------------------------------------------

valid_idea <- function(idea) {
  if (!is.list(idea)) return(FALSE)
  for (field in c("title", "mechanism", "description", "predicted_direction")) {
    value <- idea[[field]]
    if (!is.character(value) || length(value) != 1L || !nzchar(trimws(value))) return(FALSE)
  }
  if (!tolower(trimws(idea$predicted_direction)) %in% c("increase", "decrease")) return(FALSE)
  text <- trimws(idea$description)
  headings <- gregexpr("\\b(Intuition:|Plan:|Ideal outcome:|Design\\s*:)", text, ignore.case = TRUE, perl = TRUE)
  parts <- regmatches(text, headings, invert = TRUE)[[1]]
  identical(regmatches(text, headings)[[1]], c("Intuition:", "Plan:", "Ideal outcome:")) &&
    !nzchar(parts[1]) && all(nzchar(trimws(parts[-1])))
}

valid_initial_idea <- function(idea) {
  valid_idea(idea) && is.numeric(idea$typicality_prob) && length(idea$typicality_prob) == 1L &&
    isTRUE(idea$typicality_prob >= 0.01 && idea$typicality_prob < 0.15)
}

#' Each model proposes n ideas (per batch). Writes ideas.csv.
generate_ideas <- function(run, models, n = 10, batches = 1, temperature = NULL) {
  base <- base_values(run)
  base$literature_review <- literature_review(run)
  grid <- expand.grid(b = seq_len(batches) - 1, model = models, stringsAsFactors = FALSE)
  jobs <- lapply(seq_len(nrow(grid)), function(i) list(
    model = grid$model[i], stage = "ideas", replicate = grid$b[i], temperature = temperature,
    messages = make_messages(run, "idea_generation", c(base, list(n = n))),
    hint = list(n = n, words = run$study$treatment_words)))
  recs <- chat_many(run, jobs)
  rows <- list()
  for (i in seq_along(recs)) {
    obj <- ok_json(recs[[i]])
    ideas <- obj$ideas
    if (!is.list(ideas)) {
      warning(sprintf("ideas from %s (batch %d) could not be read; see calls.jsonl %s",
                      grid$model[i], grid$b[i], recs[[i]]$call_id)); next
    }
    kept <- 0L
    for (k in seq_len(min(n, length(ideas)))) if (valid_initial_idea(ideas[[k]])) {
      rows[[length(rows) + 1]] <- idea_row(ideas[[k]], sprintf("%s_r0_%d", grid$model[i], grid$b[i] * n + k),
                                           0L, grid$model[i], recs[[i]]$call_id)
      kept <- kept + 1L
    }
    if (kept != n || kept != length(ideas)) {
      warning(sprintf("kept %d/%d ideas from %s (batch %d); see calls.jsonl %s",
                      kept, n, grid$model[i], grid$b[i], recs[[i]]$call_id))
    }
  }
  new <- do.call(rbind, rows) %||% data.frame()
  if (nrow(new)) add_rows(run, "ideas.csv", new, "idea_id")
  message(sprintf("ideas: %d new ideas from %d model(s) -> ideas.csv", nrow(new), length(models)))
  invisible(new)
}

# --- 2. reviews + ranking ---------------------------------------------------------------------

review_row <- function(rec, target_col, target_id, reviewer, rep, fields) {
  obj <- ok_json(rec)
  ok <- is.list(obj) && !is.null(obj$overall) && !is.null(obj$decision)
  if (!ok) obj <- list()
  row <- list()
  row[[target_col]] <- target_id
  row$reviewer <- reviewer
  row$replicate <- rep
  for (f in c(fields, "overall", "confidence")) row[[f]] <- num(obj[[f]])
  row$score <- row$overall * row$confidence
  row$ethics_concern <- as_bool(obj$ethics_concern %||% FALSE)
  row$ethics_notes <- chr(obj$ethics_notes)
  row$decision <- if (ok) tolower(trimws(chr(obj$decision))) else "unreadable"
  row$summary <- chr(obj$summary)
  row$strengths <- chr(obj$strengths)
  row$weaknesses <- chr(obj$weaknesses)
  row$call_id <- rec$call_id
  as.data.frame(row, stringsAsFactors = FALSE)
}

#' Aggregate repeated reviews as in the R script: accept count, then mean overall x confidence.
#' accepted = more than accept_share of the readable reviews say accept, and no ethics flag.
rank_reviews <- function(reviews, target_col, accept_share = 0.5) {
  r <- reviews[reviews$decision != "unreadable", , drop = FALSE]
  ids <- unique(r[[target_col]])
  out <- do.call(rbind, lapply(ids, function(i) {
    g <- r[r[[target_col]] == i, , drop = FALSE]
    d <- data.frame(x = i, n_reviews = nrow(g), n_accept = sum(g$decision == "accept"),
                    mean_score = mean(g$score, na.rm = TRUE), mean_overall = mean(g$overall, na.rm = TRUE),
                    ethics_flags = sum(as_bool(g$ethics_concern)), stringsAsFactors = FALSE)
    names(d)[1] <- target_col
    d
  }))
  ms <- ifelse(is.nan(out$mean_score), NA, out$mean_score)
  accepted <- out$n_accept > accept_share * out$n_reviews & out$ethics_flags == 0
  o <- order(-accepted, -out$n_accept, -ms, na.last = TRUE)
  out <- out[o, , drop = FALSE]
  out$rank <- seq_len(nrow(out))
  out$status <- ifelse(accepted[o], "accepted", "rejected")
  rownames(out) <- NULL
  out
}

#' Every reviewer reviews every idea `replicates` times. Writes idea_reviews.csv, idea_ranking.csv.
review_ideas <- function(run, reviewers, replicates = 5, ideas = NULL, temperature = NULL,
                         skip_self = FALSE, accept_share = 0.5) {
  df <- read_table(run, "ideas.csv")
  if (!nrow(df)) stop("no ideas.csv yet: run generate_ideas first")
  if (!is.null(ideas)) df <- df[df$idea_id %in% ideas, , drop = FALSE]
  base <- base_values(run)
  jobs <- list(); meta <- list()
  for (i in seq_len(nrow(df))) for (rv in reviewers) for (rep in seq_len(replicates)) {
    if (skip_self && rv == df$model[i]) next
    jobs[[length(jobs) + 1]] <- list(model = rv, stage = "idea_review", replicate = rep, temperature = temperature,
      messages = make_messages(run, "idea_review", c(base, list(proposal = idea_text(df[i, ])))))
    meta[[length(meta) + 1]] <- list(id = df$idea_id[i], rv = rv, rep = rep)
  }
  recs <- chat_many(run, jobs)
  new <- do.call(rbind, Map(function(m, rec) review_row(rec, "idea_id", m$id, m$rv, m$rep, IDEA_SCORES), meta, recs))
  allr <- add_rows(run, "idea_reviews.csv", new, c("idea_id", "reviewer", "replicate"))
  ranking <- rank_reviews(allr, "idea_id", accept_share)
  write_table(run, "idea_ranking.csv", ranking)
  message(sprintf("idea reviews: %d reviews (%d unreadable); %d/%d ideas accepted -> idea_ranking.csv",
                  nrow(new), sum(new$decision == "unreadable"), sum(ranking$status == "accepted"), nrow(ranking)))
  invisible(ranking)
}

feedback_blocks <- function(run, ranking) {
  ideas <- read_table(run, "ideas.csv")
  reviews <- read_table(run, "idea_reviews.csv")
  acc <- character(); rej <- character()
  for (i in seq_len(nrow(ranking))) {
    row <- ideas[ideas$idea_id == ranking$idea_id[i], , drop = FALSE]
    if (!nrow(row)) next
    txt <- idea_text(row[1, ])
    if (ranking$status[i] == "accepted") {
      acc <- c(acc, sprintf("%d. %s", length(acc) + 1, txt))
    } else {
      w <- reviews$weaknesses[reviews$idea_id == ranking$idea_id[i] & !is.na(reviews$weaknesses)]
      crit <- if (length(w)) paste(substr(utils::head(w, 2), 1, 300), collapse = " | ") else "no comments"
      rej <- c(rej, sprintf("%d. %s\nReviewers' criticism: %s", length(rej) + 1, txt, crit))
    }
  }
  list(accepted = if (length(acc)) paste(acc, collapse = "\n\n") else "THERE WERE NO GOOD IDEAS",
       rejected = if (length(rej)) paste(rej, collapse = "\n\n") else "NONE")
}

#' Generate one new idea at a time, showing the model the accepted and the rejected ideas (with
#' the reviewers' criticism), review it, and repeat until n_accepted new ideas are accepted or
#' max_attempts is reached (the loop of "S00 - Hackathon - 2025.R").
iterate_ideas <- function(run, model, reviewers, replicates = 5, max_attempts = 3, n_accepted = 1,
                          temperature = NULL, accept_share = 0.5) {
  base <- base_values(run)
  got <- 0; new_ids <- character()
  for (attempt in seq_len(max_attempts)) {
    ranking <- read_table(run, "idea_ranking.csv")
    if (!nrow(ranking)) stop("no idea_ranking.csv yet: run review_ideas first")
    fb <- feedback_blocks(run, ranking)
    rnd <- max(read_table(run, "ideas.csv")$round) + 1
    rec <- chat_many(run, list(list(model = model, stage = "idea_iteration", replicate = attempt - 1,
      temperature = temperature, hint = list(words = run$study$treatment_words),
      messages = make_messages(run, "idea_iteration",
                               c(base, list(accepted_ideas = fb$accepted, rejected_ideas = fb$rejected))))),
      raise_if_all_failed = FALSE)[[1]]
    obj <- ok_json(rec)
    if (!valid_idea(obj)) { warning(sprintf("attempt %d: the new idea could not be read (%s)", attempt, rec$call_id)); next }
    row <- idea_row(obj, sprintf("%s_r%d_1", model, rnd), as.integer(rnd), model, rec$call_id)
    add_rows(run, "ideas.csv", row, "idea_id")
    new_ids <- c(new_ids, row$idea_id)
    ranking <- review_ideas(run, reviewers, replicates, ideas = row$idea_id, temperature = temperature,
                            accept_share = accept_share)
    status <- ranking$status[ranking$idea_id == row$idea_id]
    message(sprintf("iteration %d/%d: %s %s", attempt, max_attempts, row$idea_id, status))
    if (identical(status, "accepted")) { got <- got + 1; if (got >= n_accepted) break }
  }
  if (got < n_accepted) warning(sprintf("reached %d attempts with %d accepted new idea(s)", max_attempts, got))
  ranking <- read_table(run, "idea_ranking.csv")
  invisible(ranking[ranking$idea_id %in% new_ids, , drop = FALSE])
}

# --- 3. treatments ----------------------------------------------------------------------------

#' n_per_idea treatment texts for each of the top_k ideas, a placebo and a true control.
#' Writes treatments.csv.
generate_treatments <- function(run, model, top_k = 3, n_per_idea = 3, ideas = NULL, placebo = TRUE,
                                temperature = NULL) {
  all_ideas <- read_table(run, "ideas.csv")
  if (is.null(ideas)) {
    ranking <- read_table(run, "idea_ranking.csv")
    if (!nrow(ranking)) stop("no idea_ranking.csv yet: run review_ideas first")
    chosen <- utils::head(ranking, top_k)
    if (any(chosen$status != "accepted")) warning("fewer accepted ideas than top_k: also using the best rejected ideas")
    ideas <- chosen$idea_id
  }
  base <- base_values(run)
  jobs <- lapply(ideas, function(i) list(model = model, stage = "treatments", replicate = 0, temperature = temperature,
    hint = list(n = n_per_idea, words = run$study$treatment_words),
    messages = make_messages(run, "treatment_generation",
                             c(base, list(idea = idea_text(all_ideas[all_ideas$idea_id == i, ][1, ]), n = n_per_idea)))))
  if (placebo) jobs[[length(jobs) + 1]] <- list(model = model, stage = "placebo", replicate = 0,
    temperature = temperature, hint = list(words = run$study$treatment_words),
    messages = make_messages(run, "placebo_generation", base))
  recs <- chat_many(run, jobs)
  rows <- list()
  arm <- function(id, type, idea, text, model, call_id)
    data.frame(arm_id = id, arm_type = type, idea_id = idea, text = text,
               n_words = if (nzchar(text)) length(strsplit(trimws(text), "\\s+")[[1]]) else 0L,
               model = model, call_id = call_id, stringsAsFactors = FALSE)
  for (j in seq_along(ideas)) {
    ts <- ok_json(recs[[j]])$treatments
    if (!is.list(ts)) { warning(sprintf("treatments for %s could not be read (%s)", ideas[j], recs[[j]]$call_id)); next }
    for (k in seq_along(ts)) {
      text <- trimws(if (is.list(ts[[k]])) chr(ts[[k]]$text) else chr(ts[[k]]))
      if (!nzchar(text)) next
      rows[[length(rows) + 1]] <- arm(sprintf("%s_t%d", ideas[j], k), "treatment", ideas[j], text, model, recs[[j]]$call_id)
    }
  }
  if (placebo) {
    obj <- ok_json(recs[[length(recs)]])
    if (is.list(obj) && nzchar(chr(obj$text))) rows[[length(rows) + 1]] <-
      arm("placebo", "placebo", NA_character_, trimws(chr(obj$text)), model, recs[[length(recs)]]$call_id)
    else warning("placebo could not be read")
  }
  rows[[length(rows) + 1]] <- arm("control", "control", NA_character_, "", NA_character_, NA_character_)
  new <- do.call(rbind, rows)
  add_rows(run, "treatments.csv", new, "arm_id")
  w <- run$study$treatment_words
  off <- new[new$arm_type != "control" & (new$n_words < w[1] | new$n_words > w[2]), ]
  if (nrow(off)) warning(sprintf("%d text(s) outside %d-%d words: %s", nrow(off), w[1], w[2], paste(off$arm_id, collapse = ", ")))
  message(sprintf("treatments: %d treatments for %d idea(s)%s + control -> treatments.csv",
                  sum(new$arm_type == "treatment"), length(ideas), if (placebo) " + placebo" else ""))
  invisible(new)
}

pairwise_treatment_outcomes <- function(answer) {
  outcomes <- toupper(trimws(c(chr(answer$winner_mechanism), chr(answer$winner_purity), chr(answer$winner))))
  outcomes[!outcomes %in% c("A", "B", "TIE")] <- "UNREADABLE"
  if (any(outcomes == "UNREADABLE")) outcomes[3] <- "UNREADABLE"
  outcomes
}

#' Screen treatments for ethics concerns, then compare the remaining texts in pairs.
review_treatments <- function(run, reviewers, replicates = 2, arms = NULL, temperature = NULL,
                              accept_share = 0.5) {
  t <- read_table(run, "treatments.csv")
  t <- t[t$arm_type == "treatment", , drop = FALSE]
  if (!is.null(arms)) t <- t[t$arm_id %in% arms, , drop = FALSE]
  if (!nrow(t)) stop("no treatment texts found in treatments.csv")
  ideas <- read_table(run, "ideas.csv")
  base <- base_values(run)

  eth_jobs <- list(); eth_meta <- list()
  for (i in seq_len(nrow(t))) for (rv in reviewers) {
    eth_jobs[[length(eth_jobs) + 1]] <- list(
      model = rv, stage = "treatment_ethics", replicate = 1L, temperature = temperature,
      messages = list(
        list(role = "system", content = "You are a research ethics reviewer. Flag texts that use deception, fear-mongering/harm, or invent facts, statistics, studies, named people, or quotes."),
        list(role = "user", content = sprintf(paste0(
          "Text:\n%s\n\nSet ethics_concern to true if you identify any issue, otherwise false. ",
          "Return a JSON object with that boolean field only."), t$text[i]))
      )
    )
    eth_meta[[length(eth_meta) + 1]] <- list(arm_id = t$arm_id[i], reviewer = rv)
  }
  eth_recs <- chat_many(run, eth_jobs, raise_if_all_failed = FALSE)
  ethics <- do.call(rbind, Map(function(m, rec) {
    flag <- ok_json(rec)$ethics_concern
    valid <- identical(flag, TRUE) || identical(flag, FALSE)
    data.frame(arm_id = m$arm_id, reviewer = m$reviewer, replicate = 1L,
               ethics_concern = if (valid) flag else NA,
               decision = if (!valid) "unreadable" else if (flag) "reject" else "accept",
               call_id = rec$call_id, stringsAsFactors = FALSE)
  }, eth_meta, eth_recs))
  add_rows(run, "treatment_ethics_reviews.csv", ethics, c("arm_id", "reviewer", "replicate"))
  t$ethics_flags <- vapply(t$arm_id, function(arm) {
    sum(ethics$decision[ethics$arm_id == arm] == "reject")
  }, integer(1))
  t$n_accept <- vapply(t$arm_id, function(arm) {
    sum(ethics$decision[ethics$arm_id == arm] == "accept")
  }, integer(1))
  t$screened <- t$n_accept == length(reviewers)

  clean <- t[t$screened, , drop = FALSE]
  jobs <- list(); meta <- list()
  for (id in unique(clean$idea_id)) {
    sub <- clean[clean$idea_id == id, , drop = FALSE]
    if (nrow(sub) < 2) next
    idea_str <- idea_text(ideas[ideas$idea_id == id, ][1, ])
    for (a in seq_len(nrow(sub))) for (b in seq_len(nrow(sub))) {
      if (a == b) next
      for (rv in reviewers) for (rep in seq_len(replicates)) {
        jobs[[length(jobs) + 1]] <- list(
          model = rv, stage = "treatment_pairwise_review", replicate = rep, temperature = temperature,
          messages = make_messages(run, "treatment_review", c(base, list(
            idea = idea_str, treatment_a = sub$text[a], treatment_b = sub$text[b]
          )))
        )
        meta[[length(meta) + 1]] <- list(idea_id = id, arm_a = sub$arm_id[a], arm_b = sub$arm_id[b], rv = rv, rep = rep)
      }
    }
  }
  recs <- if (length(jobs)) chat_many(run, jobs, raise_if_all_failed = FALSE) else list()
  # Retry the original judgment only when the response could not be read.
  for (attempt in seq_len(2L)) {
    retry <- which(vapply(recs, function(rec) {
      pairwise_treatment_outcomes(ok_json(rec))[3] == "UNREADABLE"
    }, logical(1)))
    if (!length(retry)) break
    message(sprintf("Retrying %d unreadable treatment comparisons (attempt %d of 2)",
                    length(retry), attempt))
    retry_jobs <- lapply(jobs[retry], function(job) {
      # Offset by the replicate count to keep retries separate from planned judgments.
      job$replicate <- job$replicate + attempt * replicates
      job$messages[[2]]$content <- paste0(job$messages[[2]]$content, "\n\n",
        "Return a single valid JSON object with the four requested keys. ",
        "Use A, B, or TIE in each winner field. Write a short reason without quotation marks, ",
        "parentheses, line breaks, or Markdown fences.")
      job
    })
    recs[retry] <- chat_many(run, retry_jobs, raise_if_all_failed = FALSE)
  }
  new <- do.call(rbind, Map(function(m, rec) {
    obj <- ok_json(rec)
    outcomes <- pairwise_treatment_outcomes(obj)
    data.frame(
      idea_id = m$idea_id, arm_a = m$arm_a, arm_b = m$arm_b, reviewer = m$rv, replicate = m$rep,
      winner_mechanism = outcomes[1], winner_purity = outcomes[2],
      winner = outcomes[3], reason = chr(obj$reason),
      call_id = rec$call_id, stringsAsFactors = FALSE
    )
  }, meta, recs)) %||% data.frame()
  if (nrow(new)) add_rows(run, "treatment_reviews.csv", new, c("arm_a", "arm_b", "reviewer", "replicate"))
  valid <- if (nrow(new)) new[new$winner != "UNREADABLE", , drop = FALSE] else data.frame()

  ranking <- do.call(rbind, lapply(unique(t$idea_id), function(id) {
    sub <- t[t$idea_id == id, , drop = FALSE]
    g <- if (nrow(valid)) valid[valid$idea_id == id, , drop = FALSE] else data.frame()
    res <- do.call(rbind, lapply(seq_len(nrow(sub)), function(k) {
      arm <- sub$arm_id[k]
      as_a <- g[g$arm_a == arm, , drop = FALSE]; as_b <- g[g$arm_b == arm, , drop = FALSE]
      n_m <- nrow(as_a) + nrow(as_b)
      wins <- sum(as_a$winner == "A") + sum(as_b$winner == "B") + 0.5 * sum(c(as_a$winner, as_b$winner) == "TIE")
      usable <- sub$screened[k] && (n_m > 0 || sum(sub$screened) == 1)
      data.frame(arm_id = arm, idea_id = id, n_matches = n_m, wins = wins,
                 mean_score = if (n_m > 0) round(wins / n_m, 4) else NA_real_,
                 ethics_flags = sub$ethics_flags[k], n_accept = sub$n_accept[k],
                 n_reviews = length(reviewers), usable = usable, stringsAsFactors = FALSE)
    }))
    res <- res[order(!res$usable, -res$mean_score, -res$wins, res$arm_id), , drop = FALSE]
    res$rank <- seq_len(nrow(res))
    res$status <- ifelse(res$usable & res$rank == 1, "accepted", "rejected")
    res
  }))

  rownames(ranking) <- NULL
  write_table(run, "treatment_ranking.csv", ranking)
  message(sprintf("treatment review: %d excluded by ethics screen; %d pairwise matches -> treatment_ranking.csv",
                  sum(!t$screened), nrow(new)))
  invisible(ranking)
}

#' Arms for the silicon experiment: per idea the best treatment and (optionally) the worst one,
#' a placebo and the true control. Ethics-flagged texts are never used. Writes design.csv,
#' which you may also edit by hand before simulate_responses().
select_design <- function(run, worst = TRUE, placebo = TRUE) {
  ranking <- read_table(run, "treatment_ranking.csv")
  if (!nrow(ranking)) stop("no treatment_ranking.csv yet: run review_treatments first")
  t <- read_table(run, "treatments.csv")
  usable <- ranking[ranking$usable %||% (ranking$ethics_flags == 0), , drop = FALSE]
  rows <- list()
  for (idea in unique(usable$idea_id)) {
    g <- usable[usable$idea_id == idea, , drop = FALSE]
    g <- g[order(g$rank), , drop = FALSE]
    rows[[length(rows) + 1]] <- data.frame(arm_id = g$arm_id[1], role = "best", idea_id = idea)
    if (worst && nrow(g) > 1) rows[[length(rows) + 1]] <- data.frame(arm_id = g$arm_id[nrow(g)], role = "worst", idea_id = idea)
  }
  if (placebo && "placebo" %in% t$arm_id) rows[[length(rows) + 1]] <- data.frame(arm_id = "placebo", role = "placebo", idea_id = NA)
  rows[[length(rows) + 1]] <- data.frame(arm_id = "control", role = "control", idea_id = NA)
  d <- do.call(rbind, rows)
  d$text <- t$text[match(d$arm_id, t$arm_id)]
  d$text[is.na(d$text)] <- ""
  write_table(run, "design.csv", d)
  message(sprintf("design: %d arms (%s) -> design.csv", nrow(d), paste(unique(d$role), collapse = ", ")))
  invisible(d)
}

# --- 5. silicon sample ------------------------------------------------------------------------

stimulus_block <- function(text) {
  if (is.null(text) || is.na(text) || !nzchar(trimws(text))) return("")
  paste0("Please read the following text carefully.\n\n", trimws(text), "\n\n")
}

respondent_messages <- function(run, persona_text, text) {
  s <- run$study
  opts <- paste(sprintf("%d. %s", seq_along(s$response_options), s$response_options), collapse = "\n")
  make_messages(run, "respondent", list(persona = persona_text, stimulus = stimulus_block(text),
                                        survey_question = s$survey_question, options = opts))
}

#' Silicon respondents answer the survey question in each arm of design.csv.
#' design = "within": every persona answers in every arm (as in the 2025 R script; paired t-tests).
#' design = "between": each persona is randomly assigned to one arm. Writes responses.csv.
#' Each persona gets its own model call (replicate = row number in personas.csv), so two
#' personas with the same attributes answer independently instead of sharing one cached answer.
simulate_responses <- function(run, models, design = "within", seed = 1, temperature = NULL) {
  if (!design %in% c("within", "between")) stop("design must be 'within' or 'between'")
  personas <- read_table(run, "personas.csv")
  arms <- read_table(run, "design.csv")
  if (!nrow(personas) || !nrow(arms)) stop("need personas.csv (sample_personas) and design.csv (select_design)")
  arms$text[is.na(arms$text)] <- ""
  np <- nrow(personas); na <- nrow(arms)
  if (design == "within") {
    pairs <- data.frame(p = rep(seq_len(np), each = na), a = rep(seq_len(na), times = np))
  } else {
    ord <- rep(seq_len(na), each = ceiling(np / na))
    ord <- with_seed(seed, sample(ord))
    pairs <- data.frame(p = seq_len(np), a = ord[seq_len(np)])
  }
  texts <- vapply(seq_len(np), function(i) render_persona(personas[i, , drop = FALSE], run$study), "")
  jobs <- list(); meta <- list()
  for (model in models) for (r in seq_len(nrow(pairs))) {
    # replicate = persona row (1-based, as in Python): identical persona texts must not share
    # one cached answer, or the t-tests count copies as independent respondents.
    jobs[[length(jobs) + 1]] <- list(model = model, stage = "respondent", replicate = pairs$p[r], temperature = temperature,
      hint = list(n_options = length(run$study$response_options)),
      messages = respondent_messages(run, texts[pairs$p[r]], arms$text[pairs$a[r]]))
    meta[[length(meta) + 1]] <- c(model = model, p = pairs$p[r], a = pairs$a[r])
  }
  message(sprintf("simulate: %d respondent calls (%d personas x %d arm(s) x %d model(s))", length(jobs), np,
                  if (design == "within") na else 1L, length(models)))
  recs <- chat_many(run, jobs)
  rows <- do.call(rbind, Map(function(m, rec) {
    p <- as.integer(m[["p"]]); a <- as.integer(m[["a"]])
    code <- if (identical(rec$status, "ok")) parse_answer(rec$output, run$study$response_options) else NA_integer_
    data.frame(persona_id = personas$persona_id[p], arm_id = arms$arm_id[a], role = arms$role[a],
               model = m[["model"]], design = design, code = code,
               status = if (is.na(code)) "failed" else "ok", raw = rec$output %||% NA_character_,
               call_id = rec$call_id, stringsAsFactors = FALSE)
  }, meta, recs))
  add_rows(run, "responses.csv", rows, c("persona_id", "arm_id", "model"))
  message(sprintf("responses: %d ok, %d failed -> responses.csv", sum(rows$status == "ok"), sum(rows$status == "failed")))
  invisible(rows)
}
