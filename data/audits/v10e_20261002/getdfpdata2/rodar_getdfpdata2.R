# v10e: leitura independente das DFP/ITR da CVM com o GetDFPData2, sobre os MESMOS ZIPs que geraram a base.
#
# Executar da raiz do projeto:
#   Rscript data/audits/v10e_20261002/getdfpdata2/rodar_getdfpdata2.R
#
# Sem rede: as funções de listagem e download do pacote são substituídas por versões que usam os ZIPs
# locais (hash conferido contra o registrado nas contas tratadas). Saídas nesta pasta:
#   getdfpdata2_dfp.csv, getdfpdata2_itr.csv (contas 3.01, 3.05, 3.11, 6.01), zips_usados.csv, sessao.txt

suppressPackageStartupMessages({ library(GetDFPData2); library(dplyr); library(readr) })
out_dir <- "data/audits/v10e_20261002/getdfpdata2"
zips <- read_csv(file.path(out_dir, "zips_locais.csv"), show_col_types = FALSE)  # file_name, local_path, sha256
local_map <- setNames(zips$local_path, zips$file_name)

fake_listing <- function(ftp_url) {
  kind <- if (grepl("/DFP/", ftp_url)) "dfp" else "itr"
  names <- sort(zips$file_name[startsWith(zips$file_name, paste0(kind, "_cia_aberta_"))])
  tibble(file_name = names, full_links = paste0(ftp_url, names), year_files = as.numeric(regmatches(names, regexpr("\\d{4}", names))))
}
local_download <- function(dl_link, dest_file, max_dl_tries = 10, be_quiet = TRUE) {
  src <- local_map[[basename(dl_link)]]
  if (is.null(src)) stop("ZIP local ausente: ", basename(dl_link))
  file.copy(src, dest_file, overwrite = TRUE)
}
assignInNamespace("get_contents_ftp", fake_listing, ns = "GetDFPData2")
assignInNamespace("my_download_file", local_download, ns = "GetDFPData2")

companies <- read_csv(file.path(out_dir, "empresas_277.csv"), show_col_types = FALSE)
codes <- as.numeric(companies$codigo_cvm)
accounts <- c("3.01", "3.05", "3.11", "6.01")
cache <- file.path(tempdir(), "gdfpd2_cache_v10e")
keep <- function(tables) {
  bind_rows(tables) %>% filter(CD_CONTA %in% accounts) %>%
    mutate(across(c(DT_REFER, DT_INI_EXERC, DT_FIM_EXERC), as.character))
}

if (!file.exists(file.path(out_dir, "getdfpdata2_dfp.csv"))) {
dfp <- get_dfp_data(companies_cvm_codes = codes, first_year = 2010, last_year = 2025,
                    type_docs = c("DRE", "DFC_MD", "DFC_MI"), type_format = c("con", "ind"),
                    clean_data = TRUE, cache_folder = cache)
write_csv(keep(dfp), file.path(out_dir, "getdfpdata2_dfp.csv"))
}

# get_itr_data existe no pacote 0.6.5, mas não é exportada.
itr <- getFromNamespace("get_itr_data", "GetDFPData2")(companies_cvm_codes = codes, first_year = 2011, last_year = 2025,
                    type_docs = c("DRE", "DFC_MD", "DFC_MI"), type_format = c("con", "ind"),
                    individual_dre_quarters = FALSE, clean_data = TRUE, cache_folder = cache)
write_csv(keep(itr), file.path(out_dir, "getdfpdata2_itr.csv"))

write_csv(zips, file.path(out_dir, "zips_usados.csv"))
writeLines(c(paste("GetDFPData2", as.character(packageVersion("GetDFPData2"))), capture.output(sessionInfo())), file.path(out_dir, "sessao.txt"))
cat("ok\n")
