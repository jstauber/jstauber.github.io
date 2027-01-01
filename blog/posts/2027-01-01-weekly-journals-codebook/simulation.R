# Toy simulation for the post. Base R only. Run `Rscript simulation.R` in this folder.
set.seed(2026)
n <- 20000
region <- rbinom(n, 1, 0.5)                       # 0 = A, 1 = B
event_type <- sample(c("protest", "strike", "other"), n, TRUE, c(.20, .15, .65))
# Region B has more labour strikes, but the SAME rate of protests as A
event_type[region == 1 & event_type == "other" & runif(n) < .15] <- "strike"

truth <- event_type == "protest"                       # what the codebook says
llm_concept <- event_type %in% c("protest", "strike")  # what the LLM "understands"
noise <- runif(n)

# Gap between regions (B minus A), in percentage points
gap <- function(x) round(100 * diff(as.vector(tapply(x, region, mean))), 1)
label <- function(accuracy) ifelse(noise < accuracy, llm_concept, !llm_concept)

result <- c(codebook = gap(truth), llm_90 = gap(label(.90)),
            llm_98 = gap(label(.98)), llm_100 = gap(label(1)))
print(result)

write.csv(data.frame(labels = names(result), gap = result),
          "data/gap.csv", row.names = FALSE, quote = FALSE)
