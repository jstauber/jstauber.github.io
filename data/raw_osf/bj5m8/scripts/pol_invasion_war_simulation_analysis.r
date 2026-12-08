library(tidyverse)
library(data.table)
library(ggstats)

# Set folders for import and export
data_source_folder ="G:/My Drive/UNCE/War_Simulation/data" 
export_folder = "G:/My Drive/UNCE/War_Simulation/figures"

# Figures dimensions
dpi = 700
width = 16
height = 9
theme_set(theme_minimal(base_size = 18))

# Data loader
setwd(data_source_folder)

data_filenames = list.files(pattern="\\.csv$")
dfs = lapply(data_filenames, fread)

sc1_df = dfs[[1]]
sc2_df = dfs[[2]]
sc3_df = dfs[[3]]

rm(dfs)

# Analysis

# Fig.1

fig1 <- sc1_df %>% mutate("skill"=if_else(fe>0.25, 0, 1), tn=dplyr::recode(t, "7"="7 days", "14" = "14 days", "21"= "21 days", "28"="28 days", default = "NA"),
                    dp=dplyr::recode(skill, "0"="fe < 0.25km", "1" = "fe > 0.25", .default = "NA"))%>%
  filter(t%in%c(7, 14, 21, 28))%>%
  ggplot(aes(as.factor(`break`)))+
  geom_bar(aes(fill =as.factor(`break`)), col="black", size=1)+
  geom_text(stat="prop", position = position_fill(6000), size=5)+
  facet_grid(.~factor(tn, levels=c("7 days", "14 days", "21 days", "28 days"))) +
  labs(y="Frequency", fill="Breakthrough") +
  theme(legend.position="bottom") +
  scale_fill_manual(labels = c("No", "Yes"), values = c("grey", "white"))+
  scale_x_discrete(labels = c("No", "Yes"))+
  ggtitle("Breakthrough probability", subtitle = "After 7, 14, 21 and 28 days")+
  xlab("")

ggsave(fig1, file=paste0(export_folder,"/","fig1.png"),
       dpi=dpi,
       width = width,
       height = height)

# Fig.2

t.labs <- c("14 days", "28 days")
names(t.labs) <- c("14", "28")


d.labs <- c("10 km", "15 km", "20 km", "25 km", "30 km")
names(d.labs) <- c("10", "15", "20", "25", "30")

fig2 <- sc1_df %>% mutate("skill"=if_else(fe>0.365, "poor", if_else(fe>0.235, "mid", "ideal")))%>%
  filter(t%in%c(14, 28))%>%
  ggplot(aes((B/1000), (`break`), group=skill))+
  geom_smooth(aes(linetype=as.factor(skill)), col = "black", method = "glm", method.args = list(family = "binomial"), se=F)+
  geom_hline(yintercept = 0.5, linetype=2)+
  geom_hline(yintercept = 0.1, linetype=2)+
  scale_y_continuous(labels = scales::percent, limits = c(0, 1))+
  facet_grid(t~d, labeller = labeller(t=t.labs, d=d.labs))+
  labs(y="Probability of breakthrough", x="Defenders (000)", linetype="Defender's force exposure", se=T) +
  theme(legend.position="bottom")+
  ggtitle("Modelling breaktrhough", subtitle = "14 and 28 days, per defense depth (km)")

ggsave(fig2, file=paste0(export_folder,"/","fig2.png"),
       dpi=dpi,
       width = width,
       height = height)

# Fig.3

fig3 <- sc1_df %>% mutate(Tech_dif=if_else((tb-tr)<2, "Superiority: negative", if_else((tb-tr)<10, "Superiority: low", "Superiority: high")),
                    "skill"=if_else(fe>0.365, "poor", if_else(fe>0.235, "mid", "ideal")))%>%
  filter(t%in%c(21))%>%
  ggplot(aes((B/1000), (`break`)))+
  geom_smooth(aes(linetype = skill), col="black", method = "glm", method.args = list(family = "binomial"), se=F)+
  geom_hline(yintercept = 0.5, linetype=2)+
  geom_hline(yintercept = 0.1, linetype=2)+
  scale_y_continuous(labels = scales::percent, limits = c(0, 1))+
  facet_grid(Tech_dif~d, labeller = labeller(d=d.labs))+
  labs(y="Probability of breakthrough", x="Defenders (000)", linetype="Defender's force exposure", se=T) +
  theme(legend.position="bottom")+
  scale_color_viridis_d(direction = -1, option="H")+
  ggtitle("Modelling breaktrhough", subtitle = "The effect of NATO technologial superiority, conditional on defenders force exposure, per defense depth (km)")

ggsave(fig3, file=paste0(export_folder,"/","fig3.png"),
       dpi=dpi,
       width = width,
       height = height)

