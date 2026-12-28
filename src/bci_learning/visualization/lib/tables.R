# Frozen aggregate inputs. Direct R calls can check these without a Python
# installation. The release verifier separately checks the SHA-256 manifest.
input_md5 <- c(
  visits = "bdfce6f9c8afd5c73343ec0f0a99932c", sample = "b72c0e5e5d26a9d284764a4026fffd53",
  outcomes = "824c4c057a1e18cec4746a1b892218ae", policy = "acc4df152920fe15a0f4a4667bc184e7",
  diagnostics = "561dd8d22005b593cad6d136d9d0e082", resources = "a4f6274904b07deec6bf86002de2345b",
  "return" = "6a20c49ec9fff6137c83b9f7c15196c5",
  Fig1a = "16314857488782f6845297879a4b8346", Fig2b = "db14c413756eeff549e6e5ea91606b6e"
)
checked_input <- function(key, path) {
  if (!file.exists(path) || !identical(unname(tools::md5sum(path)), input_md5[[key]]))
    stop("Missing or changed figure input: ", path)
  path
}
read_data <- function(x) {
  path <- file.path("data", "figures", paste0(x, ".csv"))
  read.csv(checked_input(x, path), stringsAsFactors = FALSE)
}
D <- function(x) raw[raw$group == x, ]

# Never write through an existing file or directory link into the reference
# tree. Write a sibling temporary file and replace the name only on success.
output_root <- Sys.getenv("BCI_OUTPUT_DIR", unset = "build")
output_path <- function(...) file.path(output_root, ...)
canonical <- function(path) {
  path <- normalizePath(path, winslash = "/", mustWork = TRUE)
  if (.Platform$OS.type == "windows") tolower(path) else path
}
output_folder <- function(folder) {
  if (!nzchar(output_root) || grepl("%", output_root, fixed = TRUE))
    stop("Invalid BCI_OUTPUT_DIR")
  path <- output_path(folder)
  root <- canonical(".")
  check <- function(dir) {
    full <- canonical(dir)
    if ((full == root || startsWith(full, paste0(root, "/"))) &&
        !(full == paste0(root, "/build") || startsWith(full, paste0(root, "/build/"))))
      stop("Choose build/ or a directory outside the repository")
  }
  # Validate the nearest existing ancestor before creating any directories.
  parent <- output_root
  while (!dir.exists(parent)) {
    if (dirname(parent) == parent || basename(parent) %in% c("..", "."))
      stop("Invalid output path: ", parent)
    if (tolower(basename(parent)) == "build" && dir.exists(dirname(parent)) &&
        canonical(dirname(parent)) == root) break
    parent <- dirname(parent)
  }
  if (dir.exists(parent)) check(parent)
  if (nzchar(Sys.readlink(path), keepNA = FALSE)) stop("Linked output folder: ", path)
  if (!dir.exists(path) && !dir.create(path, recursive = TRUE))
    stop("Cannot create output folder: ", path)
  check(output_root)
  check(path)
  path
}
write_artifact <- function(folder, name, writer) {
  dir <- output_folder(folder)
  dest <- file.path(dir, name)
  if (nzchar(Sys.readlink(dest), keepNA = FALSE)) stop("Linked output: ", dest)
  tmp <- tempfile(tmpdir = dir)
  on.exit(unlink(tmp))
  writer(tmp)
  if (!file.rename(tmp, dest)) stop("Cannot install output: ", dest)
}
