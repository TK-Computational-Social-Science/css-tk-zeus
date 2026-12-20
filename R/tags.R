# tags.R -- OpenAlex tags and meaning search (shared by all steps)
#
# The name searches find papers that contain an exact phrase. A subject without a settled name is found
# badly that way. So for each frame (a subject seen broadly or as a property of individual persons, or the
# relationship between predictor and outcome) the model writes titles of papers that could exist, with a
# one-sentence abstract. OpenAlex tags each with its keywords and topics (/text), and the tags that come
# back for several titles are kept. They are used in three ways:
#   names    the kept keywords, their alternative names and the keywords of the kept topics are put to the
#            model as candidate search names; the steps' existing checks against titles and counts decide
#   tags     works that carry a kept topic and a kept keyword, the most cited per keyword
#   meaning  the works closest in meaning to each made-up title (search.semantic, 50 each)
# This adds to the name searches and replaces none of them. Every call is optional (oa_try): without a
# key, with a spent budget or with the endpoint gone, the steps run on the name searches alone and say so.
#
# Cost (2026-12-19): $0.01 per tagged title, $0.001 per meaning search, $0.0001 per page of works; a free
# key has $1 a day. tags.json is copied by LIT_SHARE (same tier only), so a trial and its full run pay for the tagging once.
#
# Usage: source R/llm.R and R/openalex.R first.
#   tg <- tag_frame(out, "outcome_broad", subject = "...", frame = TAG_FRAMES$broad)
#   p  <- tag_papers(tg)          # table of papers, found_by "tags" or "meaning", with oa_id

TAG_TITLES     <- 6        # made-up titles per frame
TAG_MIN_TITLES <- 2        # a tag is kept when this many titles got it ...
TAG_MIN_SCORE  <- 0.6      # ... or one title got it with at least this score
TAG_GENERIC    <- 1e6      # keywords on more works than this say nothing about a subject ("adults")
TAG_MAX_WORKS  <- 600      # works taken by tag per frame, spread evenly over the kept keywords
TAG_MAX_NAMES <- 10       # candidate names per frame put to the name checks (each costs searches)
TAG_NAME_SCORE <- 0.9     # a keyword only one title got is a candidate name from this score
TAG_MAX_KEYWORDS <- 10     # kept keywords per frame, the most supported first

# What the titles of each frame are to be about. No topic words: the subject is given by the caller.
TAG_FRAMES <- list(
  broad = paste("the subject as research in ANY tradition treats it: theoretical and conceptual work, qualitative studies,",
                "historical or institutional accounts, reviews and quantitative studies, at any level (persons, groups, organizations, societies)"),
  narrow = paste("the subject as a property of individual persons that can be measured: empirical studies of what it is related to,",
                 "what changes it and what it changes"),
  relation = paste("the relationship itself: empirical studies that test whether the predictor changes the outcome in individual persons,",
                   "with different designs (experiment, panel survey, natural experiment) and different names for both"))

tags_possible <- function() !identical(Sys.getenv("OFFLINE"), "1") && !identical(Sys.getenv("LIT_TAGS"), "0") && oa_available()

# One text tagged by OpenAlex: its keywords and topics, each with a score.
oa_tag_text <- function(title, abstract = NULL) {
  txt <- substr(title, 1, 400); abstract <- if (!is.null(abstract) && !is.na(abstract)) substr(abstract, 1, 1500) else NULL
  d <- oa_request("/text", compact(list(title = txt, abstract = abstract)))
  if (is.null(d$meta$cost_usd)) OA_STATUS$cost <- OA_STATUS$cost + 0.01      # /text does not report its cost
  list(keywords = map_dfr(d$keywords %||% list(), ~ tibble(id = sub(".*/", "", .x$id), name = .x$display_name %||% "", score = as.numeric(.x$score %||% 0))),
       topics   = map_dfr(d$topics %||% list(),   ~ tibble(id = oa_short_id(.x$id), name = .x$display_name %||% "", score = as.numeric(.x$score %||% 0),
                                                           subfield = .x$subfield$display_name %||% NA_character_)))
}

# Adds up the tags of several texts (pure logic): a tag is kept when at least `min_titles` texts got it or
# one got it with `min_score`. Returns id, name, n_titles, score (the highest), most supported first.
add_up_tags <- function(tagged, min_titles = TAG_MIN_TITLES, min_score = TAG_MIN_SCORE) {
  all <- bind_rows(tagged)
  if (!nrow(all)) return(tibble(id = character(), name = character(), n_titles = integer(), score = numeric()))
  all %>% group_by(id) %>% summarise(name = first(name), n_titles = n(), score = max(score), across(any_of("subfield"), first), .groups = "drop") %>%
    filter(n_titles >= min_titles | score >= min_score) %>% arrange(desc(n_titles), desc(score))
}

