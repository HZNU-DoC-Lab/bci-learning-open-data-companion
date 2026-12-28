# FigS2 | Simulated update policies
figS2 <- function() {
  for (j in 1:2) {
    x = c(2, 93)[j]
    cl = c(rust, gold)[j]
    sh = c(21, 23)[j]
    name = c("Matrix", "GRU")[j]
    z = pol[pol$architecture == name, ]
    title(x, 4, letters[j], paste(name, "learner  /  primary comparisons"))
    title(x, 61, letters[j + 2], paste(name, "learner  /  other update rules"))
    title(x, 109, letters[j + 4], paste(name, "learner  /  unsupervised alignment"))
    for (i in 1:3) {
      sel = list(1:3, 4:5, 6)[[i]]
      p = z[sel, ]
      k = (i - 1) * 2 + j
      rg = list(c(-0.5, 2), c(-1400, 400), c(-0.4, 1.25), c(-4600, 600), c(450, 550), c(1600,
        2400))[[k]]
      ticks = list(seq(-0.5, 2, 0.5), c(-1200, -600, 0), seq(0, 1, 0.5), c(-4000, -2000, 0),
        c(450, 500, 550), c(1600, 2000, 2400))[[k]]
      if (i == 3)
        p$label = "Alignment"
      forest(p, x + 1, x + 30, x + 68, x + 85, c(10, 67, 115)[i], c(41, 90, 126)[i], rg, ticks,
        "Net reward difference", cl, dec = if (j == 1)
          3 else 2, sh = sh, axislabels = fmt(ticks, as.integer(j == 1 && i != 3)), labsize = 7.5)
    }
  }
}
