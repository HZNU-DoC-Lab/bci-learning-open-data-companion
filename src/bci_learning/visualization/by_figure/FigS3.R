# Sensitivity to the baseline transition. The rows are paired descriptions.
figS3 <- function() {
  tab <- read_data("return")
  block <- function(keys, labels, y, limits, ticks, axis) {
    z <- tab[match(keys, tab$endpoint), ]
    z$value <- z$mean
    z$label <- paste0(labels, " (n = ", z$n, ")")
    tx(141, y - 4, "Mean", 7.65, "right", TRUE)
    tx(177, y - 4, "95% interval", 7.65, "right", TRUE)
    forest(z, 3, 54, 124, 141, y, y + 10 * nrow(z), limits, ticks, axis, c(mist, rust), sh = c(22,
      21), labsize = 7.65)
    tx(177, y + seq(5, by = 10, length.out = nrow(z)), paste(fmt(z$lo), "to", fmt(z$hi)), 7.6,
      "right")
  }
  title(2, 5, "a", "Hit rate on return to practice")
  seg(3, 34, 177, 34, mist, 0.5)
  block(c("all_opening", "train_opening", "all_close", "train_close"), c("Start vs start, all visits",
    "Start vs start, training only", "Start vs end, all visits", "Start vs end, training only"),
    14, c(-8, 4), seq(-8, 4, 2), "Difference in online success (pp)")
  title(2, 77, "b", "Did the gap from the previous close narrow with practice?")
  block(c("all_slope", "train_slope"), c("All visits", "Training only"), 87, c(-2, 4), -2:4, "Change in opening minus prior close (pp per visit)")
}
