library(tidyverse)
library(simstudy)

## Set Parameters for Simulations

nsim = 250000 # number of simulations
random_seed = 2024 # set seed for reproducibility
export_folder = "G:/My Drive/UNCE/War_Simulation/data" # set a folder to store simulated datasets

# Scenario 1
sc1_r = "120000"
sc1_b = "50000; 100000"
sc1_tr = "1984; 1998"
sc1_tb = "1992; 2002"

sc1_exportfile = "pol_invasion_war_simulation_sc1.csv"

# Scenario 2
sc2_r = "200000"
sc2_b = "50000; 150000"
sc2_tr = "1980; 1995"
sc2_tb = "1992; 2002"

sc2_exportfile = "pol_invasion_war_simulation_sc2.csv"

# Scenario 3
sc3_r = "120000"
sc3_b = "50000; 100000"
sc3_tr = "1984; 1998"
sc3_tb = "1992; 2002"

sc3_exportfile = "pol_invasion_war_simulation_sc3.csv"

# Simulation 1

def1 <- defData(varname = "R", dist = "nonrandom", formula = sc1_r)
def1 <- defData(def1, varname = "B", dist = "uniform", formula = sc1_b)
def1 <- defData(def1, varname = "tr", dist = "uniform", formula=sc1_tr)
def1 <- defData(def1, varname = "tb", dist = "uniform", formula=sc1_tb)
def1 <- defData(def1, varname = "Vr", dist = "uniform", formula="10;30")
def1 <- defData(def1, varname = "Va", dist = "uniform", formula="1;4")
def1 <- defData(def1, varname = "d", dist = "mixture", formula = "10 | 0.2 + 15 | 0.2 + 20 | 0.2 + 25 | 0.2 + 30|0.2")
def1 <- defData(def1, varname = "fr", dist = "uniform", formula="0.2;0.5")
def1 <- defData(def1, varname = "fe", dist = "uniform", formula="0.1; 0.5")
def1 <- defData(def1, varname = "wa", dist = "uniform", formula="3;10")
def1 <- defData(def1, varname = "wth", dist = "nonrandom", formula="330")
def1 <- defData(def1, varname = "k1", dist = "uniform", formula="2;5")
def1 <- defData(def1, varname = "k2", dist = "nonrandom", formula="0.01")
def1 <- defData(def1, varname = "k3", dist = "nonrandom", formula="0.4")
def1 <- defData(def1, varname = "k4", dist = "nonrandom", formula="0.5")
def1 <- defData(def1, varname = "k5", dist = "nonrandom", formula="0")
def1 <- defData(def1, varname = "k6", dist = "nonrandom", formula="0")
def1 <- defData(def1, varname = "k7", dist = "nonrandom", formula="5")
def1 <- defData(def1, varname = "k8", dist = "nonrandom", formula="0.1")
def1 <- defData(def1, varname = "k9", dist = "nonrandom", formula="0.01")
def1 <- defData(def1, varname = "Tr", dist = "nonrandom", formula="(tr-1900)/10")
def1 <- defData(def1, varname = "Tb", dist = "nonrandom", formula="(tb-1900)/10")
def1 <- defData(def1, varname = "Tc", dist = "nonrandom", formula="(Tb^2)/Tr")
def1 <- defData(def1, varname = "Tp", dist = "nonrandom", formula="(Tr^2)/Tb")
def1 <- defData(def1, varname = "Ps", dist = "nonrandom", formula="Tr^(-k2*Vr)")
def1 <- defData(def1, varname = "H", dist = "nonrandom", formula="k1*(1-fe)")
def1 <- defData(def1, varname = "p1", dist = "nonrandom", formula="(k9*B*fr*Ps)/(Tp^k4)")
def1 <- defData(def1, varname = "p2", dist = "nonrandom", formula="(k3*B*(1-fr))/wth")
def1 <- defData(def1, varname = "r0", dist = "nonrandom", formula="R-p2*(wth-wa)")
def1 <- defData(def1, varname = "b0", dist = "nonrandom", formula="((B*(1-fr))*wa)/(wth*d)")
def1 <- defData(def1, varname = "Ca", dist = "nonrandom", formula="(k7*(1-fe))*Tc*(b0*(Va+k8))")
def1 <- defData(def1, varname = "Deltar", dist = "nonrandom", formula="(Ca*Va)+((2*p1)*Va)")
def1 <- defData(def1, varname = "t1", dist = "nonrandom", formula="1")
def1 <- defData(def1, varname = "t2", dist = "nonrandom", formula="2")
def1 <- defData(def1, varname = "t3", dist = "nonrandom", formula="3")
def1 <- defData(def1, varname = "t4", dist = "nonrandom", formula="4")
def1 <- defData(def1, varname = "t5", dist = "nonrandom", formula="5")
def1 <- defData(def1, varname = "t6", dist = "nonrandom", formula="6")
def1 <- defData(def1, varname = "t7", dist = "nonrandom", formula="7")
def1 <- defData(def1, varname = "t14", dist = "nonrandom", formula="14")
def1 <- defData(def1, varname = "t20", dist = "nonrandom", formula="20")
def1 <- defData(def1, varname = "t21", dist = "nonrandom", formula="21")
def1 <- defData(def1, varname = "t28", dist = "nonrandom", formula="28")
def1 <- defData(def1, varname = "scenario", dist = "nonrandom", formula="1")