# The tags of a frame: titles from the model, tagged by OpenAlex, added up, with the alternative names of
# the kept keywords and the keywords and neighbours of the kept topics. Saved in <out>/tags.json per frame
# and reused while `subject` and the frame are unchanged. A frame whose tagging did not get through keeps
# its titles and is tagged again in the next run. Returns NULL when tagging is not possible at all.
tag_frame <- function(out, key, subject, frame, n = TAG_TITLES) {
  path <- file.path(out, "tags.json")
  all <- if (file.exists(path)) read_json(path, simplifyVector = TRUE) else
    list(note = paste("Made-up paper titles written by a language model, and the keywords and topics OpenAlex gave them.",
                      "Reused while 'based_on' is unchanged; delete a frame to make it again."), frames = list())
  basis <- list(subject = subject, frame = frame, n = n)
  fr <- all$frames[[key]]
  if (!is.null(fr) && !same_json(fr$based_on, basis)) fr <- NULL
  if (!is.null(fr) && isTRUE(fr$tagged)) return(fr)
  if (!tags_possible()) return(fr)
  save <- function(fr) { all$frames[[key]] <- fr; write_json(all, path, pretty = TRUE, auto_unbox = TRUE); fr }
  if (is.null(fr)) {
    res <- tryCatch(llm_json(
      system = "You are an expert research librarian in the social and behavioral sciences.",
      prompt = paste0("A literature search looks for published work by the keywords a bibliographic database gives to papers. To learn which ",
        "keywords the relevant papers carry, write ", n, " titles of papers that could well exist, each with a one-sentence abstract.\n\n",
        subject, "\n\nThe titles are to cover ", frame, ".\n\nRules: realistic academic titles as journals print them; vary the wording and use the ",
        "different names researchers give to the same things, so that the titles do not all repeat one phrase; each abstract one plain sentence ",
        "on what the paper does. Do not name real authors or journals."),
      schema = obj_schema(list(titles = list(type = "array", items = obj_schema(list(title = list(type = "string"), abstract = list(type = "string")))))),
      effort = "medium"), error = function(e) { message("  no titles for the tags (", conditionMessage(e), ")"); NULL })
    tt <- if (is.null(res)) list() else if (is.data.frame(res$titles)) lapply(seq_len(nrow(res$titles)), function(i) as.list(res$titles[i, , drop = FALSE])) else res$titles
    tt <- keep(tt, ~ is.character(.x$title) && nchar(.x$title) >= 20)
    if (!length(tt)) return(NULL)
    fr <- save(list(based_on = basis, made = format(Sys.time(), "%Y-%m-%d %H:%M"), model = attr(res, "model") %||% LLM_MODEL, tagged = FALSE,
                    titles = tibble(title = map_chr(tt, "title"), abstract = map_chr(tt, ~ as.character(.x$abstract %||% "")))))
  }
  titles <- as_tibble(fr$titles)
  tagged <- oa_try(map2(titles$title, titles$abstract, oa_tag_text), NULL)
  if (is.null(tagged)) return(fr)
  kw <- add_up_tags(map(tagged, "keywords")); tp <- head(add_up_tags(map(tagged, "topics")), 4)
  # Alternative names and size of each keyword (free lookups); generic keywords are dropped.
  kw$works <- NA_integer_; kw$alternatives <- ""
  for (i in seq_len(nrow(kw))) {
    k <- oa_try(oa_request(paste0("/keywords/", kw$id[i]), list(select = "id,display_name_alternatives,works_count")), NULL)
    if (is.null(k)) next
    kw$works[i] <- as.integer(k$works_count %||% NA); kw$alternatives[i] <- paste(unlist(k$display_name_alternatives), collapse = "; ")
  }
  generic <- kw$name[!is.na(kw$works) & kw$works > TAG_GENERIC]
  kw <- head(filter(kw, is.na(works) | works <= TAG_GENERIC), TAG_MAX_KEYWORDS)
  tp$keywords <- ""; tp$siblings <- ""
  for (i in seq_len(nrow(tp))) {
    t <- oa_try(oa_request(paste0("/topics/", tp$id[i]), list(select = "id,keywords,siblings")), NULL)
    if (is.null(t)) next
    tp$keywords[i] <- paste(map_chr(t$keywords %||% list(), ~ if (is.list(.x)) .x$display_name %||% "" else as.character(.x)), collapse = "; ")
    tp$siblings[i] <- paste(head(map_chr(t$siblings %||% list(), ~ .x$display_name %||% ""), 12), collapse = "; ")
  }
  message(sprintf("  tags (%s): %d keywords (%s), %d topics (%s)", key, nrow(kw), paste(head(kw$name, 6), collapse = "; "), nrow(tp), paste(tp$name, collapse = "; ")))
  fr$tagged <- TRUE; fr$tagged_at <- format(Sys.time(), "%Y-%m-%d %H:%M")
  fr$keywords <- kw; fr$topics <- tp; fr$generic_dropped <- I(generic)
  save(fr)
}