# Fig.4

fig4 <- sc2_df %>% mutate("Big_NATO" = if_else(B<100000, "NATO <100 000","NATO >100 000"),
                          "skill"=if_else(fe>0.25, 0, 1), tn=dplyr::recode(t, "7"="7 days", "14" = "14 days", "21"= "21 days", "28"="28 days", default = "NA"),
                          dp=dplyr::recode(skill, "0"="fe < 0.25km", "1" = "fe > 0.25", .default = "NA"))%>%
  filter(t%in%c(7, 14, 21, 28))%>%
  ggplot(aes(as.factor(`break`)))+
  geom_bar(aes(fill =as.factor(`break`)), col="black", size=1)+
  geom_text(stat="prop", position = position_fill(6000), size = 5)+
  facet_grid(Big_NATO~factor(tn, levels=c("7 days", "14 days", "21 days", "28 days"))) +
  labs(y="Frequency", fill="Breakthrough") +
  theme(legend.position="bottom") +
  scale_fill_manual(labels = c("No", "Yes"), values = c("grey", "white"))+
  ggtitle("Breakthrough probability", subtitle = "After 7, 14, 21 and 28 days")+
  xlab("")

ggsave(fig4, file=paste0(export_folder,"/","fig4.png"),
       dpi=dpi,
       width = width,
       height = height)

# Fig.5

fig5 <- sc2_df %>% mutate("skill"=if_else(fe>0.365, "poor", if_else(fe>0.235, "mid", "ideal")))%>%
  filter(t%in%c(14, 28))%>%
  ggplot(aes((B/1000), (`break`), group=skill))+
  geom_smooth(aes(linetype=as.factor(skill)), col = "black", method = "glm", method.args = list(family = "binomial"), se=F)+
  geom_hline(yintercept = 0.5, linetype=2)+
  geom_hline(yintercept = 0.1, linetype=2)+
  scale_y_continuous(labels = scales::percent, limits = c(0, 1))+
  facet_grid(t~d, labeller = labeller(t=t.labs, d=d.labs))+
  labs(y="Probability of breakthrough", x="Defenders (000)", linetype="Defender's force exposure", se=T) +
  theme(legend.position="bottom")+
  ggtitle("Modelling breaktrhough", subtitle = "14 and 28 days, per defense depth (km)")

ggsave(fig5, file=paste0(export_folder,"/","fig5.png"),
       dpi=dpi,
       width = width,
       height = height)

# Fig.6

fig6 <- sc2_df %>% mutate(Tech_dif=if_else((tb-tr)<2, "Superiority: negative", if_else((tb-tr)<10, "Superiority: low", "Superiority: high")),
                     "skill"=if_else(fe>0.365, "poor", if_else(fe>0.235, "mid", "ideal")))%>%
  filter(t%in%c(21))%>%
  ggplot(aes((B/1000), (`break`)))+
  geom_smooth(aes(linetype=skill), col="black", method = "glm", method.args = list(family = "binomial"), se=F)+
  geom_hline(yintercept = 0.5, linetype=2)+
  geom_hline(yintercept = 0.1, linetype=2)+
  scale_y_continuous(labels = scales::percent, limits = c(0, 1))+
  facet_grid(Tech_dif~d, labeller = labeller(d=d.labs))+
  labs(y="Probability of breakthrough", x="Defenders (000)", linetype="Defender's force exposure", se=T) +
  theme(legend.position="bottom")+
  scale_color_viridis_d(direction = -1, option="H")+
  ggtitle("Modelling breaktrhough", subtitle = "The effect of NATO technologial superiority, conditional on defenders force exposure, per defense depth (km)")

ggsave(fig6, file=paste0(export_folder,"/","fig6.png"),
       dpi=dpi,
       width = width,
       height = height)

# Appendix.2

app2 <- sc1_df %>% mutate("skill"=if_else(fe>0.365, "poor", if_else(fe>0.235, "mid", "ideal")))%>%
  filter(t%in%c(14, 28))%>%
  ggplot(aes((Va), (G), group=skill))+
  geom_smooth(aes(linetype=skill), col="black", se=F,method="gam")+
  geom_hline(aes(yintercept = d), linetype=2)+
  facet_grid(t~d, labeller = labeller(t=t.labs, d=d.labs))+
  labs(y="G", x="Va (km/day)", linetype="Defender's force exposure", se=T) +
  theme(legend.position="bottom")+
  scale_color_viridis_d(direction = -1, option="H")+
  ggtitle("Modelling territorial gain", subtitle = "14 and 28 days, per defense depth (km)")

ggsave(app2, file=paste0(export_folder,"/","appendix2.png"),
       dpi=dpi,
       width = width,
       height = height)
