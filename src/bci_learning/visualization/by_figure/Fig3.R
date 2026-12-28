# Fig3 | Forecasts for the next visit
fig3 <- function() {
  title(2, 4, "a", "Next-visit forecasts (development)")
  title(93, 4, "b", "Incremental forecast gain")
  z = D("loss")
  a = 28
  b = 72
  f = scaleX(a, b, c(0.216, 0.249))
  ys = seq(14, 50, 9)
  for (i in 1:5) {
    tx(3, ys[i], z$label[i], 7.7)
    seg(a, ys[i], f(z$value[i]), ys[i], mist, 1.6)
    pt(f(z$value[i]), ys[i], c(oat, gold, rust, rose, mist)[i], c(22, 22, 21, 23, 23)[i], 3.5)
    tx(87, ys[i], fmt(z$value[i], 5), 7.55, "right", i == 3)
  }
  axisX(a, b, 55, c(0.216, 0.249), c(0.22, 0.23, 0.24), "Brier loss", c("0.22", "0.23", "0.24"))
  forest(D("gain"), 94, 120, 165, 177, 10, 55, c(-5, 35), seq(0, 30, 10), "Loss reduction (× 1,000)",
    c(gold, rust, rose, mist), dec = 2, fac = 1000, sh = c(22, 21, 23, 23))
  title(2, 75, "c", "Directional gain by analysis set")
  title(93, 75, "d", "Control analyses")
  forest(D("sensitivity"), 3, 24, 75, 87, 83, 132, c(-4.4, 1), -4:1, "Loss reduction (× 1,000)",
    c(rust, mist), dec = 2, fac = 1000, sh = c(21, 22))
  forest(D("controls"), 94, 122, 166, 177, 81, 132, c(-4, 14), c(-4, 0, 4, 8, 12), "Loss reduction (× 1,000)",
    oat, dec = 2, fac = 1000, sh = 22, labsize = 7.45)
}