split_names <- function(x) { x <- trimws(unlist(strsplit(paste(x, collapse = "; "), ";", fixed = TRUE))); unique(tolower(x[nzchar(x)])) }
tag_keywords <- function(tg) if (is.null(tg) || is.null(tg$keywords) || !NROW(tg$keywords)) tibble(id = character(), name = character()) else as_tibble(tg$keywords)
tag_topics   <- function(tg) if (is.null(tg) || is.null(tg$topics) || !NROW(tg$topics)) tibble(id = character(), name = character()) else as_tibble(tg$topics)

# Candidate search names from the tags: the kept keywords and their alternative names, 1 to 4 words.
# Candidates only; the steps check them against the titles and counts they find.
tag_names <- function(tg, with_topic_keywords = FALSE, max = TAG_MAX_NAMES) {
  kw <- tag_keywords(tg); tp <- tag_topics(tg)
  # Only keywords several titles agree on, or one title got with near certainty: a keyword one title happened
  # to get ("media companies") is not a name of the subject. Each keyword is followed by its alternatives.
  if (nrow(kw) && !is.null(kw$n_titles)) kw <- kw[kw$n_titles >= TAG_MIN_TITLES | (kw$score %||% 0) >= TAG_NAME_SCORE, ]
  x <- unlist(lapply(seq_len(nrow(kw)), function(i) split_names(c(kw$name[i], (kw$alternatives %||% "")[i]))))
  x <- as.character(unique(c(x, if (with_topic_keywords) split_names(tp$keywords %||% character()))))
  head(x[lengths(strsplit(x, "[[:space:]]+")) %in% 1:4 & nchar(x) >= 4], max)
}
# Neighbouring subjects: the keywords and sibling topics of the kept topics (for variants and opposites).
tag_neighbours <- function(tg, max = 40) { tp <- tag_topics(tg); head(setdiff(split_names(c(tp$keywords %||% character(), tp$siblings %||% character())), tag_names(tg)), max) }

# OpenAlex works as papers: the Semantic Scholar record where there is one (by DOI), else the OpenAlex
# record, with oa_id. Works without a title are dropped.
oa_as_papers <- function(w) {
  d <- oa_to_df(w)
  if (!nrow(d)) return(tibble())
  d <- d %>% filter(!is.na(title)) %>% mutate(oa_id = sub("^OpenAlex:", "", paperId)) %>% distinct(paperId, .keep_all = TRUE)
  dois <- unique(na.omit(d$doi))
  s2 <- if (length(dois)) tryCatch(get_papers(paste0("DOI:", dois)), error = function(e) tibble()) else tibble()
  if (!nrow(s2)) return(d)
  s2 <- s2 %>% filter(!is.na(doi)) %>% mutate(doi_l = tolower(doi)) %>% distinct(doi_l, .keep_all = TRUE)
  key <- d %>% filter(!is.na(doi)) %>% transmute(doi_l = tolower(doi), oa_id, oa_type, language) %>% distinct(doi_l, .keep_all = TRUE)
  bind_rows(inner_join(s2, key, by = "doi_l") %>% select(-doi_l), filter(d, is.na(doi) | !tolower(doi) %in% s2$doi_l)) %>%
    distinct(paperId, .keep_all = TRUE)
}

