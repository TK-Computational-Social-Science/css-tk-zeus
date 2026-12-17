# clustering.R -- group short text labels (such as predictor names) into clusters of related ones.
#
# Labels are turned into vectors and grouped with hierarchical clustering (Ward's method on
# normalized vectors, i.e. by cosine similarity). Vectors come from the embedding endpoint in
# llm_endpoints.json if one is configured and answers; otherwise from a local TF-IDF over the
# labels' words, which needs no API at all. Either way the grouping takes seconds.
#
# Usage: source("R/llm.R"); source("R/clustering.R")

# Embeddings for texts (OpenAI-compatible /embeddings), 100 per request; NULL if not configured
# or if any request fails (the caller then uses tfidf_vectors()).
embed_texts <- function(texts) {
  if (is.null(LLM_EMBED) || identical(Sys.getenv("LLM_MOCK"), "1")) return(NULL)
  url <- paste0(sub("/+$", "", LLM_EMBED$link), "/embeddings")
  out <- tryCatch({
    rows <- lapply(split(texts, ceiling(seq_along(texts) / 100)), function(chunk) {
      .rate_gate(paste0("embed_", gsub("[^A-Za-z0-9]", "", url)))
      h <- curl::new_handle(url = url, post = TRUE, timeout = 120, connecttimeout = 20,
                            postfields = as.character(toJSON(list(model = LLM_EMBED$model, input = as.list(chunk)), auto_unbox = TRUE)))
      curl::handle_setheaders(h, Authorization = paste("Bearer", LLM_EMBED$key), `Content-Type` = "application/json")
      r <- curl::curl_fetch_memory(url, handle = h)
      if (r$status_code != 200) stop("HTTP ", r$status_code)
      d <- fromJSON(rawToChar(r$content), simplifyVector = FALSE)$data
      d <- d[order(vapply(d, function(x) x$index %||% 0L, 1L))]
      do.call(rbind, lapply(d, function(x) unlist(x$embedding)))
    })
    do.call(rbind, rows)
  }, error = function(e) { message("  embeddings unavailable (", conditionMessage(e), "); using text similarity"); NULL })
  if (!is.null(out) && nrow(out) != length(texts)) return(NULL)
  out
}

# TF-IDF vectors over the labels' words (lowercase, crude stemming, stop words dropped).
tfidf_vectors <- function(texts) {
  stop_words <- c("of", "the", "and", "or", "in", "on", "to", "a", "an", "for", "with", "by", "vs", "from", "as", "at", "its")
  toks <- lapply(strsplit(tolower(gsub("[^A-Za-z ]", " ", texts)), "\\s+"), function(w) {
    w <- w[nzchar(w) & !w %in% stop_words]
    w <- sub("(ies|es|s|ing|ed|ation|ment)$", "", w)
    w[nzchar(w)]                       # the "s" of "party's" leaves nothing
  })
  vocab <- sort(unique(unlist(toks)))
  m <- matrix(0, length(texts), length(vocab), dimnames = list(NULL, vocab))
  for (i in seq_along(toks)) for (w in toks[[i]]) m[i, w] <- m[i, w] + 1
  idf <- log((1 + length(texts)) / (1 + colSums(m > 0))) + 1
  sweep(m, 2, idf, `*`)
}

# Cluster ids for texts: about one cluster per `per_cluster` labels, between 2 and `max_k`.
cluster_texts <- function(texts, per_cluster = 15, max_k = 30) {
  n <- length(texts)
  if (n < 3) return(list(cluster = rep(1L, n), method = "single group"))
  m <- embed_texts(texts)
  method <- if (is.null(m)) "text similarity (TF-IDF)" else paste("embeddings:", LLM_EMBED$model)
  if (is.null(m)) m <- tfidf_vectors(texts)
  nrm <- sqrt(rowSums(m^2)); nrm[nrm == 0] <- 1
  m <- m / nrm
  k <- max(2, min(max_k, round(n / per_cluster), n - 1))
  hc <- hclust(dist(m), method = "ward.D2")
  list(cluster = as.integer(cutree(hc, k)), method = method)
}
