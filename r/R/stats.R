# Step 6: each arm against the control, per respondent model. Writes arm_summary.csv, analysis.csv.
# Same formulas as the Python version (computed by hand, so both give identical numbers):
# - design "within": paired t-test on the personas that answered in both arms; Cohen's d_z.
# - design "between": Welch t-test; Cohen's d with the average of the two variances.
# - Holm correction across the arms of one model.
# effect_toward_goal = difference (arm - control), signed so that positive = moved toward the goal.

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

#' t-tests of every arm against the control. Writes analysis.csv and arm_summary.csv.
analyze <- function(run, alpha = 0.05) {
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
      rows[[length(rows) + 1]] <- data.frame(model = model, arm_id = arm, role = roles[[arm]], test = test,
        n_arm = n_a, n_control = n_c, mean_arm = ma, mean_control = mc, diff = res$diff,
        effect_toward_goal = sign * res$diff, ci_low = res$ci_low, ci_high = res$ci_high, se = res$se,
        t = res$t, df = res$df, p = res$p, p_holm = NA_real_, significant = NA, cohens_d = res$cohens_d,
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
