# Fig1 | Progress across visits
fig1 <- function() {
  title(2, 4, "a", "Learning to steer a cursor with motor imagery")
  art("Fig1a", 3, 9, 106)
  title(117, 4, "b", "Last versus first visit")
  k = n$n[5]
  N = n$n[1]
  tx(119, 19, paste0(k, " of ", N, " improved"), 11, bold = T)
  rect(119, 25, 56 * k/N, 5, ink, rust)
  rect(119 + 56 * k/N, 25, 56 * (N - k)/N, 5, ink, oat)
  for (j in 1:2) {
    rect(119, 34 + 7 * (j - 1), 3, 3, ink, c(rust, oat)[j])
    tx(124, 35.5 + 7 * (j - 1), c("Improved", "No increase")[j], 7.8)
    tx(175, 35.5 + 7 * (j - 1), c(k, N - k)[j], 8, "right", T)
  }
  title(2, 57, "c", "Online success")
  title(95, 57, "d", "Attendance")
  pushViewport(viewport(y = unit(0.5, "npc") - U(11)))
  for (j in 1:2) {
    a = c(15, 106)[j]
    b = c(86, 177)[j]
    r = if (j == 1)
      c(40, 60) else c(0, 70)
    f = scaleX(a, b, c(0.45, 11.55))
    g = scaleX(85, 53, r)
    v = if (j == 1)
      vis$success else vis$users
    yt = if (j == 1)
      seq(40, 60, 5) else seq(0, 70, 10)
    seg(a, g(yt), b, g(yt), mist, 0.45)
    tx(a - 1.8, g(yt), yt, 7.25, "right")
    tx(a - 10, 69, if (j == 1)
      "Success (%)" else "Participants", 8, "centre", rot = 90)
    xx = f(vis$visit)
    if (j == 1) {
      grid.lines(U(xx), Y(g(v)), gp = gpar(col = rust, lwd = 1.9))
      pt(xx, g(v), rust, 21, 3)
    } else {
      rect(xx - 2, g(v), 4, 85 - g(v), ink, mist, lw = 0.45)
      tx(xx, g(v) - 2.5, v, 7, "centre")
    }
    axisX(a, b, 85, c(0.45, 11.55), 1:11, "Recorded visit")
  }
  popViewport()
  title(2, 113, "e", "Within-person change across visits")
  z = D("practice")
  forest(z, 4, 39, 125, 141, 118, 142, c(-10, 20), seq(-10, 20, 5), "Change in online success (pp)",
    c(rust, gold, mist), sh = c(21, 23, 22))
  tx(177, 113, "95% interval", 7.65, "right", T)
  tx(141, 113, "Mean", 7.65, "right", T)
  tx(177, c(122, 130, 138), paste(fmt(z$lo), "to", fmt(z$hi)), 7.6, "right")
}
