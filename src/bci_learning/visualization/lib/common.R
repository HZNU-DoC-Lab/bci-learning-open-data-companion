# No fitting, no participant records. Source values are frozen aggregates at the archived precision.
library(grid)
# Install png once with install.packages('png') if not already available.
if (any(targets %in% c("Fig1", "Fig2")) && !requireNamespace("png", quietly = TRUE)) stop("Install the png package with install.packages(\"png\")")
if (!capabilities("cairo")) stop("Use an R build with Cairo graphics support.")
options(scipen = 7, warn = 1)
source("paper_figures/lib/tables.R", encoding = "UTF-8")

# Shared colours and typography. Positions below are in millimetres from the upper left.
rust = "#bd6f5d"
rose = "#d6a99d"
mist = "#b4bac7"
oat = "#e0d6b6"
gold = "#bfa071"
ink = "#5a4036"
family <- if (Sys.info()[["sysname"]] == "Linux") "Liberation Sans" else "Arial"
U <- function(x) unit(x, "mm")
Y <- function(y) unit(1, "npc") - U(y)
tx <- function(x, y, s, size = 8, just = "left", bold = FALSE, rot = 0) grid.text(s, U(x), Y(y),
  just = c(just, "centre"), rot = rot, gp = gpar(fontfamily = family, fontsize = size, fontface = if (bold) "bold" else "plain",
    col = "#000000", lineheight = 1.06))
seg <- function(x, y, X, Z, cl = ink, lw = 0.85, lt = 1) grid.segments(U(x), Y(y), U(X), Y(Z), gp = gpar(col = cl,
  lwd = lw, lty = lt, lineend = "butt"))
rect <- function(x, y, w, h, cl = NA, fill = NA, lt = 1, lw = 0.7) grid.rect(U(x), Y(y), U(w), U(h),
  just = c("left", "top"), gp = gpar(col = cl, fill = fill, lty = lt, lwd = lw))
pt <- function(x, y, c = rust, p = 21, sz = 3.2) grid.points(U(x), Y(y), pch = p, size = U(sz), gp = gpar(col = ink,
  fill = c, lwd = 0.8))
title <- function(x, y, L, h) {
  tx(x, y, L, 12, bold = T)
  tx(x + 6, y, h, 9, bold = T)
}
art <- function(name, x, y, w) {
  im = png::readPNG(file.path("paper_figures", "art", paste0(name, ".png")), native = TRUE)
  grid.raster(im, x = U(x), y = Y(y), width = U(w), height = U(w * nrow(im)/ncol(im)), just = c("left",
    "top"), interpolate = TRUE)
}
scaleX <- function(a, b, r) function(z) a + (b - a) * (z - r[1])/diff(r)
fmt <- function(z, d = 2, plus = FALSE) {
  v = sprintf(paste0("%", if (plus)
    "+" else "", ".", d, "f"), z)
  sub("^-", "−", v)
}
axisX <- function(a, b, y, r, ticks, xlab, labs = fmt(ticks, 0)) {
  f = scaleX(a, b, r)
  seg(a, y, b, y)
  seg(f(ticks), y, f(ticks), y + 1.2)
  tx(f(ticks), y + 3.8, labs, 7.25, "centre")
  tx((a + b)/2, y + 9, xlab, 8, "centre")
}
forest <- function(z, x, a, b, end, top, bt, r, ticks, lab, co, dec = 2, fac = 1, sgn = T, sh = 21,
  axislabels = fmt(ticks, 0), labsize = 7.65) {
  f = scaleX(a, b, r)
  k = nrow(z)
  ys = top + (seq_len(k) - 0.5) * (bt - top)/k
  if (sgn && r[1] < 0 && r[2] > 0)
    seg(f(0), top, f(0), bt, ink, 0.85, "32")
  stopifnot(all(z$lo * fac >= r[1]), all(z$hi * fac <= r[2]))
  for (i in seq_len(k)) {
    y = ys[i]
    l = f(z$lo[i] * fac)
    u = f(z$hi[i] * fac)
    m = f(z$value[i] * fac)
    tx(x, y, z$label[i], labsize)
    cl = rep_len(co, k)[i]
    seg(l, y, u, y, ink, 1.25)
    seg(c(l, u), y - 1.05, c(l, u), y + 1.05, ink, 0.85)
    pt(m, y, cl, rep_len(sh, k)[i], min(3.35, max(1.7, (u - l) * 0.78)))
    if ((u - l) < 2.5)
      seg(c(l, u), y - 1.2, c(l, u), y + 1.2, ink, 0.85)
    tx(end, y, fmt(z$value[i] * fac, dec, sgn), 7.6, "right", T)
  }
  axisX(a, b, bt, r, ticks, lab, axislabels)
}
