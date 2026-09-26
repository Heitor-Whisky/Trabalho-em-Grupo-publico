# vscode-R 2.8.8 installs .First.sys during startup, but R 4.6 does not run it.
# Run it once after the first command in an interactive VS Code R terminal.
if (interactive() && getRversion() >= "4.6.0" &&
    Sys.getenv("TERM_PROGRAM") == "vscode" &&
    nzchar(Sys.getenv("VSCODE_INIT_R"))) {
  addTaskCallback(function(expr, value, ok, visible) {
    if (!("tools:vscode" %in% search()) &&
        exists(".First.sys", envir = .GlobalEnv, inherits = FALSE)) {
      tryCatch(
        get(".First.sys", envir = .GlobalEnv)(),
        error = function(e) message("vscode-R startup: ", conditionMessage(e))
      )
    }
    FALSE
  }, name = "vscode-R-startup-46")
}
