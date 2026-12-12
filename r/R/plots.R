# Step 6b: figures in <run>/plots/ (same three figures as the Python version).

ROLE_COLORS <- c(control = "#555555", placebo = "#9e9e9e", best = "#1f77b4", worst = "#d62728")

#' Mean answer by arm, effect vs control, answer distribution. Returns the file paths.
plot_results <- function(run) {
  summ <- read_table(run, "arm_summary.csv"); an <- read_table(run, "analysis.csv")
  resp <- read_table(run, "responses.csv")
  if (!nrow(summ)) stop("run analyze first")
  out <- run_path(run, "plots"); dir.create(out, showWarnings = FALSE)
  nm <- length(unique(summ$model)); h <- 1 + 2.6 * nm
  lab <- function(a, r) factor(paste0(a, " (", r, ")"), levels = rev(unique(paste0(a, " (", r, ")"))))
  files <- character()

  summ$label <- lab(summ$arm_id, summ$role)
  p1 <- ggplot2::ggplot(summ, ggplot2::aes(x = .data$mean, y = .data$label, colour = .data$role)) +
    ggplot2::geom_point(size = 2.5) +
    ggplot2::geom_errorbarh(ggplot2::aes(xmin = .data$ci_low, xmax = .data$ci_high), height = 0) +
    ggplot2::scale_colour_manual(values = ROLE_COLORS) + ggplot2::facet_wrap(~model, ncol = 1) +
    ggplot2::labs(x = "answer code", y = NULL, title = "Mean answer by arm, 95% CI") + ggplot2::theme_minimal()
  files <- c(files, file.path(out, "means_by_arm.png"))
  ggplot2::ggsave(files[length(files)], p1, width = 9, height = h, dpi = 150)

  if (nrow(an)) {
    sg <- goal_sign(run$study)
    an$label <- lab(an$arm_id, an$role)
    an$lo <- pmin(sg * an$ci_low, sg * an$ci_high); an$hi <- pmax(sg * an$ci_low, sg * an$ci_high)
    an$star <- ifelse(as_bool(an$significant), "*", "")
    p2 <- ggplot2::ggplot(an, ggplot2::aes(x = .data$effect_toward_goal, y = .data$label, fill = .data$role)) +
      ggplot2::geom_col(alpha = 0.8) +
      ggplot2::geom_errorbarh(ggplot2::aes(xmin = .data$lo, xmax = .data$hi), height = 0) +
      ggplot2::geom_text(ggplot2::aes(x = .data$hi, label = .data$star), hjust = -0.3) +
      ggplot2::geom_vline(xintercept = 0) + ggplot2::scale_fill_manual(values = ROLE_COLORS) +
      ggplot2::facet_wrap(~model, ncol = 1) +
      ggplot2::labs(x = paste0("difference in answer code, signed so that > 0 = toward '", run$study$goal, "'"),
                    y = NULL, title = "Effect vs control toward the goal, 95% CI (* Holm p < .05)") +
      ggplot2::theme_minimal()
    files <- c(files, file.path(out, "effects_vs_control.png"))
    ggplot2::ggsave(files[length(files)], p2, width = 9, height = h, dpi = 150)
  }

  ok <- resp[resp$status == "ok", , drop = FALSE]
  ok$code <- factor(ok$code, levels = seq_along(run$study$response_options))
  ok$arm_id <- factor(ok$arm_id, levels = rev(unique(ok$arm_id)))
  p3 <- ggplot2::ggplot(ok, ggplot2::aes(y = .data$arm_id, fill = .data$code)) +
    ggplot2::geom_bar(position = "fill") + ggplot2::scale_fill_brewer(palette = "RdBu", name = "code") +
    ggplot2::facet_wrap(~model, ncol = 1) +
    ggplot2::labs(x = "share", y = NULL, title = "Answer distribution by arm") + ggplot2::theme_minimal()
  files <- c(files, file.path(out, "answer_distribution.png"))
  ggplot2::ggsave(files[length(files)], p3, width = 9, height = h, dpi = 150)
  message(sprintf("plots: %d figures -> %s", length(files), out))
  invisible(files)
}
utils::globalVariables(".data")