set.seed(random_seed)

dtBiddle <- genData(nsim, def1)
dtBiddle <- addPeriods(dtBiddle,
                       nPeriods = 11,
                       idvars = "id",
                       timevars = c("t1", "t2", "t3", "t4", "t5", "t6", "t7", "t14", "t20", "t21", "t28"),
                       timevarName = "t" )

dtBiddle <- dtBiddle %>%
  mutate(rt=r0-(Deltar*t))

dtBiddle <- dtBiddle %>%
  mutate(Deltab=ifelse(t<(wth/Vr), (B*fr*Vr*Ps)/wth, 0))

dtBiddle <- dtBiddle %>%
  mutate(bt = ifelse(t<(wth/Vr), b0+(Deltab*t), b0+(B*fr*Ps)))

dtBiddle <- dtBiddle %>%
  mutate(tcrit1=ifelse((r0-(H*b0))/(Deltar+(H*Deltab))<(wth/Vr), (r0-(H*b0))/(Deltar+(H*Deltab)),(r0-(H*b0)-(H*B*fr*Ps))/Deltar))

dtBiddle <- dtBiddle %>%
  mutate(tcrit=ifelse(tcrit1>0,tcrit1, 0))

dtBiddle <- dtBiddle %>%
  mutate(G= if_else(tcrit>t, t*Va, tcrit*Va))

dtBiddle <- dtBiddle %>%
  mutate(`break`=ifelse(G>d, 1, 0))

dtBiddle <- dtBiddle %>%
  mutate(CR = Ca*G+k5)

dtBiddle <- dtBiddle %>%
  mutate(CB = b0*G+(1-Ps)*Deltab*tcrit+k6)

dtBiddle <- dtBiddle %>%
  mutate(tcrit2 = ifelse(rt==(H*bt), 1, 0))


write_csv(dtBiddle, paste0(export_folder,"/", sc1_exportfile))

rm(dtBiddle)

# Simulation 2

