# FigS1 | Coverage, interval width and resource use
figS1 <- function() {
  for (j in 1:2) {
    x = c(2, 93)[j]
    title(x, 4, letters[j], c("Interval coverage", "Interval width")[j])
    for (i in 1:2) {
      xx = x + 17 + 32 * (i - 1)
      pt(xx, 12, c(mist, rust)[i], c(22, 21)[i])
      tx(xx + 3, 12, c("Original", "Corrected")[i], 7.7)
    }
    a = x + 15
    b = x + 82
    r = if (j == 1)
      c(78, 100) else c(0, 31)
    f = scaleX(a, b, c(0.5, 4.5))
    g = scaleX(58, 19, r)
    yt = if (j == 1)
      seq(80, 100, 5) else seq(0, 30, 10)
    seg(a, g(yt), b, g(yt), mist, 0.5)
    tx(a - 1.8, g(yt), yt, 7.3, "right")
    if (j == 1)
      seg(a, g(95), b, g(95), ink, 1, "32")
    tx(x + 4, 38, if (j == 1)
      "Coverage (%)" else "Width (× 1,000)", 8, "centre", rot = 90)
    v = if (j == 1)
      dia[, 2:3] else dia[, 4:5] * 1000
    xx = f(1:4)
    seg(xx, g(v[, 1]), xx, g(v[, 2]), ink, 1.35)
    pt(xx, g(v[, 1]), mist, 22, 3.3)
    pt(xx, g(v[, 2]), rust, 21, 3.3)
    axisX(a, b, 58, c(0.5, 4.5), 1:4, "Target relative Brier loss reduction (%)", dia$scenario)
    title(x, 79, letters[j + 2], c("Updates per simulated unit", "Labels per simulated unit")[j])
    v = res[[j + 1]]
    r = c(0, if (j == 1) 5 else 60)
    a = x + 17
    b = x + 82
    f = scaleX(a, b, r)
    for (i in 1:2) {
      yy = 80 + 12 * i
      tx(x + 1, yy, res$architecture[i], 8)
      rect(a, yy - 2.5, f(v[i]) - a, 5, ink, c(rust, gold)[i], lw = 0.6)
      tx(f(v[i]) + 1.5, yy, fmt(v[i], 2), 7.8, bold = T)
    }
    axisX(a, b, 111, r, if (j == 1)
      0:5 else seq(0, 60, 20), c("Mean updates", "Mean labels")[j])
  }
}
