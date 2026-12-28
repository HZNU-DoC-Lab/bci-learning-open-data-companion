# Calculate the eleven aggregate estimates independently of plotting.
if (sys.nframe() == 0L && !interactive()) {
  script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[1])
  setwd(dirname(dirname(normalizePath(script, mustWork = TRUE))))
}
if (!dir.exists("paper_figures/lib") && dir.exists("../paper_figures/lib")) setwd("..")
source("paper_figures/lib/estimates.R", encoding = "UTF-8")
# Keep LF line endings on Windows so the table matches the released checksum.
write_estimates <- function(path) {
  stream <- file(path, "wb")
  on.exit(close(stream))
  write.csv(key_estimates, stream, row.names = FALSE)
}
write_artifact("results", "key-estimates.csv", write_estimates)
print(round(values, 4))