def2 <- defData(varname = "R", dist = "nonrandom", formula = sc2_r)
def2 <- defData(def2, varname = "B", dist = "uniform", formula = sc2_b)
def2 <- defData(def2, varname = "tr", dist = "uniform", formula=sc2_tr)
def2 <- defData(def2, varname = "tb", dist = "uniform", formula=sc2_tb)
def2 <- defData(def2, varname = "Vr", dist = "uniform", formula="10;30")
def2 <- defData(def2, varname = "Va", dist = "uniform", formula="1;4")
def2 <- defData(def2, varname = "d", dist = "mixture", formula = "10 | 0.2 + 15 | 0.2 + 20 | 0.2 + 25 | 0.2 + 30|0.2")
def2 <- defData(def2, varname = "fr", dist = "uniform", formula="0.2;0.5")
def2 <- defData(def2, varname = "fe", dist = "uniform", formula="0.1; 0.5")
def2 <- defData(def2, varname = "wa", dist = "uniform", formula="3;10")
def2 <- defData(def2, varname = "wth", dist = "nonrandom", formula="330")
def2 <- defData(def2, varname = "k1", dist = "uniform", formula="2;5")
def2 <- defData(def2, varname = "k2", dist = "nonrandom", formula="0.01")
def2 <- defData(def2, varname = "k3", dist = "nonrandom", formula="0.4")
def2 <- defData(def2, varname = "k4", dist = "nonrandom", formula="0.5")
def2 <- defData(def2, varname = "k5", dist = "nonrandom", formula="0")
def2 <- defData(def2, varname = "k6", dist = "nonrandom", formula="0")
def2 <- defData(def2, varname = "k7", dist = "nonrandom", formula="5")
def2 <- defData(def2, varname = "k8", dist = "nonrandom", formula="0.1")
def2 <- defData(def2, varname = "k9", dist = "nonrandom", formula="0.01")
def2 <- defData(def2, varname = "Tr", dist = "nonrandom", formula="(tr-1900)/10")
def2 <- defData(def2, varname = "Tb", dist = "nonrandom", formula="(tb-1900)/10")
def2 <- defData(def2, varname = "Tc", dist = "nonrandom", formula="(Tb^2)/Tr")
def2 <- defData(def2, varname = "Tp", dist = "nonrandom", formula="(Tr^2)/Tb")
def2 <- defData(def2, varname = "Ps", dist = "nonrandom", formula="Tr^(-k2*Vr)")
def2 <- defData(def2, varname = "H", dist = "nonrandom", formula="k1*(1-fe)")
def2 <- defData(def2, varname = "p1", dist = "nonrandom", formula="(k9*B*fr*Ps)/(Tp^k4)")
def2 <- defData(def2, varname = "p2", dist = "nonrandom", formula="(k3*B*(1-fr))/wth")
def2 <- defData(def2, varname = "r0", dist = "nonrandom", formula="R-p2*(wth-wa)")
def2 <- defData(def2, varname = "b0", dist = "nonrandom", formula="((B*(1-fr))*wa)/(wth*d)")
def2 <- defData(def2, varname = "Ca", dist = "nonrandom", formula="(k7*(1-fe))*Tc*(b0*(Va+k8))")
def2 <- defData(def2, varname = "Deltar", dist = "nonrandom", formula="(Ca*Va)+((2*p1)*Va)")
def2 <- defData(def2, varname = "t1", dist = "nonrandom", formula="1")
def2 <- defData(def2, varname = "t2", dist = "nonrandom", formula="2")
def2 <- defData(def2, varname = "t3", dist = "nonrandom", formula="3")
def2 <- defData(def2, varname = "t4", dist = "nonrandom", formula="4")
def2 <- defData(def2, varname = "t5", dist = "nonrandom", formula="5")
def2 <- defData(def2, varname = "t6", dist = "nonrandom", formula="6")
def2 <- defData(def2, varname = "t7", dist = "nonrandom", formula="7")
def2 <- defData(def2, varname = "t14", dist = "nonrandom", formula="14")
def2 <- defData(def2, varname = "t20", dist = "nonrandom", formula="20")
def2 <- defData(def2, varname = "t21", dist = "nonrandom", formula="21")
def2 <- defData(def2, varname = "t28", dist = "nonrandom", formula="28")
def2 <- defData(def2, varname = "scenario", dist = "nonrandom", formula="2")


set.seed(random_seed)

dtBiddle <- genData(nsim, def2)
dtBiddle <- addPeriods(dtBiddle,
                       nPeriods = 11,
                       idvars = "id",
                       timevars = c("t1", "t2", "t3", "t4", "t5", "t6", "t7", "t14", "t20", "t21", "t28"),
                       timevarName = "t" )

