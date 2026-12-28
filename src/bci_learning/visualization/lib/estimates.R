# Estimates available from the distributed summaries alone.
source("paper_figures/lib/tables.R", encoding = "UTF-8")
vis <- read_data("visits")
n <- read_data("sample")
raw <- read_data("outcomes")
dia <- read_data("diagnostics")
res <- read_data("resources")
ret <- read_data("return")

# The first two return contrasts form a separate family.
endpoints <- c("all_opening", "all_close", "all_slope",
               "train_opening", "train_close", "train_slope")
k <- match(endpoints, ret$endpoint)
stopifnot(
  !anyDuplicated(ret$endpoint), nrow(ret) == 6, !anyNA(k),
  all(ret$lo <= ret$mean & ret$mean <= ret$hi),
  all(ret$n[k] == c(62, 62, 61, 61, 61, 61)),
  all(abs(ret$mean[k[1:2]] - D("practice")$value[2:3]) < 1e-9),
  max(abs(p.adjust(ret$p[k[3:6]], "BH") - ret$q[k[3:6]])) < 1e-8
)

loss <- D("loss")$value
replay <- D("replay")$value
values <- c(
  visits = sum(vis$users),
  pairs = sum(vis$users) - n$n[1],
  improved_percent = 100 * n$n[5] / n$n[1],
  history_reduction_pct = 100 * (1 - loss[3] / loss[1]),
  direction_increase_pct = 100 * (loss[5] / loss[4] - 1),
  replay_vs_initial_pp = diff(replay[c(1, 3)]),
  replay_vs_recent_pp = diff(replay[c(2, 3)]),
  original_coverage_pct = weighted.mean(dia$coverage_original, dia$replicates),
  corrected_coverage_pct = weighted.mean(dia$coverage_corrected, dia$replicates),
  nonfinite_gru = res$trajectories[2] - res$finite[2],
  training_slope_adjusted_p = ret$q[k[6]]
)
stopifnot(all(round(values[1:10], 2) == c(577, 515, 70.97, 10.62, 0.94, 5.51, 3.94, 85.7, 93.6, 8)))
key_estimates <- data.frame(metric = names(values), value = unname(values))
