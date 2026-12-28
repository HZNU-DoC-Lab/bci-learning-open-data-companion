# Supply figure IDs (e.g. Fig1 FigS2) or omit them to draw all six.
if (sys.nframe() == 0L && !interactive()) {
  script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[1])
  setwd(dirname(dirname(normalizePath(script, mustWork = TRUE))))
}
if (!dir.exists("paper_figures/lib") && dir.exists("../paper_figures/lib")) setwd("..")
heights <- c(Fig1 = 155, Fig2 = 124, Fig3 = 146, FigS1 = 124, FigS2 = 139, FigS3 = 122)
targets <- if (interactive()) character(0) else unique(commandArgs(trailingOnly = TRUE))
if (!length(targets)) targets <- names(heights)
if (!all(targets %in% names(heights))) stop("Valid choices are Fig1, Fig2, Fig3, FigS1, FigS2 and FigS3.")
# Some Windows hosts inherit a Unix locale name that R cannot recognise.
if (.Platform$OS.type == "windows" && !l10n_info()[["UTF-8"]])
  invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
source("paper_figures/lib/common.R", encoding = "UTF-8")

# Match the inputs read by the selected panel scripts. A single figure never
# needs the other figures, the estimate table, or the reference exports.
if ("Fig1" %in% targets) vis <- read_data("visits")
if (any(c("Fig1", "Fig2") %in% targets)) n <- read_data("sample")
if (any(c("Fig1", "Fig2", "Fig3") %in% targets)) raw <- read_data("outcomes")
if ("FigS1" %in% targets) {
  dia <- read_data("diagnostics")
  res <- read_data("resources")
}
if ("FigS2" %in% targets) pol <- read_data("policy")
if ("FigS3" %in% targets) invisible(read_data("return"))
for (key in c(Fig1 = "Fig1a", Fig2 = "Fig2b")[intersect(targets, c("Fig1", "Fig2"))]) {
  checked_input(key, file.path("paper_figures", "art", paste0(key, ".png")))
}
for (id in targets) {
  source(file.path("paper_figures", "by_figure", paste0(id, ".R")), encoding = "UTF-8")
}

render_figure <- function(path, id, ext) {
  w <- 180/25.4
  h <- heights[[id]]/25.4
  switch(ext, pdf = cairo_pdf(path, width = w, height = h, bg = "white", family = family), svg = svg(path,
    width = w, height = h, bg = "white", family = family), png = png(path, width = w, height = h,
    units = "in", type = "cairo", res = 600, bg = "white"))
  on.exit(dev.off())
  grid.newpage()
  get(sub("^Fig", "fig", id), mode = "function")()
}
write_figure <- function(path) {
  render_figure(path, id, ext)
  stopifnot(file.size(path) > 1000)
  switch(ext,
    pdf = stopifnot(rawToChar(readBin(path, "raw", 4)) == "%PDF"),
    svg = stopifnot(any(grepl("<svg", readLines(path, n = 5, warn = FALSE)))),
    png = {
      header <- readBin(path, "raw", 24)
      stopifnot(identical(as.integer(header[1:8]), c(137L,80L,78L,71L,13L,10L,26L,10L)))
      pixels <- readBin(header[17:24], integer(), 2, endian = "big")
      stopifnot(all(abs(pixels - c(180, heights[[id]]) / 25.4 * 600) < 2))
    })
}
if (setequal(targets, names(heights))) source("paper_figures/analyse.R", encoding = "UTF-8")
for (id in targets) {
  for (ext in c("pdf", "svg", "png"))
    write_artifact("figures", paste0(id, ".", ext), write_figure)
  message("Rendered ", id, " as PDF, SVG and PNG.")
}
write_artifact("checks", "R-session.txt", function(path) capture.output(sessionInfo(), file = path))
