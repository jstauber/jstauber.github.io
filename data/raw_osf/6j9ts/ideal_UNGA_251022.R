
library(tidyverse)
library(tidyr)
library(purrr)
library(pscl)
library(countrycode)

theme_set(theme_bw())

unga_voting <- read_csv("C:/Users/Stauber - Admin/Downloads/2025_9_19_ga_voting.csv")
nato <- read_csv("C:/Users/Stauber - Admin/Downloads/NATO_Member_Nations.csv")


unga_voting_filter <- unga_voting |>
  mutate(date = as.Date(date)) |>
  filter(date >= ymd("2004-01-01")) |>
  mutate(year = year(date))

nato <- nato |>
  select(CNTRY_NAME) |>
  mutate(iso3 = countrycode(CNTRY_NAME, origin = "country.name", destination = "iso3c"),
         nato = 1) |>
  select(iso3, nato)




# ---- Helper to build the matrix for one year ----
.make_year_matrix <- function(df, yr) {
  mat <- df %>%
    filter(year == yr) %>%
    select(ms_code, undl_id, ms_vote) %>%
    distinct() %>%
    tidyr::pivot_wider(names_from = undl_id, values_from = ms_vote) %>%
    arrange(ms_code)
  
  if (nrow(mat) == 0 || ncol(mat) <= 1) return(NULL)
  
  list(
    legis_names = mat$ms_code,
    vote_names  = colnames(mat)[-1],
    votes_mat   = as.matrix(mat[, -1, drop = FALSE]),
    n_rc        = ncol(mat) - 1L
  )
}

# ---- Fit pscl::ideal for one year and center on USA ----
fit_ideal_one_year <- function(df,
                               yr,
                               yea = "Y",
                               nay = "N",
                               missing = c("X", "A"),
                               anchor_iso3 = "USA") {
  parts <- .make_year_matrix(df, yr)
  if (is.null(parts)) {
    message(sprintf("Year %s skipped: no data.", yr))
    return(tibble())
  }
  
  rc <- pscl::rollcall(
    data         = parts$votes_mat,
    yea          = yea,
    nay          = nay,
    missing      = missing,
    legis.names  = parts$legis_names,
    vote.names   = parts$vote_names,
    maxiter			 = 20000,	## Number of MCMC iterations
    Burn		  	 = 4000,	## Number of burn in iterations 
    Thin			   = 50
  )
  
  # Run IRT (normalized)
  fit <- pscl::ideal(rc, normalize = TRUE)
  
  # Extract legislator ideal points (D1) and add year
  out <- fit$xbar %>%
    as_tibble(rownames = "iso3") %>%
    mutate(year = yr)
  
  # Pull USA's value and make it a constant per year
  usa_val <- out %>% filter(iso3 == anchor_iso3) %>% pull(D1)
  
  out <- out %>%
    mutate(
      USA      = if (length(usa_val) == 1) usa_val else NA_real_,
      USA_dist = USA - D1,             # center on USA (USA_dist = 0 for USA)
      n_rc     = parts$n_rc
    ) %>%
    arrange(USA_dist)
  
  out
}

# ---- Run over multiple years with purrr ----
years_to_run <- sort(unique(unga_voting_filter$year))  # or a subset like c("2000","2001",...)

# Safely run so that degenerate/problem years don't stop the whole loop
safe_fit <- purrr::safely(fit_ideal_one_year, otherwise = tibble())

ideal_all_years <- map_dfr(
  years_to_run,
  ~{
    res <- safe_fit(unga_voting_filter, yr = .x)
    if (!is.null(res$error)) {
      message(sprintf("Year %s produced an error; skipping. (%s)", .x, res$error$message))
      tibble()
    } else {
      res$result
    }
  }
)



ideal_UNGA_2004_2025 <- ideal_all_years |>
  mutate(USA_geodist = abs(USA_dist)) |>
  left_join(nato)

write_csv(ideal_UNGA_2004_2025, "ideal_UNGA_2004_2025.csv")


ideal_UNGA_2004_2025 |>
  filter(iso3 %in% c("RUS", "ISR", "IRN", "CHN", "PRK","FRA", "CAN"),
         year!="2025")|>
  ggplot(aes(x=year,y=USA_geodist, col=iso3, lty=iso3))+
  geom_point(size=2)+
  geom_smooth(se=F, linewidth=1.2)+
  labs(x="", y="Geopolitical Distance from USA")+
  scale_color_grey()

geodist_NATO_2004_2025 <- ideal_UNGA_2004_2025 |>
  filter(nato==1)

 
write_csv(geodist_NATO_2004_2025, "geodist_NATO_2004_2025.csv") 

geodist_NATO_2004_2025 |>
  filter(iso3!="USA",
         year!="2025")|>
  ggplot(aes(x=year,y=USA_geodist))+
  geom_point()+
  geom_line(linewidth=1)+
  labs(x="", y="Geopolitical Distance from USA")+
  facet_wrap(.~iso3)

geodist_NATO_2004_2025 |>
  filter(iso3!="USA",
         year!="2025")|>
  ggplot(aes(x=year,y=USA_geodist, group=iso3))+
  geom_point()+
  geom_line(linewidth=1)+
  labs(x="", y="Geopolitical Distance from USA")









  
  