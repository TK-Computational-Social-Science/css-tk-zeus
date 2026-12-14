# Is everything ready for a real run? Run this first, from the folder that holds your .env.
#   Rscript examples/check_setup.R                         # the TK models (tk-*)
#   Rscript examples/check_setup.R tk-mistral gemini-flash
library(zeus)
args <- commandArgs(TRUE)
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))))
names <- if (length(args)) args else c("tk-mistral", "tk-qwen", "tk-gemma", "tk-deepseek")
models_file <- if (file.exists("models.yaml")) "models.yaml" else file.path(dirname(here), "models.yaml")

cat(sprintf("1. settings  (.env: %s; models: %s)\n", if (file.exists(".env")) "found" else paste("NOT found in", getwd()), models_file))
zeus:::load_dotenv()
for (v in c("BIFROST_BASE_URL", "BIFROST_VIRTUAL_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"))
  cat(sprintf("   %-22s %s\n", v, if (nzchar(Sys.getenv(v))) "set" else "-"))

cat("2. gateway\n")
served <- tryCatch(list_models("bifrost", yaml::read_yaml(models_file)), error = function(e) e)
if (inherits(served, "error")) {
  cat("   NO:", conditionMessage(served), "\n   -> on the TK network or VPN? BIFROST_BASE_URL and BIFROST_VIRTUAL_KEY in .env?\n")
} else cat(sprintf("   ok: Bifrost lists %d model(s)\n", length(served)))

cat("3. model names\n")
rows <- check_models(names, yaml::read_yaml(models_file))

cat("4. one real call per model\n")
run <- start_run(file.path(here, "phoneless_schools", "study.yaml"), root = tempfile(), run_id = "check",
                 models = models_file, max_calls = length(names))
ok_all <- all(rows$ok)
for (i in which(rows$ok)) {
  t0 <- Sys.time()
  res <- tryCatch(chat(run, rows$model[i], list(list(role = "user", content = "Reply with only the number 2.")), stage = "check"),
                  error = function(e) e)
  secs <- as.numeric(difftime(Sys.time(), t0, units = "secs"))
  if (inherits(res, "error")) { ok_all <- FALSE; cat(sprintf("   NO  %-28s %s\n", rows$model[i], conditionMessage(res))) }
  else cat(sprintf("   ok  %-28s %5.1f s  answer: '%s'\n", rows$model[i], secs, substr(gsub("\n", " ", trimws(res$output)), 1, 40)))
}
cat(if (ok_all) "\nREADY\n" else "\nNOT READY: fix the lines marked NO (see the setup guide on the docs site)\n")
quit(status = if (ok_all) 0 else 1)