# Works found by a frame's tags and by the meaning of its titles. `and_keywords`: keyword ids of the other
# side; when given, a work must carry a keyword of both sides (the relationship). Returns papers with
# found_by "meaning" (found by meaning, perhaps also by tags) or "tags" (by tags only), `tagged` (carries the
# tags) and oa_id; none when the frame has no tags and no titles. Records that are not studies (datasets,
# registrations) are left out. Since 0.4.1 the steps add only works found by meaning; works found by tags
# alone only mark the papers the other searches found (tag_only()), because most were off the subject.
tag_papers <- function(tg, max_tags = TAG_MAX_WORKS, and_keywords = NULL, meaning = TRUE) {
  none <- tibble(paperId = character(), title = character(), found_by = character())
  if (is.null(tg) || !tags_possible()) return(none)
  kw <- tag_keywords(tg); tp <- tag_topics(tg)
  by_tag <- list()
  if (length(and_keywords) && nrow(kw)) {
    by_tag <- oa_try(oa_works(paste0("keywords.id:", paste(kw$id, collapse = "|"), ",keywords.id:", paste(and_keywords, collapse = "|")),
                              OA_SELECT, max = max_tags, sort = "cited_by_count:desc"), list())
  } else if (nrow(kw)) {
    # Each keyword gets a share of the works in proportion to the square of the titles that got it, so that a keyword one
    # title happened to get does not crowd out the ones most titles agree on.
    w <- (kw$n_titles %||% rep(1, nrow(kw)))^2; per <- ceiling(max_tags * w / sum(w)); topics <- if (nrow(tp)) paste0("topics.id:", paste(tp$id, collapse = "|"), ",") else ""
    for (i in seq_len(nrow(kw))) by_tag <- c(by_tag, oa_try(oa_works(paste0(topics, "keywords.id:", kw$id[i]), OA_SELECT, max = per[i], sort = "cited_by_count:desc"), list()))
  }
  by_meaning <- list()
  if (meaning && NROW(tg$titles)) for (t in as_tibble(tg$titles)$title) {
    Sys.sleep(1)       # the meaning search allows one request a second
    by_meaning <- c(by_meaning, oa_try(oa_request("/works", list(`search.semantic` = substr(t, 1, 1400), select = OA_SELECT, `per-page` = 50))$results, list()))
  }
  if (!length(by_tag) && !length(by_meaning)) return(none)
  p <- oa_as_papers(c(by_tag, by_meaning))
  if (!nrow(p)) return(none)
  tag_ids <- map_chr(by_tag, ~ oa_short_id(.x$id)); meaning_ids <- map_chr(by_meaning, ~ oa_short_id(.x$id))
  message(sprintf("  OpenAlex: %d works by tags, %d by meaning, %d different papers", length(unique(tag_ids)), length(unique(meaning_ids)), nrow(p)))
  p <- mutate(p, found_by = ifelse(oa_id %in% meaning_ids, "meaning", "tags"), tagged = oa_id %in% tag_ids)
  p[!not_a_study(p$title, p$oa_type), ]
}
# Works found by tags and by nothing else (in tag_papers() results; older saved results have no `tagged`
# column and marked works found both ways "tags", so they count as tags only).
tag_only <- function(d) if (!nrow(d)) logical() else coalesce(d$found_by, "") == "tags"
# The ids of the works carrying the tags, for marking papers the other searches found.
tagged_ids <- function(d) if (!nrow(d)) character() else d$paperId[if ("tagged" %in% names(d)) coalesce(as.logical(d$tagged), FALSE) else d$found_by == "tags"]

# For reports: the tags of a frame in one line each.
tag_lines <- function(tg, what) {
  if (is.null(tg)) return(character())
  if (!isTRUE(tg$tagged)) return(paste0("- ", what, ": OpenAlex could not tag the titles in this run; the next run tries again."))
  kw <- tag_keywords(tg); tp <- tag_topics(tg)
  c(sprintf("- %s: %d made-up titles tagged by OpenAlex on %s.", what, NROW(tg$titles), substr(tg$tagged_at %||% "", 1, 10)),
    if (nrow(kw)) paste0("  - Keywords kept: ", paste(sprintf("%s (%d of %d titles)", kw$name, kw$n_titles, NROW(tg$titles)), collapse = "; "), "."),
    if (nrow(tp)) paste0("  - Topics kept: ", paste(tp$name, collapse = "; "), "."),
    if (length(tg$generic_dropped)) paste0("  - Left out as too general: ", paste(tg$generic_dropped, collapse = "; "), "."))
}

# Closeness of texts to a target text: by meaning if an embedding endpoint is configured, else by word overlap.
sim_to <- function(target, texts) {
  if (!length(texts)) return(numeric())
  emb <- tryCatch(embed_texts(c(target, substr(texts, 1, 2000))), error = function(e) NULL)
  if (is.null(emb)) return(round(text_similarity(target, texts), 3))
  emb <- emb / sqrt(rowSums(emb^2))
  round(as.vector(emb[-1, , drop = FALSE] %*% emb[1, ]), 3)
}
