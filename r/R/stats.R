# Step 6: each arm against the control, per respondent model. Writes arm_summary.csv, analysis.csv.
# Same formulas as the Python version (computed by hand, so both give identical numbers):
# - design "within": paired t-test on the personas that answered in both arms; Cohen's d_z.
# - design "between": Welch t-test; Cohen's d with the average of the two variances.
# - Holm correction across the arms of one model.
# effect_toward_goal = difference (arm - control), signed so that positive = moved toward the goal.
# Bayes factors (Dienes 2019): H1 = half-normal(0, scale) on effect_toward_goal in raw answer-scale
# points, scale = room_to_move / 2 (room to move = distance from the control mean to the end of the
# scale in the direction of the goal); normal likelihood. bf > 3: evidence for H1, bf < 1/3: for H0,
# otherwise insensitive. rr_low / rr_high: robustness region. bf_idea: scale = the idea's max_effect / 2.
# See the Python docstring of stats.py for the details; both give identical numbers.

sd1 <- function(x) if (length(x) > 1) stats::sd(x) else NA_real_
na_test <- function(diff) list(diff = diff, se = NA_real_, t = NA_real_, df = NA_real_, p = NA_real_,
                               ci_low = NA_real_, ci_high = NA_real_, cohens_d = NA_real_)

welch_test <- function(a, b) {
  na <- length(a); nb <- length(b)
  diff <- if (na && nb) mean(a) - mean(b) else NA_real_
  va <- sd1(a)^2; vb <- sd1(b)^2
  se <- if (na > 1 && nb > 1) sqrt(va / na + vb / nb) else NA_real_
  if (is.na(se) || se == 0) return(na_test(diff))
  df <- (va / na + vb / nb)^2 / ((va / na)^2 / (na - 1) + (vb / nb)^2 / (nb - 1))
  t <- diff / se; q <- stats::qt(0.975, df); pooled <- sqrt((va + vb) / 2)
  list(diff = diff, se = se, t = t, df = df, p = 2 * stats::pt(-abs(t), df),
       ci_low = diff - q * se, ci_high = diff + q * se, cohens_d = if (pooled > 0) diff / pooled else NA_real_)
}

paired_test <- function(d) {
  n <- length(d); diff <- if (n) mean(d) else NA_real_; s <- sd1(d)
  if (n < 2 || is.na(s) || s == 0) return(na_test(diff))
  se <- s / sqrt(n); t <- diff / se; df <- n - 1; q <- stats::qt(0.975, df)
  list(diff = diff, se = se, t = t, df = df, p = 2 * stats::pt(-abs(t), df),
       ci_low = diff - q * se, ci_high = diff + q * se, cohens_d = diff / s)
}

log_bf_half_normal <- function(obs, se, scale) {
  if (any(is.na(c(obs, se, scale))) || se <= 0 || scale <= 0) return(NA_real_)
  tot <- sqrt(scale^2 + se^2)
  m <- obs * scale^2 / tot^2; v <- scale * se / tot
  log(2) + stats::dnorm(obs, 0, tot, log = TRUE) + stats::pnorm(m / v, log.p = TRUE) -
    stats::dnorm(obs, 0, se, log = TRUE)
}

bf_conclusion <- function(log_bf, threshold = 3) {
  if (is.na(log_bf)) return("")
  if (log_bf > log(threshold)) return("H1")
  if (log_bf < -log(threshold)) return("H0")
  "insensitive"
}

robustness_region <- function(obs, se, scale, room, threshold = 3) {
  if (any(is.na(c(obs, se, scale, room))) || room <= 0) return(c(NA_real_, NA_real_))
  target <- bf_conclusion(log_bf_half_normal(obs, se, scale), threshold)
  grid <- room * (1:200) / 100
  same <- vapply(grid, function(g) bf_conclusion(log_bf_half_normal(obs, se, g), threshold) == target, logical(1))
  i <- which.min(abs(grid - scale))
  if (!same[i]) return(c(NA_real_, NA_real_))
  lo <- i; hi <- i
  while (lo > 1 && same[lo - 1]) lo <- lo - 1
  while (hi < length(grid) && same[hi + 1]) hi <- hi + 1
  c(if (lo == 1) 0 else grid[lo], if (hi == length(grid)) Inf else grid[hi])
}

room_to_move <- function(mean_control, sign, n_options) {
  if (is.na(mean_control)) return(NA_real_)
  if (sign > 0) n_options - mean_control else mean_control - 1
}

bayes_cols <- function(obs, se, room, idea_max, threshold) {
  scale <- if (!is.na(room) && room > 0) room / 2 else NA_real_
  lb <- log_bf_half_normal(obs, se, scale)
  rr <- robustness_region(obs, se, scale, room, threshold)
  lbi <- if (!is.na(idea_max)) log_bf_half_normal(obs, se, idea_max / 2) else NA_real_
  ex <- function(x) if (is.na(x)) NA_real_ else if (x > 700) Inf else exp(x)
  list(room_to_move = room, h1_scale = scale, bf = ex(lb), log10_bf = lb / log(10),
       bf_conclusion = bf_conclusion(lb, threshold), rr_low = rr[1], rr_high = rr[2],
       idea_max_effect = idea_max, bf_idea = ex(lbi))
}

