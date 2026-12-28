# Read the supplied or regenerated files without rewriting the reference table.
source("paper_figures/lib/estimates.R", encoding = "UTF-8")
check_estimates <- function(path) {
  recorded <- read.csv(path, stringsAsFactors = FALSE)
  stopifnot(identical(recorded$metric, key_estimates$metric), isTRUE(all.equal(recorded$value,
    key_estimates$value)))
}
check_estimates("data/figures/key-estimates.csv")
check_output <- nzchar(Sys.getenv("BCI_OUTPUT_DIR"))
if (check_output) check_estimates(output_path("results", "key-estimates.csv"))
for (id in c("Fig1", "Fig2", "Fig3", "FigS1", "FigS2", "FigS3")) {
  names <- paste0(id, c(".png", ".pdf", ".svg"))
  if (check_output) {
    f <- output_path("figures", names)
  } else {
    f <- c(file.path("figures", names[1]), file.path("paper_figures", "Figures", names[2:3]))
  }
  stopifnot(all(file.exists(f)), all(file.size(f) > 1000))
  x <- png::readPNG(f[1], native = TRUE)
  stopifnot(abs(ncol(x) - 180/25.4 * 600) < 2, length(unique(as.vector(x[seq(1, nrow(x), 10), seq(1,
    ncol(x), 10)]))) > 4)
  stopifnot(rawToChar(readBin(f[2], "raw", 4)) == "%PDF", any(grepl("<svg", readLines(f[3], n = 5,
    warn = FALSE))))
}
message("Six figures, 18 exports and aggregate checks passed.")