dtBiddle <- dtBiddle %>%
  mutate(rt=r0-(Deltar*t))

dtBiddle <- dtBiddle %>%
  mutate(Deltab=ifelse(t<(wth/Vr), (B*fr*Vr*Ps)/wth, 0))

dtBiddle <- dtBiddle %>%
  mutate(bt = ifelse(t<(wth/Vr), b0+(Deltab*t), b0+(B*fr*Ps)))

dtBiddle <- dtBiddle %>%
  mutate(tcrit1=ifelse((r0-(H*b0))/(Deltar+(H*Deltab))<(wth/Vr), (r0-(H*b0))/(Deltar+(H*Deltab)),(r0-(H*b0)-(H*B*fr*Ps))/Deltar))

dtBiddle <- dtBiddle %>%
  mutate(tcrit=ifelse(tcrit1>0,tcrit1, 0))

dtBiddle <- dtBiddle %>%
  mutate(G= if_else(tcrit>t, t*Va, tcrit*Va))

dtBiddle <- dtBiddle %>%
  mutate(`break`=ifelse(G>d, 1, 0))

dtBiddle <- dtBiddle %>%
  mutate(CR = Ca*G+k5)

dtBiddle <- dtBiddle %>%
  mutate(CB = b0*G+(1-Ps)*Deltab*tcrit+k6)

dtBiddle <- dtBiddle %>%
  mutate(tcrit2 = ifelse(rt==(H*bt), 1, 0))


write_csv(dtBiddle, paste0(export_folder,"/", sc2_exportfile))

rm(dtBiddle)

# Simulation 3

def3 <- defData(varname = "R", dist = "nonrandom", formula = sc3_r)
def3 <- defData(def3, varname = "B", dist = "uniform", formula = sc3_b)
def3 <- defData(def3, varname = "tr", dist = "uniform", formula=sc3_tr)
def3 <- defData(def3, varname = "tb", dist = "uniform", formula=sc3_tb)
def3 <- defData(def3, varname = "Vr", dist = "uniform", formula="10;30")
def3 <- defData(def3, varname = "Va", dist = "uniform", formula="1;4")
def3 <- defData(def3, varname = "d", dist = "mixture", formula = "10 | 0.2 + 15 | 0.2 + 20 | 0.2 + 25 | 0.2 + 30|0.2")
def3 <- defData(def3, varname = "fr", dist = "uniform", formula="0.2;0.5")
def3 <- defData(def3, varname = "fe", dist = "uniform", formula="0.1; 0.5")
def3 <- defData(def3, varname = "wa", dist = "uniform", formula="3;10")
def3 <- defData(def3, varname = "wth", dist = "nonrandom", formula="330")
def3 <- defData(def3, varname = "k1", dist = "uniform", formula="2;5")
def3 <- defData(def3, varname = "k2", dist = "nonrandom", formula="0.01")
def3 <- defData(def3, varname = "k3", dist = "nonrandom", formula="0.4")
def3 <- defData(def3, varname = "k4", dist = "nonrandom", formula="0.5")
def3 <- defData(def3, varname = "k5", dist = "nonrandom", formula="0")
def3 <- defData(def3, varname = "k6", dist = "nonrandom", formula="0")
def3 <- defData(def3, varname = "k7", dist = "nonrandom", formula="5")
def3 <- defData(def3, varname = "k8", dist = "nonrandom", formula="0.1")
def3 <- defData(def3, varname = "k9", dist = "nonrandom", formula="0.01")
def3 <- defData(def3, varname = "Tr", dist = "nonrandom", formula="(tr-1900)/10")
def3 <- defData(def3, varname = "Tb", dist = "nonrandom", formula="(tb-1900)/10")
def3 <- defData(def3, varname = "Tc", dist = "nonrandom", formula="(Tb^2)/Tr")
def3 <- defData(def3, varname = "Tp", dist = "nonrandom", formula="(Tr^2)/Tb")
def3 <- defData(def3, varname = "Ps", dist = "nonrandom", formula="Tr^(-k2*Vr)")
def3 <- defData(def3, varname = "H", dist = "nonrandom", formula="k1*(1-fe)")
def3 <- defData(def3, varname = "p1", dist = "nonrandom", formula="(k9*B*fr*Ps)/(Tp^k4)")
def3 <- defData(def3, varname = "p2", dist = "nonrandom", formula="(k3*B*(1-fr))/wth")
def3 <- defData(def3, varname = "r0", dist = "nonrandom", formula="R-p2*(wth-wa)")
def3 <- defData(def3, varname = "b0", dist = "nonrandom", formula="((B*(1-fr))*wa)/(wth*d)")
def3 <- defData(def3, varname = "Ca", dist = "nonrandom", formula="(k7*(1-fe))*Tc*(b0*(Va+k8))")
def3 <- defData(def3, varname = "Deltar", dist = "nonrandom", formula="(Ca*Va)+((2*p1)*Va)")
def3 <- defData(def3, varname = "t1", dist = "nonrandom", formula="1")
def3 <- defData(def3, varname = "t2", dist = "nonrandom", formula="2")
def3 <- defData(def3, varname = "t3", dist = "nonrandom", formula="3")
def3 <- defData(def3, varname = "t4", dist = "nonrandom", formula="4")
def3 <- defData(def3, varname = "t5", dist = "nonrandom", formula="5")
def3 <- defData(def3, varname = "t6", dist = "nonrandom", formula="6")
def3 <- defData(def3, varname = "t7", dist = "nonrandom", formula="7")
def3 <- defData(def3, varname = "t14", dist = "nonrandom", formula="14")
def3 <- defData(def3, varname = "t20", dist = "nonrandom", formula="20")
def3 <- defData(def3, varname = "t21", dist = "nonrandom", formula="21")
def3 <- defData(def3, varname = "t28", dist = "nonrandom", formula="28")
def3 <- defData(def3, varname = "scenario", dist = "nonrandom", formula="3")