idea_max_effects <- function(run) {
  d <- read_table(run, "design.csv"); ideas <- read_table(run, "ideas.csv")
  if (!nrow(d) || !nrow(ideas) || !"max_effect" %in% names(ideas) || !"idea_id" %in% names(d))
    return(numeric(0))
  mx <- suppressWarnings(as.numeric(ideas$max_effect)); names(mx) <- ideas$idea_id
  out <- vapply(seq_len(nrow(d)), function(i) {
    id <- d$idea_id[i]
    if (is.na(id) || !id %in% names(mx)) NA_real_ else unname(mx[[id]])
  }, numeric(1))
  names(out) <- d$arm_id
  out
}

#' t-tests and Bayes factors of every arm against the control. Writes analysis.csv and arm_summary.csv.
analyze <- function(run, alpha = 0.05, bf_threshold = 3) {
  r <- read_table(run, "responses.csv")
  if (!nrow(r)) stop("no responses.csv yet: run simulate_responses first")
  sign <- goal_sign(run$study)
  ok <- r[r$status == "ok", , drop = FALSE]
  ok$code <- as.numeric(ok$code)
  roles <- r$role[match(unique(r$arm_id), r$arm_id)]; names(roles) <- unique(r$arm_id)
  arm_order <- unique(r$arm_id)

  keys <- unique(r[c("model", "arm_id")])
  summary <- do.call(rbind, lapply(seq_len(nrow(keys)), function(i) {
    g <- r[r$model == keys$model[i] & r$arm_id == keys$arm_id[i], , drop = FALSE]
    x <- as.numeric(g$code[g$status == "ok"]); n <- length(x)
    m <- if (n) mean(x) else NA_real_; s <- sd1(x)
    se <- if (n > 1) s / sqrt(n) else NA_real_; q <- if (n > 1) stats::qt(0.975, n - 1) else NA_real_
    data.frame(model = keys$model[i], arm_id = keys$arm_id[i], role = roles[[keys$arm_id[i]]], n = n,
               n_failed = nrow(g) - n, mean = m, sd = s, se = se, ci_low = m - q * se, ci_high = m + q * se,
               stringsAsFactors = FALSE)
  }))
  write_table(run, "arm_summary.csv", summary)

  tr <- read_table(run, "treatment_ranking.csv")
  idea_max <- idea_max_effects(run)
  n_options <- length(run$study$response_options)
  rows <- list()
  for (model in unique(ok$model)) {
    g <- ok[ok$model == model, , drop = FALSE]
    design <- r$design[r$model == model][1]
    ctrl <- g[g$arm_id == "control", , drop = FALSE]
    if (!nrow(ctrl)) stop("model ", model, ": no control responses")
    for (arm in setdiff(arm_order, "control")) {
      a <- g[g$arm_id == arm, , drop = FALSE]
      if (design == "within") {
        m <- merge(a[c("persona_id", "code")], ctrl[c("persona_id", "code")], by = "persona_id", suffixes = c("_a", "_c"))
        res <- paired_test(m$code_a - m$code_c)
        n_a <- n_c <- nrow(m)
        ma <- if (nrow(m)) mean(m$code_a) else NA_real_; mc <- if (nrow(m)) mean(m$code_c) else NA_real_
        test <- "paired t-test"
      } else {
        res <- welch_test(a$code, ctrl$code)
        n_a <- nrow(a); n_c <- nrow(ctrl); ma <- mean(a$code); mc <- mean(ctrl$code)
        test <- "Welch t-test"
      }
      rs <- if (nrow(tr) && arm %in% tr$arm_id) tr$mean_score[tr$arm_id == arm][1] else NA_real_
      im <- if (arm %in% names(idea_max)) idea_max[[arm]] else NA_real_
      b <- bayes_cols(sign * res$diff, res$se, room_to_move(mc, sign, n_options), im, bf_threshold)
      rows[[length(rows) + 1]] <- data.frame(model = model, arm_id = arm, role = roles[[arm]], test = test,
        n_arm = n_a, n_control = n_c, mean_arm = ma, mean_control = mc, diff = res$diff,
        effect_toward_goal = sign * res$diff, ci_low = res$ci_low, ci_high = res$ci_high, se = res$se,
        t = res$t, df = res$df, p = res$p, p_holm = NA_real_, significant = NA, cohens_d = res$cohens_d,
        room_to_move = b$room_to_move, h1_scale = b$h1_scale, bf = b$bf, log10_bf = b$log10_bf,
        bf_conclusion = b$bf_conclusion, rr_low = b$rr_low, rr_high = b$rr_high,
        idea_max_effect = b$idea_max_effect, bf_idea = b$bf_idea,
        review_score = rs, stringsAsFactors = FALSE)
    }
  }
  out <- do.call(rbind, rows)
  if (!is.null(out) && nrow(out)) {
    for (model in unique(out$model)) {
      i <- out$model == model
      out$p_holm[i] <- stats::p.adjust(out$p[i], method = "holm")
    }
    out$significant <- out$p_holm < alpha
    best <- out[out$role == "best" & !is.na(out$review_score) & !is.na(out$effect_toward_goal), ]
    if (nrow(best) >= 3 && stats::sd(best$review_score) > 0 && stats::sd(best$effect_toward_goal) > 0)
      message(sprintf("correlation review score vs effect (best arms): %.2f", stats::cor(best$review_score, best$effect_toward_goal)))
  } else out <- data.frame()
  write_table(run, "analysis.csv", out)
  message(sprintf("analysis: %d comparisons with control -> analysis.csv, arm_summary.csv", nrow(out)))
  invisible(out)
}
