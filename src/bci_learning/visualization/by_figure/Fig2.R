# Fig2 | Calibration and offline replay
fig2 <- function() {
  title(2, 4, "a", "Analysis samples")
  title(93, 4, "b", "Calibration and replay")
  art("Fig2b", 98, 8.5, 75)
  a = 31
  b = 84
  f = scaleX(a, b, c(0, 70))
  ys = c(16, 26, 36, 46)
  for (i in 1:4) {
    tx(3, ys[i], n$label[i], 7.7)
    rect(a, ys[i] - 2, f(n$n[i]) - a, 4, ink, c(rose, rust, oat, gold)[i], lw = 0.55)
    tx(f(n$n[i]) + 1.2, ys[i], n$n[i], 7.8, bold = T)
  }
  axisX(a, b, 52, c(0, 70), seq(0, 60, 20), "Participants")
  title(2, 70, "c", "Offline decoding accuracy")
  title(93, 70, "d", "Same-day calibration advantage")
  forest(D("replay"), 3, 29, 74, 87, 77, 111, c(54, 70), seq(54, 70, 4), "Balanced accuracy (%)",
    c(mist, gold, rust), sgn = F, sh = c(22, 23, 21))
  forest(D("advantage"), 94, 120, 164, 177, 77, 111, c(-1, 9), seq(0, 8, 2), "Paired difference (pp)",
    c(mist, gold), sh = c(22, 23))
}