set.seed(random_seed)

dtBiddle <- genData(nsim, def3)
dtBiddle <- addPeriods(dtBiddle,
                       nPeriods = 11,
                       idvars = "id",
                       timevars = c("t1", "t2", "t3", "t4", "t5", "t6", "t7", "t14", "t20", "t21", "t28"),
                       timevarName = "t" )

dtBiddle <- dtBiddle %>%
  mutate(rt=r0-(Deltar*t))

dtBiddle <- dtBiddle %>%
  mutate(Deltab=ifelse(t<(wth/Vr), (B*fr*Vr*Ps)/wth, 0))

dtBiddle <- dtBiddle %>%
  mutate(bt = ifelse(t<(wth/Vr), b0+(Deltab*t), b0+(B*fr*Ps)))

dtBiddle <- dtBiddle %>%
  mutate(tcrit1=ifelse((r0-(H*b0))/(Deltar+(H*Deltab))<(wth/Vr), (r0-(H*b0))/(Deltar+(H*Deltab)),(r0-(H*b0)-(H*B*fr*Ps))/Deltar))

dtBiddle <- dtBiddle %>%
  mutate(tcrit=ifelse(tcrit1>0,tcrit1, 0))

dtBiddle <- dtBiddle %>%
  mutate(G= if_else(tcrit>t, t*Va, tcrit*Va))

dtBiddle <- dtBiddle %>%
  mutate(`break`=ifelse(G>d, 1, 0))

dtBiddle <- dtBiddle %>%
  mutate(CR = Ca*G+k5)

dtBiddle <- dtBiddle %>%
  mutate(CB = b0*G+(1-Ps)*Deltab*tcrit+k6)

dtBiddle <- dtBiddle %>%
  mutate(tcrit2 = ifelse(rt==(H*bt), 1, 0))


write_csv(dtBiddle, paste0(export_folder,"/", sc3_exportfile))

rm(dtBiddle)











